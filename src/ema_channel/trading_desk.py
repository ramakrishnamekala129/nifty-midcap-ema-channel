"""Multi-agent Nifty Midcap 100 trading desk powered by the Google Antigravity SDK.

Orchestrates 6 specialized subagents under a CIO Supervisor Agent:
  1. screening_agent         - MTF EMA channel alignment & breakout freshness
  2. trade_quality_agent     - Trend structure, slope, volume & extension grading
  3. market_regime_agent     - Universe breadth & sector strength regime
  4. news_catalyst_agent     - Live web search for earnings/orders/regulatory risk
  5. risk_assessment_agent   - Stop distance, sector concentration & veto checks
  6. execution_planner_agent - Trigger price, order type, targets & validity (paper only)

Final stop-loss, position sizing, capital required, and R-multiple targets are always
recomputed deterministically in Python so risk math cannot drift.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import os
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Literal

import numpy as np
import pandas as pd
import pydantic

from ema_channel.ai_confirm import ConfirmationItem, ConfirmationVerdict
from ema_channel.config import StrategyConfig
from ema_channel.indicators import add_ema_channel
from ema_channel.screener import ScanResult

logger = logging.getLogger(__name__)

SUBAGENT_NAMES = [
    "screening_agent",
    "trade_quality_agent",
    "market_regime_agent",
    "news_catalyst_agent",
    "risk_assessment_agent",
    "execution_planner_agent",
]


class SubagentNotes(pydantic.BaseModel):
    screening: str = ""
    trade_quality: str = ""
    market_regime: str = ""
    news_catalyst: str = ""
    risk_assessment: str = ""
    execution_plan: str = ""


class EntryTicket(pydantic.BaseModel):
    rank: int
    symbol: str
    verdict: Literal["CONFIRMED", "BUY_ON_BREAKOUT", "WAIT_PULLBACK", "VETOED"]
    quality_grade: Literal["A+", "A", "B", "C"]
    entry_type: Literal["MARKET_BREAKOUT", "STOP_BUY_ABOVE_HIGH", "PULLBACK_LIMIT"]
    entry_price: float | None = None
    news_sentiment: Literal["POSITIVE", "NEUTRAL", "CAUTION", "VETO", "SKIPPED"] = "SKIPPED"
    confidence: int = pydantic.Field(ge=0, le=100)
    rationale: str
    notes: SubagentNotes


class TradingDeskReport(pydantic.BaseModel):
    market_regime: Literal["RISK_ON", "NEUTRAL", "RISK_OFF"]
    regime_summary: str
    top_entries: list[EntryTicket]


@dataclass(frozen=True)
class DeskEntry:
    """Risk-validated, execution-ready paper trade ticket for a top-10 candidate."""

    rank: int
    symbol: str
    company_name: str
    industry: str
    category: str
    verdict: str
    quality_grade: str
    entry_type: str
    entry_price: float
    stop_loss: float
    target_1: float
    target_2: float
    risk_pct: float
    reward_r1: float
    reward_r2: float
    quantity: int
    capital_required: float
    news_sentiment: str
    confidence: int
    engine: str
    rationale: str
    notes: dict[str, str]
    est_charges_rs: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    def to_csv_row(self) -> dict:
        row = {k: v for k, v in asdict(self).items() if k != "notes"}
        row["note_screening"] = self.notes.get("screening", "")
        row["note_quality"] = self.notes.get("trade_quality", "")
        row["note_regime"] = self.notes.get("market_regime", "")
        row["note_news"] = self.notes.get("news_catalyst", "")
        row["note_risk"] = self.notes.get("risk_assessment", "")
        row["note_execution"] = self.notes.get("execution_plan", "")
        return row

    def to_confirmation_verdict(self) -> ConfirmationVerdict:
        """Convert DeskEntry into ConfirmationVerdict for existing HTML chart renderer."""
        mapped_verdict = (
            "CONFIRMED"
            if self.verdict == "CONFIRMED"
            else ("SKIP" if self.verdict == "VETOED" else "WAIT_PULLBACK")
        )
        items = [
            ConfirmationItem("Quality Grade", "PASS" if self.quality_grade in {"A+", "A"} else "WARN", self.quality_grade),
            ConfirmationItem("Entry Plan", "PASS", f"{self.entry_type} @ {self.entry_price:.2f}"),
            ConfirmationItem("Stop Loss", "PASS" if self.risk_pct <= 4.0 else "WARN", f"{self.stop_loss:.2f} ({self.risk_pct:.2f}% risk)"),
            ConfirmationItem("Targets", "PASS", f"T1 {self.target_1:.2f} ({self.reward_r1:.1f}R) | T2 {self.target_2:.2f} ({self.reward_r2:.1f}R)"),
            ConfirmationItem("Position Size", "PASS", f"{self.quantity} qty (₹{self.capital_required:,.0f})"),
            ConfirmationItem(
                "News Risk",
                "FAIL" if self.news_sentiment == "VETO" else ("WARN" if self.news_sentiment == "CAUTION" else "PASS"),
                self.news_sentiment,
            ),
        ]
        summary = (
            f"#{self.rank} [{self.quality_grade}] {self.entry_type} @ {self.entry_price:.2f} | "
            f"SL {self.stop_loss:.2f} | T1 {self.target_1:.2f} | Qty {self.quantity} | {self.rationale}"
        )
        return ConfirmationVerdict(
            symbol=self.symbol,
            verdict=mapped_verdict,
            confidence=self.confidence,
            engine=self.engine,
            summary=summary,
            checklist=items,
        )


@dataclass(frozen=True)
class DeskResult:
    """Complete output of a multi-agent trading desk run."""

    market_regime: str
    regime_summary: str
    engine: str
    breadth: dict
    entries: list[DeskEntry]

    def to_dict(self) -> dict:
        return {
            "market_regime": self.market_regime,
            "regime_summary": self.regime_summary,
            "engine": self.engine,
            "breadth": self.breadth,
            "count": len(self.entries),
            "entries": [e.to_dict() for e in self.entries],
        }


def compute_breadth_summary(all_results: list[ScanResult]) -> dict:
    """Compute Nifty Midcap 100 breadth counts, percentages, and suggested regime."""
    total = len(all_results)
    if total == 0:
        return {
            "total": 0,
            "d1_counts": {},
            "category_counts": {},
            "above_or_breakout_pct": 0.0,
            "below_pct": 0.0,
            "top_industries_bullish": {},
            "suggested_regime": "RISK_OFF",
        }

    d1_counts = Counter(r.d1_status for r in all_results)
    cat_counts = Counter(r.category for r in all_results)
    bullish = [r for r in all_results if r.d1_status in {"ABOVE", "BREAKOUT"}]
    above_or_bo_pct = round(len(bullish) / total * 100.0, 1)
    below_pct = round(d1_counts.get("BELOW", 0) / total * 100.0, 1)

    if above_or_bo_pct >= 35.0:
        regime = "RISK_ON"
    elif above_or_bo_pct >= 12.0 or below_pct < 55.0:
        regime = "NEUTRAL"
    else:
        regime = "RISK_OFF"

    top_industries = dict(Counter(r.industry for r in bullish).most_common(5))
    return {
        "total": total,
        "d1_counts": dict(d1_counts),
        "category_counts": dict(cat_counts),
        "above_or_breakout_pct": above_or_bo_pct,
        "below_pct": below_pct,
        "top_industries_bullish": top_industries,
        "suggested_regime": regime,
    }


def _score_candidate(res: ScanResult) -> float:
    """Deterministic composite pre-score for shortlisting the best entry pool."""
    score = 0.0
    if res.category == "ACTIVE_BREAKOUT":
        score += 55.0
    elif res.category == "WATCHLIST":
        score += 42.0
    elif res.category == "UPTREND_CONTINUATION":
        score += 36.0
    elif res.d1_status == "INSIDE":
        score += 22.0

    # Reward LTF momentum alignment
    if res.h2_status == "BREAKOUT":
        score += 12.0
    elif res.h2_status == "ABOVE":
        score += 8.0
    if res.h1_status == "BREAKOUT":
        score += 10.0
    elif res.h1_status == "ABOVE":
        score += 6.0

    # Slope & volume quality
    score += max(min(res.d1_slope_pct * 10.0, 10.0), -10.0)
    score += min(res.ltf_vol_ratio * 6.0, 12.0)

    # Penalize overextension (> 3%) and excessive risk
    if res.d1_dist_high_pct > 3.0:
        score -= (res.d1_dist_high_pct - 3.0) * 6.0
    elif -1.0 <= res.d1_dist_high_pct <= 1.0:
        score += 8.0

    if res.risk_to_sl_pct is not None:
        if res.risk_to_sl_pct <= 2.5:
            score += 6.0
        elif res.risk_to_sl_pct > 6.0:
            score -= (res.risk_to_sl_pct - 6.0) * 4.0

    return round(score, 2)


def _recent_daily_context(df_1d: pd.DataFrame | None, ema_length: int) -> dict:
    """Extract compact last-5 daily bars and EMA High/Low levels."""
    if df_1d is None or df_1d.empty:
        return {}
    d = add_ema_channel(df_1d.copy(), length=ema_length).tail(5)
    closes = [round(float(x), 2) for x in d["Close"].tolist() if np.isfinite(x)]
    ret_5d = round((closes[-1] - closes[0]) / closes[0] * 100.0, 2) if len(closes) >= 2 and closes[0] > 0 else 0.0
    last = d.iloc[-1]
    return {
        "last_5_closes": closes,
        "ret_5d_pct": ret_5d,
        "d1_ema_high": round(float(last["ema_high"]), 2) if np.isfinite(last["ema_high"]) else None,
        "d1_ema_low": round(float(last["ema_low"]), 2) if np.isfinite(last["ema_low"]) else None,
    }


def build_shortlist(
    all_results: list[ScanResult],
    market_data: dict[str, dict[str, pd.DataFrame]] | None = None,
    ema_length: int = 9,
    max_pool: int = 25,
    max_below_high_pct: float = 2.0,
) -> tuple[list[ScanResult], list[dict]]:
    """Pre-filter universe into top eligible pool excluding deep BELOW stocks."""
    eligible = [
        r
        for r in all_results
        if r.d1_status in {"BREAKOUT", "ABOVE", "INSIDE"}
        and r.d1_dist_high_pct >= -abs(max_below_high_pct)
    ]
    eligible.sort(key=_score_candidate, reverse=True)
    shortlist = eligible[:max_pool]

    payload: list[dict] = []
    for r in shortlist:
        entry = r.to_dict()
        entry["pre_score"] = _score_candidate(r)
        if market_data and r.symbol in market_data:
            entry["recent_1d"] = _recent_daily_context(market_data[r.symbol].get("1d"), ema_length)
        payload.append(entry)
    return shortlist, payload


def apply_risk_guardrails(
    *,
    rank: int,
    scan_res: ScanResult,
    verdict: str,
    quality_grade: str,
    entry_type: str,
    entry_price: float | None,
    news_sentiment: str,
    confidence: int,
    engine: str,
    rationale: str,
    notes: dict[str, str],
    capital: float = 100000.0,
    risk_pct_budget: float = 1.0,
    reward_r1: float = 2.0,
    reward_r2: float = 3.0,
) -> DeskEntry:
    """Deterministically validate entry price, SL, position sizing, and R-multiple targets."""
    safe_entry = float(entry_price) if (entry_price and math.isfinite(entry_price) and entry_price > 0) else scan_res.close
    # Keep entry trigger reasonably anchored near current close (±10%)
    if abs(safe_entry - scan_res.close) / max(scan_res.close, 0.01) > 0.10:
        safe_entry = scan_res.close

    # Preserve original ATR/channel stop distance if AI moved entry slightly above/below close
    if scan_res.suggested_sl and scan_res.suggested_sl > 0 and scan_res.close > scan_res.suggested_sl:
        stop_distance = scan_res.close - scan_res.suggested_sl
    elif scan_res.ema_low_exit > 0 and scan_res.close > scan_res.ema_low_exit:
        stop_distance = scan_res.close - scan_res.ema_low_exit
    else:
        stop_distance = safe_entry * 0.02

    min_stop_dist = safe_entry * 0.005  # Floor at 0.5% to prevent unrealistic sizing
    stop_distance = max(stop_distance, min_stop_dist)

    stop_loss = round(max(safe_entry - stop_distance, 0.01), 2)
    actual_risk_per_share = max(safe_entry - stop_loss, 0.01)
    risk_pct = round(actual_risk_per_share / safe_entry * 100.0, 2)

    target_1 = round(safe_entry + reward_r1 * actual_risk_per_share, 2)
    target_2 = round(safe_entry + reward_r2 * actual_risk_per_share, 2)

    max_risk_rs = max(capital * (risk_pct_budget / 100.0), 0.0)
    raw_qty = math.floor(max_risk_rs / actual_risk_per_share) if actual_risk_per_share > 0 else 0
    max_affordable_qty = math.floor(capital / safe_entry) if safe_entry > 0 else 0
    qty = max(0, min(raw_qty, max_affordable_qty))
    cap_req = round(qty * safe_entry, 2)

    return DeskEntry(
        rank=rank,
        symbol=scan_res.symbol,
        company_name=scan_res.company_name,
        industry=scan_res.industry,
        category=scan_res.category,
        verdict=verdict,
        quality_grade=quality_grade,
        entry_type=entry_type,
        entry_price=round(safe_entry, 2),
        stop_loss=stop_loss,
        target_1=target_1,
        target_2=target_2,
        risk_pct=risk_pct,
        reward_r1=reward_r1,
        reward_r2=reward_r2,
        quantity=qty,
        capital_required=cap_req,
        news_sentiment=news_sentiment,
        confidence=max(0, min(100, int(confidence))),
        engine=engine,
        rationale=rationale.strip(),
        notes=notes,
    )


def _select_with_sector_cap(
    items: list[tuple[ScanResult, dict]],
    top_n: int,
    max_per_sector: int,
) -> list[tuple[ScanResult, dict]]:
    chosen: list[tuple[ScanResult, dict]] = []
    sector_counts: Counter[str] = Counter()
    overflow: list[tuple[ScanResult, dict]] = []

    for pair in items:
        scan_res = pair[0]
        if sector_counts[scan_res.industry] < max_per_sector:
            chosen.append(pair)
            sector_counts[scan_res.industry] += 1
        else:
            overflow.append(pair)
        if len(chosen) >= top_n:
            return chosen

    for pair in overflow:
        if len(chosen) >= top_n:
            break
        chosen.append(pair)
    return chosen


def run_deterministic_desk(
    all_results: list[ScanResult],
    market_data: dict[str, dict[str, pd.DataFrame]] | None = None,
    config: StrategyConfig | None = None,
    *,
    top_n: int = 10,
    max_pool: int = 25,
    capital: float = 100000.0,
    risk_pct: float = 1.0,
    max_per_sector: int = 2,
    reward_r1: float = 2.0,
    reward_r2: float = 3.0,
) -> DeskResult:
    """Offline/fallback deterministic multi-criteria ranker."""
    cfg = config or StrategyConfig()
    breadth = compute_breadth_summary(all_results)
    shortlist, payload = build_shortlist(
        all_results, market_data=market_data, ema_length=cfg.ema_length, max_pool=max_pool
    )
    meta_by_sym = {p["symbol"]: p for p in payload}

    candidates: list[tuple[ScanResult, dict]] = []
    for res in shortlist:
        recent = meta_by_sym.get(res.symbol, {}).get("recent_1d", {})
        d1_ema_high = recent.get("d1_ema_high")
        if res.category == "ACTIVE_BREAKOUT":
            verdict, entry_type, entry_price = "CONFIRMED", "MARKET_BREAKOUT", res.close
            grade = "A+" if res.ltf_vol_ratio >= 1.2 and res.d1_slope_pct >= 0.05 else "A"
        elif res.d1_status == "INSIDE":
            trigger = max(res.close, float(d1_ema_high) * 1.001) if d1_ema_high else res.close
            verdict, entry_type, entry_price = "BUY_ON_BREAKOUT", "STOP_BUY_ABOVE_HIGH", trigger
            grade = "B" if res.h1_status in {"BREAKOUT", "ABOVE"} or res.h2_status in {"BREAKOUT", "ABOVE"} else "C"
        elif res.d1_dist_high_pct > cfg.extended_pct:
            entry_p = float(d1_ema_high) if d1_ema_high else res.close
            verdict, entry_type, entry_price = "WAIT_PULLBACK", "PULLBACK_LIMIT", entry_p
            grade = "B"
        else:
            trigger = res.close
            verdict, entry_type, entry_price = "BUY_ON_BREAKOUT", "STOP_BUY_ABOVE_HIGH", trigger
            grade = "A" if res.ltf_vol_ratio >= 1.2 else "B"

        score = _score_candidate(res)
        conf = max(40, min(95, int(round(score))))
        notes = {
            "screening": f"1D={res.d1_status}, 2H={res.h2_status}, 1H={res.h1_status} ({res.category})",
            "trade_quality": f"Slope {res.d1_slope_pct:+.2f}%/bar, Vol {res.ltf_vol_ratio:.2f}x, 1D dist {res.d1_dist_high_pct:+.2f}%",
            "market_regime": f"Regime {breadth['suggested_regime']} ({breadth['above_or_breakout_pct']}% above/BO)",
            "news_catalyst": "Skipped (offline rule-ranker mode)",
            "risk_assessment": f"SL dist {res.risk_to_sl_pct or 0:.2f}%, industry={res.industry}",
            "execution_plan": f"{entry_type} @ {entry_price:.2f} (paper ticket)",
        }
        candidates.append(
            (
                res,
                {
                    "verdict": verdict,
                    "quality_grade": grade,
                    "entry_type": entry_type,
                    "entry_price": entry_price,
                    "news_sentiment": "SKIPPED",
                    "confidence": conf,
                    "rationale": f"{res.category}: 1D {res.d1_status} ({res.d1_dist_high_pct:+.2f}%), Vol {res.ltf_vol_ratio:.2f}x, Slope {res.d1_slope_pct:+.2f}%.",
                    "notes": notes,
                },
            )
        )

    selected = _select_with_sector_cap(candidates, top_n=top_n, max_per_sector=max_per_sector)
    entries = [
        apply_risk_guardrails(
            rank=idx + 1,
            scan_res=scan_res,
            verdict=info["verdict"],
            quality_grade=info["quality_grade"],
            entry_type=info["entry_type"],
            entry_price=info["entry_price"],
            news_sentiment=info["news_sentiment"],
            confidence=info["confidence"],
            engine="rule-ranker",
            rationale=info["rationale"],
            notes=info["notes"],
            capital=capital,
            risk_pct_budget=risk_pct,
            reward_r1=reward_r1,
            reward_r2=reward_r2,
        )
        for idx, (scan_res, info) in enumerate(selected)
    ]

    summary = (
        f"{breadth['above_or_breakout_pct']}% of {breadth['total']} scanned stocks are ABOVE/BREAKOUT on 1D "
        f"({breadth['below_pct']}% BELOW)."
    )
    return DeskResult(
        market_regime=breadth["suggested_regime"],
        regime_summary=summary,
        engine="rule-ranker",
        breadth=breadth,
        entries=entries,
    )


def build_trading_desk_config(enable_news: bool = True):
    """Build LocalAgentConfig defining 6 specialized subagents + CIO Supervisor."""
    from google.antigravity import (  # type: ignore[import-not-found]
        CapabilitiesConfig,
        LocalAgentConfig,
        types,
    )

    news_caps = (
        types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
            enabled_tools=[types.BuiltinTools.SEARCH_WEB],
        )
        if enable_news
        else types.SubagentCapabilities(
            agent_behavior=types.AgentBehavior.AUTONOMOUS,
        )
    )

    subagents = [
        types.SubagentConfig(
            name="screening_agent",
            description="Filters and ranks Nifty Midcap 100 EMA High/Low Channel setups by MTF alignment and breakout freshness.",
            system_instructions=(
                "You are the Universe Screening Agent for Indian midcap equities. "
                "Evaluate 1D/2H/1H channel status and distance to EMA High. Prioritize fresh ACTIVE_BREAKOUT setups, "
                "then coiled 1D INSIDE setups with 1H/2H strength (BUY_ON_BREAKOUT), then non-extended UPTREND_CONTINUATION."
            ),
            capabilities=types.SubagentCapabilities(agent_behavior=types.AgentBehavior.AUTONOMOUS),
        ),
        types.SubagentConfig(
            name="trade_quality_agent",
            description="Audits trend structure, slope, volume confirmation, 5-day momentum, and overextension risk.",
            system_instructions=(
                "You are the Trade Quality Auditor. Grade each setup A+, A, B, or C using: "
                "1D slope (>+0.15%/bar preferred), volume ratio (>=1.2x strong), 5-day close progression, "
                "and extension (>3.0% above 1D EMA High penalizes chasing)."
            ),
            capabilities=types.SubagentCapabilities(agent_behavior=types.AgentBehavior.AUTONOMOUS),
        ),
        types.SubagentConfig(
            name="market_regime_agent",
            description="Analyzes Nifty Midcap 100 breadth and sector leadership to classify market regime.",
            system_instructions=(
                "You are the Market Regime & Breadth Strategist. Classify the market strictly as RISK_ON, NEUTRAL, "
                "or RISK_OFF based on the provided breadth counts, % above/below EMA High, and bullish industry leaders."
            ),
            capabilities=types.SubagentCapabilities(agent_behavior=types.AgentBehavior.AUTONOMOUS),
        ),
        types.SubagentConfig(
            name="news_catalyst_agent",
            description="Checks recent NSE/India news, earnings, order wins, block deals, or regulatory risks for finalist stocks.",
            system_instructions=(
                "You are the News & Event Risk Analyst for Indian equities (NSE). "
                + (
                    "Use search_web briefly for the top finalist tickers ONLY to check for major recent earnings surprises, "
                    "SEBI/regulatory actions, block deals, or order wins. Assign POSITIVE, NEUTRAL, CAUTION, or VETO."
                    if enable_news
                    else "Web search is disabled for this run. Report news_sentiment='SKIPPED' and note that live news was skipped."
                )
            ),
            capabilities=news_caps,
        ),
        types.SubagentConfig(
            name="risk_assessment_agent",
            description="Validates ATR/channel stop risk, sector concentration limits, and event vetoes.",
            system_instructions=(
                "You are the Portfolio Risk Officer. Enforce strict stop distance discipline (<=4% tight, 4-6% acceptable, >8% veto), "
                "sector concentration cap (max per sector specified in prompt), and downgrade/veto any stock with CAUTION/VETO news."
            ),
            capabilities=types.SubagentCapabilities(agent_behavior=types.AgentBehavior.AUTONOMOUS),
        ),
        types.SubagentConfig(
            name="execution_planner_agent",
            description="Creates concrete paper-only order tickets with entry_type and realistic trigger prices.",
            system_instructions=(
                "You are the Execution Planner (PAPER/DRY-RUN ONLY). For each approved setup, choose entry_type: "
                "MARKET_BREAKOUT (enter near current close for active fresh breakouts), "
                "STOP_BUY_ABOVE_HIGH (place stop-buy trigger just above 1D EMA High for coiled setups), or "
                "PULLBACK_LIMIT (buy on pullback toward 1D/2H EMA High for extended trends). Never invent broker executions."
            ),
            capabilities=types.SubagentCapabilities(agent_behavior=types.AgentBehavior.AUTONOMOUS),
        ),
    ]

    cio_instructions = (
        "You are the Chief Investment Officer (CIO) Supervisor of an institutional Nifty Midcap 100 swing-trading desk. "
        "Before producing your final ranked Top entries list, delegate to your specialized subagents: "
        "1) market_regime_agent, 2) screening_agent, 3) trade_quality_agent, 4) news_catalyst_agent (focus on the top 10-12 finalists), "
        "5) risk_assessment_agent, and 6) execution_planner_agent. "
        "Synthesize all subagent findings into the required structured schema with concise, factual notes per stock."
    )

    return LocalAgentConfig(
        system_instructions=cio_instructions,
        subagents=subagents,
        capabilities=CapabilitiesConfig(
            enable_subagents=True,
            max_subagent_depth=2,
            allowed_subagents=SUBAGENT_NAMES,
        ),
        response_schema=TradingDeskReport,
    )


async def _run_desk_with_sdk(
    *,
    shortlist: list[ScanResult],
    shortlist_payload: list[dict],
    breadth: dict,
    config: StrategyConfig,
    top_n: int,
    capital: float,
    risk_pct: float,
    max_per_sector: int,
    reward_r1: float,
    reward_r2: float,
    enable_news: bool,
) -> DeskResult:
    from google.antigravity import Agent  # type: ignore[import-not-found]

    agent_cfg = build_trading_desk_config(enable_news=enable_news)
    prompt = (
        f"Strategy: EMA High/Low Channel (length={config.ema_length}, entry_tf={config.entry_tf}, "
        f"exit_tf={config.exit_tf}, stop={config.stop_loss_type}, extended_pct={config.extended_pct}%).\n"
        f"Portfolio rules: capital=₹{capital:,.0f}, max_risk_per_trade={risk_pct:.2f}%, "
        f"max_per_sector={max_per_sector}, target_1={reward_r1}R, target_2={reward_r2}R.\n"
        f"Goal: Select and rank the BEST {top_n} possible entry setups from the shortlisted pool below "
        f"(use exact symbol names from the pool; include paper-only execution plan & subagent notes).\n\n"
        f"Universe Breadth Summary:\n{json.dumps(breadth, indent=2)}\n\n"
        f"Shortlisted Pool ({len(shortlist_payload)} stocks):\n{json.dumps(shortlist_payload, indent=2)}\n"
    )

    async with Agent(agent_cfg) as agent:
        response = await agent.chat(prompt)
        raw_data = await response.structured_output()

    if not raw_data:
        raise ValueError("Antigravity SDK returned empty structured output")
    report = TradingDeskReport.model_validate(raw_data)

    by_symbol = {r.symbol.upper(): r for r in shortlist}
    seen: set[str] = set()
    entries: list[DeskEntry] = []

    for ticket in report.top_entries:
        sym = ticket.symbol.strip().upper()
        scan_res = by_symbol.get(sym)
        if not scan_res or sym in seen:
            continue
        seen.add(sym)
        entries.append(
            apply_risk_guardrails(
                rank=len(entries) + 1,
                scan_res=scan_res,
                verdict=ticket.verdict,
                quality_grade=ticket.quality_grade,
                entry_type=ticket.entry_type,
                entry_price=ticket.entry_price,
                news_sentiment=ticket.news_sentiment if enable_news else "SKIPPED",
                confidence=ticket.confidence,
                engine="antigravity-multi-agent",
                rationale=ticket.rationale,
                notes=ticket.notes.model_dump(),
                capital=capital,
                risk_pct_budget=risk_pct,
                reward_r1=reward_r1,
                reward_r2=reward_r2,
            )
        )
        if len(entries) >= top_n:
            break

    if not entries:
        raise ValueError("Antigravity SDK returned zero valid symbols from shortlist")

    return DeskResult(
        market_regime=report.market_regime,
        regime_summary=report.regime_summary,
        engine="antigravity-multi-agent",
        breadth=breadth,
        entries=entries,
    )


def _run_desk_with_commandcode(
    *,
    shortlist: list[ScanResult],
    shortlist_payload: list[dict],
    breadth: dict,
    config: StrategyConfig,
    top_n: int,
    capital: float,
    risk_pct: float,
    max_per_sector: int,
    reward_r1: float,
    reward_r2: float,
    enable_news: bool = True,
    news_source: str = "upstox",
    symbol_to_key: dict[str, str] | None = None,
    symbol_to_isin: dict[str, str] | None = None,
    enable_enrichment: bool = True,
    upstox_access_token: str | None = None,
    model: str | None = None,
) -> DeskResult:
    """Run all 6 specialized subagents + CIO synthesis via Command Code Provider API."""
    from concurrent.futures import ThreadPoolExecutor
    from dataclasses import replace

    from ema_channel.ai_confirm import _extract_json_block
    from ema_channel.commandcode_client import CommandCodeClient
    from ema_channel.config import COMMANDCODE_DEFAULT_MODEL
    from ema_channel.news_fetcher import fetch_news_for_candidates
    from ema_channel.upstox_client import UpstoxAuthError, UpstoxClient
    from ema_channel.upstox_enrichment import (
        estimate_round_trip_charges,
        fetch_fundamentals_for_pool,
        fetch_macro_context,
    )

    selected_model = model or COMMANDCODE_DEFAULT_MODEL
    client = CommandCodeClient(model=selected_model)
    pool_json = json.dumps(shortlist_payload, indent=2)
    breadth_json = json.dumps(breadth, indent=2)

    def _ask(sys_p: str, user_p: str, json_mode: bool = False) -> str:
        return client.chat(
            system_prompt=sys_p,
            user_prompt=user_p,
            temperature=0.2,
            max_tokens=8192 if json_mode else 3072,
            json_mode=json_mode,
        )

    logger.info("Running Command Code multi-agent desk (model=%s, session=%s)", selected_model, client.session_id)

    upstox_client: UpstoxClient | None = None
    if enable_enrichment or (enable_news and news_source in {"upstox", "auto"}):
        try:
            upstox_client = UpstoxClient(access_token=upstox_access_token)
        except UpstoxAuthError as exc:
            logger.warning("Upstox enrichment/news skipped (%s).", exc)

    macro_context: dict = {}
    fundamentals_map: dict[str, dict] = {}
    if enable_enrichment and upstox_client is not None:
        try:
            macro_context = fetch_macro_context(upstox_client)
        except UpstoxAuthError as exc:
            logger.warning("Upstox macro context skipped (%s).", exc)
        if symbol_to_isin:
            try:
                isin_pairs = [(r.symbol, symbol_to_isin.get(r.symbol, "")) for r in shortlist]
                fundamentals_map = fetch_fundamentals_for_pool(isin_pairs, upstox_client)
                logger.info("Loaded Upstox fundamentals for %d shortlisted stocks", len(fundamentals_map))
            except UpstoxAuthError as exc:
                logger.warning("Upstox fundamentals skipped (%s).", exc)

    # Fetch news for shortlisted pool (single batched call for Upstox News <= 30 keys)
    news_payload: dict[str, list[dict]] = {}
    if enable_news:
        target_pool = shortlist if news_source in {"upstox", "auto"} else shortlist[: max(top_n + 2, 12)]
        finalists = [(r.symbol, r.company_name) for r in target_pool]
        news_payload = fetch_news_for_candidates(
            finalists,
            max_items=4,
            max_workers=4,
            news_source=news_source,
            symbol_to_key=symbol_to_key,
            upstox_client=upstox_client,
            upstox_access_token=upstox_access_token,
        )
        total_hits = sum(len(v) for v in news_payload.values())
        logger.info(
            "Fetched %d news articles for %d stocks (news_source=%s)",
            total_hits,
            len(finalists),
            news_source,
        )

    quality_fund_ctx = {
        sym: {
            "key_ratios": data.get("key_ratios", []),
            "share_holdings": data.get("share_holdings", {}),
        }
        for sym, data in fundamentals_map.items()
        if data.get("key_ratios") or data.get("share_holdings")
    }
    corp_actions_ctx = {
        sym: data.get("corporate_actions", [])
        for sym, data in fundamentals_map.items()
        if data.get("corporate_actions")
    }
    regime_prompt_data = breadth_json
    if macro_context:
        regime_prompt_data += f"\n\nInstitutional Flows & Nifty PCR (Upstox):\n{json.dumps(macro_context, indent=2)}"

    quality_prompt_data = pool_json
    if quality_fund_ctx:
        quality_prompt_data += f"\n\nFundamentals & Shareholding QoQ (Upstox):\n{json.dumps(quality_fund_ctx, indent=2)}"

    news_prompt_data = f"Recent headlines by symbol:\n{json.dumps(news_payload, indent=2)}"
    if corp_actions_ctx:
        news_prompt_data += f"\n\nCorporate Actions (Upstox):\n{json.dumps(corp_actions_ctx, indent=2)}"

    # Phase 1: independent analysis subagents in parallel
    with ThreadPoolExecutor(max_workers=4) as pool:
        f_regime = pool.submit(
            _ask,
            "You are the Market Regime & Breadth Strategist for Nifty Midcap 100. Use breadth plus FII/DII flows and Nifty PCR when provided. Return a concise bullet assessment.",
            f"Classify market regime (RISK_ON / NEUTRAL / RISK_OFF) and sector leadership:\n{regime_prompt_data}",
        )
        f_screen = pool.submit(
            _ask,
            "You are the Universe Screening Agent for Indian midcap equities using EMA High/Low Channel (1D/2H/1H). Return concise bullet rankings of the best 12-15 setups.",
            f"Strategy: len={config.ema_length}, entry_tf={config.entry_tf}, extended_pct={config.extended_pct}%.\n"
            f"Shortlist ({len(shortlist_payload)} stocks):\n{pool_json}",
        )
        f_quality = pool.submit(
            _ask,
            "You are the Trade Quality Auditor. Grade the top setups A+/A/B/C based on 1D slope, volume ratio, 5-day closes, extension (>3% penalizes chasing), ROE/ROCE/PE vs sector, and institutional shareholding trends. Return concise bullets.",
            f"Audit these {len(shortlist_payload)} setups:\n{quality_prompt_data}",
        )
        f_news = (
            pool.submit(
                _ask,
                "You are the News & Event Risk Analyst for NSE equities. Using ONLY the provided headlines and corporate actions, assign each stock POSITIVE, NEUTRAL, CAUTION, or VETO with a short 1-line catalyst summary (flag ex-dividend/split/bonus dates).",
                news_prompt_data,
            )
            if (enable_news and news_payload) or corp_actions_ctx
            else None
        )
        regime_report = f_regime.result()
        screen_report = f_screen.result()
        quality_report = f_quality.result()
        news_report = f_news.result() if f_news is not None else "Live news check disabled (--no-news)."

    # Phase 2: Risk assessment & Execution planning subagents
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_risk = pool.submit(
            _ask,
            "You are the Portfolio Risk Officer. Enforce stop distance discipline (<=4% tight, 4-6% ok, >8% veto), sector cap, news CAUTION/VETO flags, and avoid chasing extended names.",
            f"Rules: capital=₹{capital:,.0f}, max_risk={risk_pct:.2f}%, max_per_sector={max_per_sector}.\n"
            f"Regime:\n{regime_report}\n\nScreening:\n{screen_report}\n\nQuality:\n{quality_report}\n\nNews:\n{news_report}",
        )
        f_exec = pool.submit(
            _ask,
            "You are the Execution Planner (PAPER/DRY-RUN ONLY). Choose entry_type (MARKET_BREAKOUT, STOP_BUY_ABOVE_HIGH, or PULLBACK_LIMIT) and realistic trigger price for top setups.",
            f"Strategy: len={config.ema_length}, T1={reward_r1}R, T2={reward_r2}R.\n"
            f"Screening:\n{screen_report}\n\nQuality:\n{quality_report}\n\nNews:\n{news_report}\n\nShortlist:\n{pool_json}",
        )
        risk_report = f_risk.result()
        exec_report = f_exec.result()

    # Phase 3: CIO Supervisor synthesis into strict TradingDeskReport JSON
    schema_hint = (
        '{\n'
        '  "market_regime": "RISK_ON | NEUTRAL | RISK_OFF",\n'
        '  "regime_summary": "1-2 sentences",\n'
        '  "top_entries": [\n'
        '    {\n'
        '      "rank": 1,\n'
        '      "symbol": "EXACT_SYMBOL_FROM_POOL",\n'
        '      "verdict": "CONFIRMED | BUY_ON_BREAKOUT | WAIT_PULLBACK | VETOED",\n'
        '      "quality_grade": "A+ | A | B | C",\n'
        '      "entry_type": "MARKET_BREAKOUT | STOP_BUY_ABOVE_HIGH | PULLBACK_LIMIT",\n'
        '      "entry_price": 451.60,\n'
        '      "news_sentiment": "POSITIVE | NEUTRAL | CAUTION | VETO | SKIPPED",\n'
        '      "confidence": 85,\n'
        '      "rationale": "1-2 concise institutional sentences",\n'
        '      "notes": {\n'
        '        "screening": "...",\n'
        '        "trade_quality": "...",\n'
        '        "market_regime": "...",\n'
        '        "news_catalyst": "...",\n'
        '        "risk_assessment": "...",\n'
        '        "execution_plan": "..."\n'
        '      }\n'
        '    }\n'
        '  ]\n'
        '}'
    )
    allowed_symbols = [r.symbol for r in shortlist]
    cio_prompt = (
        f"Select and rank the BEST {top_n} possible entry setups from the shortlisted pool "
        f"(enforce max_per_sector={max_per_sector} when possible).\n"
        f"CRITICAL: Every 'symbol' in 'top_entries' MUST be copied EXACTLY from this list: "
        f"{', '.join(allowed_symbols)}\n\n"
        f"=== market_regime_agent ===\n{regime_report}\n\n"
        f"=== screening_agent ===\n{screen_report}\n\n"
        f"=== trade_quality_agent ===\n{quality_report}\n\n"
        f"=== news_catalyst_agent ===\n{news_report}\n\n"
        f"=== risk_assessment_agent ===\n{risk_report}\n\n"
        f"=== execution_planner_agent ===\n{exec_report}\n\n"
        f"Respond with ONLY valid JSON (keep each note <= 12 words, rationale <= 20 words) matching:\n{schema_hint}"
    )
    raw_text = _ask(
        "You are the CIO Supervisor of an institutional Nifty Midcap 100 swing-trading desk. Return ONLY valid JSON.",
        cio_prompt,
        json_mode=True,
    )
    parsed = _extract_json_block(raw_text)
    if not parsed:
        raise ValueError(f"Command Code CIO returned non-JSON response: {raw_text[:200]}")
    report = TradingDeskReport.model_validate(parsed)

    by_symbol = {r.symbol.upper(): r for r in shortlist}
    seen: set[str] = set()
    entries: list[DeskEntry] = []
    engine_label = f"commandcode:{selected_model}"

    for ticket in report.top_entries:
        sym = ticket.symbol.strip().upper().removesuffix(".NS")
        scan_res = by_symbol.get(sym)
        if not scan_res or sym in seen:
            continue
        seen.add(sym)
        entries.append(
            apply_risk_guardrails(
                rank=len(entries) + 1,
                scan_res=scan_res,
                verdict=ticket.verdict,
                quality_grade=ticket.quality_grade,
                entry_type=ticket.entry_type,
                entry_price=ticket.entry_price,
                news_sentiment=ticket.news_sentiment if enable_news else "SKIPPED",
                confidence=ticket.confidence,
                engine=engine_label,
                rationale=ticket.rationale,
                notes=ticket.notes.model_dump(),
                capital=capital,
                risk_pct_budget=risk_pct,
                reward_r1=reward_r1,
                reward_r2=reward_r2,
            )
        )
        if len(entries) >= top_n:
            break

    if not entries:
        returned_syms = [t.symbol for t in report.top_entries]
        raise ValueError(
            f"Command Code CIO returned zero valid symbols from shortlist (got: {returned_syms})"
        )

    if enable_enrichment and upstox_client is not None and symbol_to_key:
        enriched_entries: list[DeskEntry] = []
        for entry in entries:
            key = symbol_to_key.get(entry.symbol, "")
            est_chg = 0.0
            if key and entry.quantity > 0:
                try:
                    est_chg = estimate_round_trip_charges(
                        upstox_client,
                        key,
                        entry.quantity,
                        entry.entry_price,
                        entry.target_1,
                    )
                except UpstoxAuthError:
                    est_chg = 0.0
            enriched_entries.append(replace(entry, est_charges_rs=est_chg))
        entries = enriched_entries

    return DeskResult(
        market_regime=report.market_regime,
        regime_summary=report.regime_summary,
        engine=engine_label,
        breadth=breadth,
        entries=entries,
    )


def run_trading_desk(
    all_results: list[ScanResult],
    market_data: dict[str, dict[str, pd.DataFrame]] | None = None,
    config: StrategyConfig | None = None,
    *,
    top_n: int = 10,
    max_pool: int = 25,
    capital: float = 100000.0,
    risk_pct: float = 1.0,
    max_per_sector: int = 2,
    reward_r1: float = 2.0,
    reward_r2: float = 3.0,
    enable_news: bool = True,
    news_source: str = "upstox",
    symbol_to_key: dict[str, str] | None = None,
    symbol_to_isin: dict[str, str] | None = None,
    enable_enrichment: bool = True,
    upstox_access_token: str | None = None,
    use_sdk: bool = True,
    provider: str = "auto",
    model: str | None = None,
) -> DeskResult:
    """Run the 6-subagent trading desk via Command Code, Gemini Antigravity SDK, or rule fallback."""
    cfg = config or StrategyConfig()
    breadth = compute_breadth_summary(all_results)
    shortlist, shortlist_payload = build_shortlist(
        all_results, market_data=market_data, ema_length=cfg.ema_length, max_pool=max_pool
    )
    if not shortlist:
        return DeskResult(
            market_regime=breadth["suggested_regime"],
            regime_summary="No eligible stocks above or near the 1D EMA channel.",
            engine="rule-ranker",
            breadth=breadth,
            entries=[],
        )

    if use_sdk and provider != "rule":
        chosen = provider
        if chosen == "auto":
            if os.environ.get("COMMANDCODE_API_KEY"):
                chosen = "commandcode"
            elif os.environ.get("GEMINI_API_KEY"):
                chosen = "gemini"
            else:
                chosen = "rule"

        if chosen == "commandcode":
            if not os.environ.get("COMMANDCODE_API_KEY"):
                logger.warning("COMMANDCODE_API_KEY not set; falling back to rule-ranker.")
            else:
                try:
                    return _run_desk_with_commandcode(
                        shortlist=shortlist,
                        shortlist_payload=shortlist_payload,
                        breadth=breadth,
                        config=cfg,
                        top_n=top_n,
                        capital=capital,
                        risk_pct=risk_pct,
                        max_per_sector=max_per_sector,
                        reward_r1=reward_r1,
                        reward_r2=reward_r2,
                        enable_news=enable_news,
                        news_source=news_source,
                        symbol_to_key=symbol_to_key,
                        symbol_to_isin=symbol_to_isin,
                        enable_enrichment=enable_enrichment,
                        upstox_access_token=upstox_access_token,
                        model=model,
                    )
                except Exception as exc:
                    logger.warning("Command Code trading desk failed (%s); falling back to rule-ranker.", exc)

        elif chosen == "gemini":
            if not os.environ.get("GEMINI_API_KEY"):
                logger.warning("GEMINI_API_KEY not set; falling back to deterministic trading desk.")
            else:
                try:
                    return asyncio.run(
                        _run_desk_with_sdk(
                            shortlist=shortlist,
                            shortlist_payload=shortlist_payload,
                            breadth=breadth,
                            config=cfg,
                            top_n=top_n,
                            capital=capital,
                            risk_pct=risk_pct,
                            max_per_sector=max_per_sector,
                            reward_r1=reward_r1,
                            reward_r2=reward_r2,
                            enable_news=enable_news,
                        )
                    )
                except ImportError:
                    logger.warning("google-antigravity SDK not installed; falling back to rule-ranker.")
                except Exception as exc:
                    logger.warning("Multi-agent SDK trading desk failed (%s); falling back to rule-ranker.", exc)

    return run_deterministic_desk(
        all_results,
        market_data=market_data,
        config=cfg,
        top_n=top_n,
        max_pool=max_pool,
        capital=capital,
        risk_pct=risk_pct,
        max_per_sector=max_per_sector,
        reward_r1=reward_r1,
        reward_r2=reward_r2,
    )
