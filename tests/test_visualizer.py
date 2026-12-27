"""Unit tests for chart bundle builder, AI checklist fallback, and HTML renderer."""

from pathlib import Path

import pandas as pd

from ema_channel.ai_confirm import confirm_candidates
from ema_channel.config import StrategyConfig
from ema_channel.data_loader import resample_to_2h
from ema_channel.screener import scan_universe
from ema_channel.universe import StockInfo
from ema_channel.visualizer import build_chart_bundle, write_visual_outputs


def test_visualizer_and_checklist_output(tmp_path: Path):
    idx_d = pd.date_range("2026-01-01 09:15", periods=20, freq="1D", tz="Asia/Kolkata")
    closes_d = [100.0 + i * 2.0 for i in range(20)]
    df_1d = pd.DataFrame(
        {
            "Open": closes_d,
            "High": [c + 1.0 for c in closes_d],
            "Low": [c - 1.0 for c in closes_d],
            "Close": closes_d,
            "Volume": [1000.0] * 20,
        },
        index=idx_d,
    )

    idx_h = pd.date_range("2026-01-19 09:15", periods=15, freq="1h", tz="Asia/Kolkata")
    closes_h = [130.0] * 14 + [138.0]
    df_1h = pd.DataFrame(
        {
            "Open": closes_h,
            "High": [c + 0.8 for c in closes_h],
            "Low": [c - 0.8 for c in closes_h],
            "Close": closes_h,
            "Volume": [500.0] * 14 + [1500.0],
        },
        index=idx_h,
    )
    df_2h = resample_to_2h(df_1h)

    stock = StockInfo(symbol="DEMO", yf_ticker="DEMO.NS", company_name="Demo Ltd", industry="Tech")
    market_data = {"DEMO": {"1d": df_1d, "1h": df_1h, "2h": df_2h}}
    cfg = StrategyConfig(ema_length=9, entry_tf="either", exit_tf="1d", stop_loss_type="atr")

    scans = scan_universe([stock], market_data, cfg)
    assert len(scans) == 1
    assert scans[0].category == "ACTIVE_BREAKOUT"

    verdicts = confirm_candidates(scans, cfg, use_sdk=False)
    assert len(verdicts) == 1
    assert verdicts[0].verdict in {"CONFIRMED", "WAIT_PULLBACK", "SKIP"}
    assert verdicts[0].engine == "rule-checklist"

    bundle = build_chart_bundle(scans, market_data, verdicts, cfg, max_bars=30)
    assert bundle["count"] == 1
    assert len(bundle["items"][0]["timeframes"]["1d"]) == 20

    jp, hp = write_visual_outputs(bundle, tmp_path)
    assert jp.exists() and jp.stat().st_size > 100
    assert hp.exists() and "EMA High/Low Channel Visual Confirmation" in hp.read_text(encoding="utf-8")
