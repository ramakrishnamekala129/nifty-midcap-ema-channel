"""Multi-timeframe EMA High/Low Channel strategy alignment and signal generation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ema_channel.config import StrategyConfig
from ema_channel.indicators import add_atr, add_ema_channel, add_volume_ratio


def prepare_timeframe_df(df: pd.DataFrame, config: StrategyConfig) -> pd.DataFrame:
    """Attach EMA High/Low channel, ATR, and volume ratio to a single timeframe."""
    if df is None or df.empty:
        return pd.DataFrame()
    out = add_ema_channel(df, length=config.ema_length)
    out = add_atr(out, length=config.atr_length, col_name="atr")
    out = add_volume_ratio(out, window=20, col_name="vol_ratio")
    return out


def align_mtf_signals(
    df_1d: pd.DataFrame,
    df_1h: pd.DataFrame,
    df_2h: pd.DataFrame,
    config: StrategyConfig,
    strict_lookahead_free: bool = True,
) -> pd.DataFrame:
    """Build aligned entry/exit signals on the base execution timeframe.

    When `strict_lookahead_free=True` (used for backtesting), every intraday bar on
    trading date D sees ONLY the most recently completed daily bar strictly before D.
    When `strict_lookahead_free=False` (optional for live end-of-day scanning), each
    bar may see the latest available 1D bar on or before D.
    """
    d1 = prepare_timeframe_df(df_1d, config)
    h1 = prepare_timeframe_df(df_1h, config)
    h2 = prepare_timeframe_df(df_2h, config)

    if d1.empty:
        return pd.DataFrame()

    # Choose base execution dataframe
    if config.entry_tf == "2h":
        base = h2.copy()
        exec_tf = "2h"
    else:
        base = h1.copy()
        exec_tf = "1h"

    if base.empty:
        return pd.DataFrame()

    base = base.sort_index()
    base["exec_tf"] = exec_tf

    # Attach trading date as timezone-naive normalized Timestamp for clean merge_asof
    base_dates = pd.DatetimeIndex(base.index).tz_convert("Asia/Kolkata").normalize().tz_localize(None)
    base["_trade_date"] = base_dates

    d1_sorted = d1.sort_index().copy()
    d1_dates = pd.DatetimeIndex(d1_sorted.index).tz_convert("Asia/Kolkata").normalize().tz_localize(None)
    d1_sorted["_d1_date"] = d1_dates

    d1_cols = pd.DataFrame(
        {
            "_d1_date": d1_sorted["_d1_date"].values,
            "d1_close": d1_sorted["Close"].values,
            "d1_ema_high": d1_sorted["ema_high"].values,
            "d1_ema_low": d1_sorted["ema_low"].values,
            "d1_above_channel": d1_sorted["above_channel"].values,
            "d1_below_channel": d1_sorted["below_channel"].values,
            "d1_ema_high_slope_pct": d1_sorted["ema_high_slope_pct"].values,
            "d1_channel_width_pct": d1_sorted["channel_width_pct"].values,
            "d1_atr": d1_sorted["atr"].values,
        }
    ).drop_duplicates(subset=["_d1_date"], keep="last").sort_values("_d1_date")

    base_reset = base.reset_index()
    ts_col = base_reset.columns[0]

    merged = pd.merge_asof(
        base_reset.sort_values("_trade_date"),
        d1_cols,
        left_on="_trade_date",
        right_on="_d1_date",
        direction="backward",
        allow_exact_matches=not strict_lookahead_free,
    )

    # For entry_tf == "either", also align 2H breakout/below states onto the 1H index
    if config.entry_tf == "either" and not h2.empty:
        h2_sorted = h2.sort_index().copy()
        h2_cols = pd.DataFrame(
            {
                "_h2_ts": h2_sorted.index,
                "h2_breakout_up": h2_sorted["breakout_up"].values,
                "h2_above_channel": h2_sorted["above_channel"].values,
                "h2_below_channel": h2_sorted["below_channel"].values,
                "h2_ema_high": h2_sorted["ema_high"].values,
                "h2_ema_low": h2_sorted["ema_low"].values,
                "h2_close": h2_sorted["Close"].values,
            }
        ).sort_values("_h2_ts")

        merged = pd.merge_asof(
            merged.sort_values(ts_col),
            h2_cols,
            left_on=ts_col,
            right_on="_h2_ts",
            direction="backward",
            allow_exact_matches=True,
        )
        # Only count h2_breakout_up on the exact bar where the 2H candle starts/closes
        # to avoid firing the same 2H breakout twice across adjacent 1H bars.
        h2_bo_fresh = (
            merged["h2_breakout_up"].fillna(False).astype(bool)
            & (merged[ts_col] == merged["_h2_ts"])
        )
        merged["entry_breakout"] = merged["breakout_up"].fillna(False).astype(bool) | h2_bo_fresh
        merged["entry_source_tf"] = np.where(
            merged["breakout_up"].fillna(False).astype(bool) & h2_bo_fresh,
            "1h+2h",
            np.where(h2_bo_fresh, "2h", np.where(merged["breakout_up"].fillna(False).astype(bool), "1h", "")),
        )
    else:
        merged["h2_below_channel"] = np.nan
        merged["h2_ema_low"] = np.nan
        merged["entry_breakout"] = merged["breakout_up"].fillna(False).astype(bool)
        merged["entry_source_tf"] = np.where(merged["entry_breakout"], exec_tf, "")

    merged["trend_1d_ok"] = merged["d1_above_channel"].fillna(False).astype(bool)
    merged["entry_signal"] = merged["trend_1d_ok"] & merged["entry_breakout"]

    # Determine exit signal based on configured exit_tf
    exit_tf = config.exit_tf
    if exit_tf == "1d":
        merged["exit_channel_level"] = merged["d1_ema_low"]
        merged["exit_signal"] = merged["d1_below_channel"].fillna(False).astype(bool)
    elif exit_tf == "2h":
        if config.entry_tf == "2h":
            merged["exit_channel_level"] = merged["ema_low"]
            merged["exit_signal"] = merged["below_channel"].fillna(False).astype(bool)
        elif "h2_below_channel" in merged.columns and merged["h2_below_channel"].notna().any():
            merged["exit_channel_level"] = merged["h2_ema_low"]
            merged["exit_signal"] = merged["h2_below_channel"].fillna(False).astype(bool)
        else:
            merged["exit_channel_level"] = merged["ema_low"]
            merged["exit_signal"] = merged["below_channel"].fillna(False).astype(bool)
    else:
        # "1h" or "entry"
        merged["exit_channel_level"] = merged["ema_low"]
        merged["exit_signal"] = merged["below_channel"].fillna(False).astype(bool)

    merged = merged.set_index(ts_col).sort_index()
    merged.index.name = "Datetime"
    drop_cols = [c for c in ["_trade_date", "_d1_date", "_h2_ts"] if c in merged.columns]
    if drop_cols:
        merged = merged.drop(columns=drop_cols)

    return merged
