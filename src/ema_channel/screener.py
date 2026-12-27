"""Live Nifty Midcap 100 screener for EMA High/Low Channel setups."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from ema_channel.config import StrategyConfig
from ema_channel.strategy import prepare_timeframe_df
from ema_channel.universe import StockInfo


@dataclass(frozen=True)
class ScanResult:
    """Latest multi-timeframe EMA High/Low Channel snapshot for a single stock."""

    symbol: str
    company_name: str
    industry: str
    category: str  # "ACTIVE_BREAKOUT", "UPTREND_CONTINUATION", "WATCHLIST", "BELOW_FILTER"
    close: float
    ema_length: int
    d1_status: str
    h2_status: str
    h1_status: str
    d1_dist_high_pct: float
    h2_dist_high_pct: float
    h1_dist_high_pct: float
    d1_slope_pct: float
    d1_channel_width_pct: float
    ltf_vol_ratio: float
    suggested_sl: float | None
    risk_to_sl_pct: float | None
    ema_low_exit: float
    entry_source_tf: str
    last_updated: str

    def to_dict(self) -> dict:
        return asdict(self)


def _tf_status(row: pd.Series) -> str:
    if bool(row.get("breakout_up", False)):
        return "BREAKOUT"
    if bool(row.get("above_channel", False)):
        return "ABOVE"
    if bool(row.get("below_channel", False)):
        return "BELOW"
    return "INSIDE"


def _compute_sl(close: float, atr_val: float, ema_low: float, config: StrategyConfig) -> tuple[float | None, float | None]:
    if config.stop_loss_type == "pct":
        sl = close * (1.0 - config.stop_loss_pct / 100.0)
    elif config.stop_loss_type == "atr" and np.isfinite(atr_val) and atr_val > 0:
        sl = close - config.atr_multiplier * atr_val
    else:
        sl = ema_low if np.isfinite(ema_low) and ema_low > 0 else None

    if sl is None or close <= 0:
        return None, None
    risk_pct = max((close - sl) / close * 100.0, 0.0)
    return round(float(sl), 2), round(float(risk_pct), 2)


def scan_symbol(
    stock: StockInfo,
    tfs: dict[str, pd.DataFrame],
    config: StrategyConfig,
) -> ScanResult | None:
    """Evaluate a single stock across 1D, 2H, and 1H channels."""
    d1 = prepare_timeframe_df(tfs.get("1d", pd.DataFrame()), config)
    h1 = prepare_timeframe_df(tfs.get("1h", pd.DataFrame()), config)
    h2 = prepare_timeframe_df(tfs.get("2h", pd.DataFrame()), config)

    if d1.empty or (h1.empty and h2.empty):
        return None

    r1d = d1.iloc[-1]
    rh1 = h1.iloc[-1] if not h1.empty else r1d
    rh2 = h2.iloc[-1] if not h2.empty else rh1

    d1_status = _tf_status(r1d)
    h1_status = _tf_status(rh1) if not h1.empty else "N/A"
    h2_status = _tf_status(rh2) if not h2.empty else "N/A"

    d1_above = bool(r1d["above_channel"])
    h1_bo = bool(rh1["breakout_up"]) if not h1.empty else False
    h2_bo = bool(rh2["breakout_up"]) if not h2.empty else False
    h1_above = bool(rh1["above_channel"]) if not h1.empty else False
    h2_above = bool(rh2["above_channel"]) if not h2.empty else False

    entry_source = ""
    if config.entry_tf == "1h":
        ltf_bo = h1_bo
        ltf_above = h1_above
        ltf_row = rh1
        if h1_bo:
            entry_source = "1h"
    elif config.entry_tf == "2h":
        ltf_bo = h2_bo
        ltf_above = h2_above
        ltf_row = rh2
        if h2_bo:
            entry_source = "2h"
    else:
        ltf_bo = h1_bo or h2_bo
        ltf_above = h1_above or h2_above
        ltf_row = rh1 if h1_bo else (rh2 if h2_bo else rh1)
        if h1_bo and h2_bo:
            entry_source = "1h+2h"
        elif h1_bo:
            entry_source = "1h"
        elif h2_bo:
            entry_source = "2h"

    ltf_dist = float(ltf_row.get("dist_to_high_pct", np.nan))
    if d1_above and ltf_bo:
        category = "ACTIVE_BREAKOUT"
    elif d1_above and ltf_above:
        category = "UPTREND_CONTINUATION"
    elif d1_above and np.isfinite(ltf_dist) and -config.watchlist_pct <= ltf_dist <= 0:
        category = "WATCHLIST"
    else:
        category = "BELOW_FILTER"

    close_val = float(ltf_row["Close"])
    ema_low_exit = float(r1d["ema_low"] if config.exit_tf == "1d" else (rh2["ema_low"] if config.exit_tf == "2h" else ltf_row["ema_low"]))
    sl_val, risk_pct = _compute_sl(close_val, float(ltf_row.get("atr", np.nan)), ema_low_exit, config)

    ts = ltf_row.name
    last_updated = ts.isoformat() if hasattr(ts, "isoformat") else str(ts)

    return ScanResult(
        symbol=stock.symbol,
        company_name=stock.company_name,
        industry=stock.industry,
        category=category,
        close=round(close_val, 2),
        ema_length=config.ema_length,
        d1_status=d1_status,
        h2_status=h2_status,
        h1_status=h1_status,
        d1_dist_high_pct=round(float(r1d.get("dist_to_high_pct", 0.0)), 2),
        h2_dist_high_pct=round(float(rh2.get("dist_to_high_pct", 0.0)), 2),
        h1_dist_high_pct=round(float(rh1.get("dist_to_high_pct", 0.0)), 2),
        d1_slope_pct=round(float(r1d.get("ema_high_slope_pct", 0.0)) if np.isfinite(r1d.get("ema_high_slope_pct", np.nan)) else 0.0, 2),
        d1_channel_width_pct=round(float(r1d.get("channel_width_pct", 0.0)) if np.isfinite(r1d.get("channel_width_pct", np.nan)) else 0.0, 2),
        ltf_vol_ratio=round(float(ltf_row.get("vol_ratio", 0.0)) if np.isfinite(ltf_row.get("vol_ratio", np.nan)) else 0.0, 2),
        suggested_sl=sl_val,
        risk_to_sl_pct=risk_pct,
        ema_low_exit=round(ema_low_exit, 2),
        entry_source_tf=entry_source,
        last_updated=last_updated,
    )


def scan_universe(
    stocks: list[StockInfo],
    market_data: dict[str, dict[str, pd.DataFrame]],
    config: StrategyConfig,
) -> list[ScanResult]:
    """Scan all stocks and sort by category priority then proximity to breakout."""
    priority = {
        "ACTIVE_BREAKOUT": 0,
        "WATCHLIST": 1,
        "UPTREND_CONTINUATION": 2,
        "BELOW_FILTER": 3,
    }
    results: list[ScanResult] = []
    for stock in stocks:
        tfs = market_data.get(stock.symbol)
        if not tfs:
            continue
        res = scan_symbol(stock, tfs, config)
        if res is not None:
            results.append(res)

    results.sort(key=lambda r: (priority.get(r.category, 9), abs(r.h1_dist_high_pct)))
    return results
