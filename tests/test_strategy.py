"""Unit tests for lookahead-free multi-timeframe strategy alignment."""

import pandas as pd

from ema_channel.config import StrategyConfig
from ema_channel.data_loader import resample_to_2h
from ema_channel.strategy import align_mtf_signals


def test_strict_lookahead_free_daily_alignment():
    # Day 1: flat below channel; Day 2: huge spike above 1D channel
    d1_idx = pd.date_range("2026-03-01 09:15", periods=12, freq="1D", tz="Asia/Kolkata")
    d1_closes = [100.0] * 10 + [100.0, 150.0]
    df_1d = pd.DataFrame(
        {
            "Open": d1_closes,
            "High": [c + 1.0 for c in d1_closes],
            "Low": [c - 1.0 for c in d1_closes],
            "Close": d1_closes,
            "Volume": [1000.0] * 12,
        },
        index=d1_idx,
    )

    # Intraday 1H bars on Day 12 (2026-03-12) must see Day 11 (2026-03-11), NOT Day 12's close of 150
    h1_idx = pd.date_range("2026-03-12 09:15", periods=4, freq="1h", tz="Asia/Kolkata")
    df_1h = pd.DataFrame(
        {
            "Open": [100.0, 102.0, 104.0, 106.0],
            "High": [101.0, 103.0, 105.0, 107.0],
            "Low": [99.0, 101.0, 103.0, 105.0],
            "Close": [100.5, 102.5, 104.5, 106.5],
            "Volume": [500.0] * 4,
        },
        index=h1_idx,
    )
    df_2h = resample_to_2h(df_1h)

    cfg = StrategyConfig(ema_length=9, entry_tf="1h", exit_tf="1d")
    aligned = align_mtf_signals(df_1d, df_1h, df_2h, cfg, strict_lookahead_free=True)

    assert not aligned.empty
    # Every bar on 2026-03-12 should see d1_close == 100.0 (from 2026-03-11), NOT 150.0
    assert (aligned["d1_close"] == 100.0).all()
    assert (aligned["trend_1d_ok"] == False).all()  # noqa: E712
