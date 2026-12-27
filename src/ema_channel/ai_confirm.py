"""AI visual confirmation powered by the Antigravity Python SDK (google-antigravity).

If `google-antigravity` is installed and `GEMINI_API_KEY` is set, this module spawns
a read-only Antigravity `Agent` to evaluate each Nifty Midcap candidate's multi-timeframe
EMA High/Low Channel structure and return structured confirmation verdicts.

When the SDK or API key is unavailable, it gracefully falls back to a deterministic
checklist evaluator so reports still render cleanly with an explicit `engine` label.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from dataclasses import asdict, dataclass

from ema_channel.config import StrategyConfig
from ema_channel.screener import ScanResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConfirmationItem:
    """Single pass/warn/fail visual confirmation checklist item."""

    name: str
    status: str  # "PASS", "WARN", "FAIL"
    detail: str


@dataclass(frozen=True)
class ConfirmationVerdict:
    """AI or rule-based visual confirmation decision for a stock candidate."""

    symbol: str
    verdict: str  # "CONFIRMED", "WAIT_PULLBACK", "SKIP"
    confidence: int  # 0..100
    engine: str  # "antigravity-sdk" or "rule-checklist"
    summary: str
    checklist: list[ConfirmationItem]

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "verdict": self.verdict,
            "confidence": self.confidence,
            "engine": self.engine,
            "summary": self.summary,
            "checklist": [asdict(item) for item in self.checklist],
        }


def evaluate_rule_checklist(res: ScanResult, config: StrategyConfig) -> ConfirmationVerdict:
    """Deterministic multi-timeframe visual confirmation checklist."""
    items: list[ConfirmationItem] = []
    score = 0

    # 1. Higher timeframe 1D trend alignment
    if res.d1_status in {"ABOVE", "BREAKOUT"}:
        items.append(ConfirmationItem("1D Above Channel", "PASS", f"1D {res.d1_status} ({res.d1_dist_high_pct:+.2f}% vs EMA High)"))
        score += 30
    else:
        items.append(ConfirmationItem("1D Above Channel", "FAIL", f"1D is {res.d1_status}"))

    # 2. 1D channel slope
    if res.d1_slope_pct > 0.15:
        items.append(ConfirmationItem("1D Channel Slope", "PASS", f"Rising ({res.d1_slope_pct:+.2f}%/bar)"))
        score += 15
    elif res.d1_slope_pct >= 0:
        items.append(ConfirmationItem("1D Channel Slope", "WARN", f"Flat ({res.d1_slope_pct:+.2f}%/bar)"))
        score += 8
    else:
        items.append(ConfirmationItem("1D Channel Slope", "FAIL", f"Falling ({res.d1_slope_pct:+.2f}%/bar)"))

    # 3. Breakout freshness / overextension
    ltf_dist = res.h1_dist_high_pct if res.entry_source_tf != "2h" else res.h2_dist_high_pct
    if res.category == "ACTIVE_BREAKOUT" and 0.0 <= ltf_dist <= config.extended_pct:
        items.append(ConfirmationItem("Entry Timing", "PASS", f"Fresh {res.entry_source_tf} breakout ({ltf_dist:+.2f}% above EMA High)"))
        score += 25
    elif res.category == "ACTIVE_BREAKOUT" and ltf_dist > config.extended_pct:
        items.append(ConfirmationItem("Entry Timing", "WARN", f"Extended breakout ({ltf_dist:+.2f}% > {config.extended_pct:.1f}%)"))
        score += 12
    elif res.category == "WATCHLIST":
        items.append(ConfirmationItem("Entry Timing", "WARN", f"Near breakout ({ltf_dist:+.2f}% below EMA High)"))
        score += 12
    else:
        items.append(ConfirmationItem("Entry Timing", "WARN", f"Continuation / non-fresh ({res.category})"))
        score += 10

    # 4. Risk definition
    if res.risk_to_sl_pct is not None and res.risk_to_sl_pct <= 6.0:
        items.append(ConfirmationItem("Risk to SL", "PASS", f"{res.risk_to_sl_pct:.2f}% to SL ({res.suggested_sl})"))
        score += 15
    elif res.risk_to_sl_pct is not None and res.risk_to_sl_pct <= 10.0:
        items.append(ConfirmationItem("Risk to SL", "WARN", f"Wide risk: {res.risk_to_sl_pct:.2f}% to SL"))
        score += 7
    else:
        items.append(ConfirmationItem("Risk to SL", "FAIL", f"Excessive or undefined risk ({res.risk_to_sl_pct}%)"))

    # 5. Volume confirmation
    if res.ltf_vol_ratio >= 1.2:
        items.append(ConfirmationItem("Volume Surge", "PASS", f"{res.ltf_vol_ratio:.2f}x 20-bar avg"))
        score += 15
    elif res.ltf_vol_ratio >= 0.8:
        items.append(ConfirmationItem("Volume Surge", "WARN", f"{res.ltf_vol_ratio:.2f}x 20-bar avg (average)"))
        score += 8
    else:
        items.append(ConfirmationItem("Volume Surge", "FAIL", f"{res.ltf_vol_ratio:.2f}x 20-bar avg (light)"))

    if score >= 75 and res.category == "ACTIVE_BREAKOUT":
        verdict = "CONFIRMED"
        summary = f"Clean multi-day setup: 1D {res.d1_status}, fresh {res.entry_source_tf} breakout, risk {res.risk_to_sl_pct}%."
    elif score >= 50 and res.d1_status in {"ABOVE", "BREAKOUT"}:
        verdict = "WAIT_PULLBACK"
        summary = f"1D trend intact ({res.d1_status}), wait for tighter entry or pullback near EMA High."
    else:
        verdict = "SKIP"
        summary = "Criteria insufficient for high-conviction multi-day hold entry."

    return ConfirmationVerdict(
        symbol=res.symbol,
        verdict=verdict,
        confidence=min(score, 100),
        engine="rule-checklist",
        summary=summary,
        checklist=items,
    )


def _extract_json_block(text: str) -> dict | None:
    """Extract the first JSON object from an LLM response string."""
    cleaned = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


async def _confirm_batch_with_sdk(
    candidates: list[ScanResult],
    config: StrategyConfig,
) -> list[ConfirmationVerdict]:
    """Run visual confirmation analysis using the Antigravity Python SDK."""
    from google.antigravity import Agent, LocalAgentConfig  # type: ignore[import-not-found]

    system_prompt = (
        "You are an institutional Indian equity swing-trading analyst specializing in "
        "Nifty Midcap 100 multi-day holds using the EMA High/Low Channel (length 9 or 13) "
        "across 1H, 2H, and 1D timeframes. Review each candidate strictly and objectively. "
        "Return ONLY valid JSON."
    )

    payload = [c.to_dict() for c in candidates]
    prompt = (
        f"Strategy config: ema_length={config.ema_length}, entry_tf={config.entry_tf}, "
        f"exit_tf={config.exit_tf}, stop_loss_type={config.stop_loss_type}, "
        f"extended_pct={config.extended_pct}.\n\n"
        f"Analyze these candidates:\n{json.dumps(payload, indent=2)}\n\n"
        "Respond with JSON matching this exact schema:\n"
        '{"verdicts": [{"symbol": "...", "verdict": "CONFIRMED|WAIT_PULLBACK|SKIP", '
        '"confidence": 0-100, "summary": "1-2 concise sentences"}]}'
    )

    agent_cfg = LocalAgentConfig(system_instructions=system_prompt)
    chunks: list[str] = []
    async with Agent(agent_cfg) as agent:
        response = await agent.chat(prompt)
        async for token in response:
            chunks.append(token)

    parsed = _extract_json_block("".join(chunks))
    if not parsed or "verdicts" not in parsed:
        raise ValueError("Antigravity SDK returned non-JSON or missing 'verdicts' key")

    by_symbol = {
        str(v.get("symbol", "")).upper(): v
        for v in parsed["verdicts"]
        if isinstance(v, dict)
    }

    results: list[ConfirmationVerdict] = []
    for cand in candidates:
        base = evaluate_rule_checklist(cand, config)
        ai_item = by_symbol.get(cand.symbol.upper())
        if not ai_item:
            results.append(base)
            continue

        verdict = str(ai_item.get("verdict", base.verdict)).upper()
        if verdict not in {"CONFIRMED", "WAIT_PULLBACK", "SKIP"}:
            verdict = base.verdict
        try:
            confidence = max(0, min(100, int(ai_item.get("confidence", base.confidence))))
        except (TypeError, ValueError):
            confidence = base.confidence
        summary = str(ai_item.get("summary", base.summary)).strip() or base.summary

        results.append(
            ConfirmationVerdict(
                symbol=cand.symbol,
                verdict=verdict,
                confidence=confidence,
                engine="antigravity-sdk",
                summary=summary,
                checklist=base.checklist,
            )
        )
    return results


def confirm_candidates(
    candidates: list[ScanResult],
    config: StrategyConfig,
    use_sdk: bool = True,
) -> list[ConfirmationVerdict]:
    """Confirm scan candidates with Antigravity SDK if available, else checklist fallback."""
    if not candidates:
        return []

    if use_sdk:
        if not os.environ.get("GEMINI_API_KEY"):
            logger.warning(
                "GEMINI_API_KEY not set; falling back to rule-based visual confirmation checklist."
            )
        else:
            try:
                return asyncio.run(_confirm_batch_with_sdk(candidates, config))
            except ImportError:
                logger.warning(
                    "google-antigravity SDK not installed (run `pip install -e '.[ai]'`); "
                    "falling back to rule-based checklist."
                )
            except Exception as exc:
                logger.warning(
                    "Antigravity SDK confirmation failed (%s); falling back to rule-based checklist.",
                    exc,
                )

    return [evaluate_rule_checklist(c, config) for c in candidates]
