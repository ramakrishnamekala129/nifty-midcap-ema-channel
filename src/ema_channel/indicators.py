"""Technical indicators: EMA High/Low Channel and Wilder's ATR."""

from __future__ import annotations

import numpy as np
import pandas as pd


def add_ema_channel(
    df: pd.DataFrame,
    length: int = 9,
    prefix: str = "",
) -> pd.DataFrame:
    """Add EMA(High, length) and EMA(Low, length) channel columns to OHLCV DataFrame.

    Columns added (prefixed by `prefix` if given):
      - ema_high: EMA of High
      - ema_low: EMA of Low
      - ema_mid: Midline (ema_high + ema_low) / 2
      - channel_width_pct: (ema_high - ema_low) / ema_low * 100
      - ema_high_slope_pct: 1-bar % change in ema_high
      - above_channel: Close > ema_high
      - below_channel: Close < ema_low
      - in_channel: ema_low <= Close <= ema_high
      - breakout_up: fresh close above ema_high after prior bar was <= ema_high
      - breakdown_down: fresh close below ema_low after prior bar was >= ema_low
      - dist_to_high_pct: (Close - ema_high) / ema_high * 100
      - dist_to_low_pct: (Close - ema_low) / ema_low * 100
    """
    if df.empty:
        return df.copy()

    out = df.copy()
    p = prefix

    ema_high = out["High"].ewm(span=length, adjust=False).mean()
    ema_low = out["Low"].ewm(span=length, adjust=False).mean()
    ema_mid = (ema_high + ema_low) / 2.0

    above = out["Close"] > ema_high
    below = out["Close"] < ema_low

    prev_above = above.shift(1, fill_value=False).astype(bool)
    prev_below = below.shift(1, fill_value=False).astype(bool)

    out[f"{p}ema_high"] = ema_high
    out[f"{p}ema_low"] = ema_low
    out[f"{p}ema_mid"] = ema_mid
    out[f"{p}channel_width_pct"] = np.where(
        ema_low != 0, (ema_high - ema_low) / ema_low * 100.0, np.nan
    )
    out[f"{p}ema_high_slope_pct"] = ema_high.pct_change() * 100.0
    out[f"{p}above_channel"] = above
    out[f"{p}below_channel"] = below
    out[f"{p}in_channel"] = (~above) & (~below)
    out[f"{p}breakout_up"] = above & (~prev_above)
    out[f"{p}breakdown_down"] = below & (~prev_below)
    out[f"{p}dist_to_high_pct"] = np.where(
        ema_high != 0, (out["Close"] - ema_high) / ema_high * 100.0, np.nan
    )
    out[f"{p}dist_to_low_pct"] = np.where(
        ema_low != 0, (out["Close"] - ema_low) / ema_low * 100.0, np.nan
    )
    return out


def add_atr(
    df: pd.DataFrame,
    length: int = 14,
    col_name: str = "atr",
) -> pd.DataFrame:
    """Add Wilder's Average True Range (ATR) column to OHLCV DataFrame."""
    if df.empty:
        return df.copy()

    out = df.copy()
    prev_close = out["Close"].shift(1)

    tr1 = out["High"] - out["Low"]
    tr2 = (out["High"] - prev_close).abs()
    tr3 = (out["Low"] - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    out[col_name] = true_range.ewm(alpha=1.0 / length, adjust=False).mean()
    return out


def add_volume_ratio(
    df: pd.DataFrame,
    window: int = 20,
    col_name: str = "vol_ratio",
) -> pd.DataFrame:
    """Add ratio of current bar volume to rolling mean volume."""
    if df.empty:
        return df.copy()

    out = df.copy()
    if "Volume" not in out.columns:
        out[col_name] = np.nan
        return out

    avg_vol = out["Volume"].rolling(window=window, min_periods=1).mean()
    out[col_name] = np.where(avg_vol > 0, out["Volume"] / avg_vol, np.nan)
    return out
