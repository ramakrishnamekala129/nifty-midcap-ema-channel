"""Unit tests for EMA High/Low Channel, Wilder ATR, and volume ratio indicators."""

import numpy as np
import pandas as pd

from ema_channel.indicators import add_atr, add_ema_channel, add_volume_ratio


def _make_ohlcv(closes: list[float]) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01 09:15", periods=len(closes), freq="1h", tz="Asia/Kolkata")
    c = np.array(closes, dtype=float)
    return pd.DataFrame(
        {
            "Open": c - 0.5,
            "High": c + 1.0,
            "Low": c - 1.0,
            "Close": c,
            "Volume": np.arange(1, len(closes) + 1, dtype=float) * 100.0,
        },
        index=idx,
    )


def test_ema_channel_values_and_breakout():
    closes = [100.0] * 10 + [105.0, 108.0, 107.0, 95.0]
    df = _make_ohlcv(closes)
    out = add_ema_channel(df, length=9)

    expected_high = df["High"].ewm(span=9, adjust=False).mean()
    expected_low = df["Low"].ewm(span=9, adjust=False).mean()
    pd.testing.assert_series_equal(out["ema_high"], expected_high, check_names=False)
    pd.testing.assert_series_equal(out["ema_low"], expected_low, check_names=False)

    # Bar 10 jumps from 100 -> 105, breaking above EMA_High(9)
    assert bool(out["above_channel"].iloc[10]) is True
    assert bool(out["breakout_up"].iloc[10]) is True
    # Bar 11 stays above channel, so it is NOT a fresh breakout
    assert bool(out["above_channel"].iloc[11]) is True
    assert bool(out["breakout_up"].iloc[11]) is False
    # Bar 13 drops to 95, breaking below EMA_Low(9)
    assert bool(out["below_channel"].iloc[13]) is True
    assert bool(out["breakdown_down"].iloc[13]) is True


def test_atr_and_volume_ratio():
    df = _make_ohlcv([100.0 + i for i in range(25)])
    out = add_atr(df, length=14)
    out = add_volume_ratio(out, window=20)

    assert "atr" in out.columns
    assert np.isfinite(out["atr"].iloc[-1])
    assert out["atr"].iloc[-1] > 0
    assert out["vol_ratio"].iloc[-1] > 1.0
