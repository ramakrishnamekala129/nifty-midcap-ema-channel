"""Unit tests for the Google Antigravity SDK multi-agent trading desk."""

from __future__ import annotations

import pandas as pd

from ema_channel.config import StrategyConfig
from ema_channel.screener import ScanResult
from ema_channel.trading_desk import (
    apply_risk_guardrails,
    build_shortlist,
    build_trading_desk_config,
    compute_breadth_summary,
    run_trading_desk,
)
from ema_channel.visualizer import build_chart_bundle, render_html_report


def _make_scan(
    symbol: str,
    industry: str,
    category: str,
    d1_status: str,
    h2_status: str = "ABOVE",
    h1_status: str = "BREAKOUT",
    close: float = 500.0,
    sl: float = 490.0,
    d1_dist: float = 0.2,
    slope: float = 0.25,
    vol: float = 1.4,
) -> ScanResult:
    risk_pct = round((close - sl) / close * 100.0, 2)
    return ScanResult(
        symbol=symbol,
        company_name=f"{symbol} Ltd",
        industry=industry,
        category=category,
        close=close,
        ema_length=9,
        d1_status=d1_status,
        h2_status=h2_status,
        h1_status=h1_status,
        d1_dist_high_pct=d1_dist,
        h2_dist_high_pct=0.2,
        h1_dist_high_pct=0.1,
        d1_slope_pct=slope,
        d1_channel_width_pct=2.5,
        ltf_vol_ratio=vol,
        suggested_sl=sl,
        risk_to_sl_pct=risk_pct,
        ema_low_exit=sl,
        entry_source_tf="1h+2h",
        last_updated="2026-12-26T15:15:00+05:30",
    )


def test_compute_breadth_summary() -> None:
    results = [
        _make_scan("A", "Tech", "ACTIVE_BREAKOUT", "BREAKOUT"),
        _make_scan("B", "Tech", "UPTREND_CONTINUATION", "ABOVE"),
        _make_scan("C", "Auto", "BELOW_FILTER", "INSIDE", d1_dist=-0.5),
        _make_scan("D", "Bank", "BELOW_FILTER", "BELOW", d1_dist=-4.0),
    ]
    breadth = compute_breadth_summary(results)
    assert breadth["total"] == 4
    assert breadth["above_or_breakout_pct"] == 50.0
    assert breadth["below_pct"] == 25.0
    assert breadth["suggested_regime"] == "RISK_ON"
    assert breadth["top_industries_bullish"]["Tech"] == 2


def test_build_shortlist_excludes_deep_below_and_caps_pool() -> None:
    results = [
        _make_scan("BO1", "Auto", "ACTIVE_BREAKOUT", "BREAKOUT"),
        _make_scan("IN1", "Oil", "BELOW_FILTER", "INSIDE", d1_dist=-0.3),
        _make_scan("IN_FAR", "Oil", "BELOW_FILTER", "INSIDE", d1_dist=-3.5),
        _make_scan("BEL1", "Bank", "BELOW_FILTER", "BELOW", d1_dist=-1.0),
    ]
    shortlist, payload = build_shortlist(results, max_pool=2, max_below_high_pct=2.0)
    syms = [r.symbol for r in shortlist]
    assert syms == ["BO1", "IN1"]
    assert "pre_score" in payload[0]


def test_apply_risk_guardrails_math() -> None:
    scan = _make_scan("BHEL", "Capital Goods", "ACTIVE_BREAKOUT", "BREAKOUT", close=450.0, sl=441.0)
    entry = apply_risk_guardrails(
        rank=1,
        scan_res=scan,
        verdict="CONFIRMED",
        quality_grade="A+",
        entry_type="MARKET_BREAKOUT",
        entry_price=450.0,
        news_sentiment="NEUTRAL",
        confidence=88,
        engine="rule-ranker",
        rationale="Clean setup",
        notes={"screening": "ok"},
        capital=100000.0,
        risk_pct_budget=1.0,
        reward_r1=2.0,
        reward_r2=3.0,
    )
    # risk = 9.0/share, budget = 1000 Rs -> floor(1000/9) = 111 qty
    assert entry.stop_loss == 441.0
    assert entry.target_1 == 468.0
    assert entry.target_2 == 477.0
    assert entry.quantity == 111
    assert entry.capital_required == round(111 * 450.0, 2)


def test_build_trading_desk_config_scopes_search_web_to_news_agent() -> None:
    cfg_with_news = build_trading_desk_config(enable_news=True)
    assert len(cfg_with_news.subagents) == 6
    news_agent = next(s for s in cfg_with_news.subagents if s.name == "news_catalyst_agent")
    other_agents = [s for s in cfg_with_news.subagents if s.name != "news_catalyst_agent"]
    assert news_agent.capabilities.enabled_tools is not None
    assert len(news_agent.capabilities.enabled_tools) == 1
    assert all(not a.capabilities.enabled_tools for a in other_agents)

    cfg_no_news = build_trading_desk_config(enable_news=False)
    news_agent_off = next(s for s in cfg_no_news.subagents if s.name == "news_catalyst_agent")
    assert not news_agent_off.capabilities.enabled_tools


def test_deterministic_desk_enforces_sector_cap_and_renders_html() -> None:
    results = [
        _make_scan("T1", "Tech", "ACTIVE_BREAKOUT", "BREAKOUT"),
        _make_scan("T2", "Tech", "ACTIVE_BREAKOUT", "BREAKOUT"),
        _make_scan("T3", "Tech", "ACTIVE_BREAKOUT", "BREAKOUT"),
        _make_scan("A1", "Auto", "WATCHLIST", "ABOVE", h2_status="INSIDE", h1_status="INSIDE"),
    ]
    desk = run_trading_desk(
        results,
        market_data={},
        config=StrategyConfig(),
        top_n=3,
        max_per_sector=2,
        use_sdk=False,
    )
    assert desk.engine == "rule-ranker"
    assert [e.symbol for e in desk.entries] == ["T1", "T2", "A1"]

    verdicts = [e.to_confirmation_verdict() for e in desk.entries]
    scans = [r for r in results if r.symbol in {e.symbol for e in desk.entries}]
    empty_tfs = {s.symbol: {"1d": pd.DataFrame(), "2h": pd.DataFrame(), "1h": pd.DataFrame()} for s in scans}
    bundle = build_chart_bundle(scans, empty_tfs, verdicts, StrategyConfig())
    html = render_html_report(bundle)
    assert "T1" in html and "A1" in html
