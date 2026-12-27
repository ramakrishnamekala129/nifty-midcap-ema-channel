"""Market data loading via yfinance, disk caching, and NSE 2H resampling."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

from ema_channel.config import DataConfig, IST_TZ

logger = logging.getLogger(__name__)

OHLCV_COLS = ["Open", "High", "Low", "Close", "Volume"]


def _normalize_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize yfinance OHLCV DataFrame columns, index timezone, and types."""
    if df is None or df.empty:
        return pd.DataFrame(columns=OHLCV_COLS)

    out = df.copy()
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = out.columns.get_level_values(0)

    rename_map = {}
    for col in out.columns:
        low = str(col).strip().lower()
        if low == "open":
            rename_map[col] = "Open"
        elif low == "high":
            rename_map[col] = "High"
        elif low == "low":
            rename_map[col] = "Low"
        elif low == "close":
            rename_map[col] = "Close"
        elif low == "volume":
            rename_map[col] = "Volume"

    out = out.rename(columns=rename_map)
    missing = [c for c in ["Open", "High", "Low", "Close"] if c not in out.columns]
    if missing:
        return pd.DataFrame(columns=OHLCV_COLS)

    if "Volume" not in out.columns:
        out["Volume"] = 0.0

    out = out[OHLCV_COLS].copy()
    for col in OHLCV_COLS:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.dropna(subset=["Open", "High", "Low", "Close"])
    if out.empty:
        return out

    idx = pd.DatetimeIndex(out.index)
    if idx.tz is None:
        idx = idx.tz_localize(IST_TZ)
    else:
        idx = idx.tz_convert(IST_TZ)
    out.index = idx
    out.index.name = "Datetime"

    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


def resample_to_2h(df_1h: pd.DataFrame) -> pd.DataFrame:
    """Resample NSE 1H bars into session-aligned 2H bars in Asia/Kolkata time.

    NSE regular trading hours are 09:15–15:30 IST. Grouping strictly by trading
    date and anchoring at 09:15 ensures bars never bleed across overnight sessions:
      - Bucket 0: 09:15–11:15 (first 2 hourly bars)
      - Bucket 1: 11:15–13:15
      - Bucket 2: 13:15–15:15
      - Bucket 3: 15:15–15:30 (tail bar, merged only if its own timestamp exists)
    """
    if df_1h is None or df_1h.empty:
        return pd.DataFrame(columns=OHLCV_COLS)

    df = df_1h.copy()
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is None:
        idx = idx.tz_localize(IST_TZ)
    else:
        idx = idx.tz_convert(IST_TZ)
    df.index = idx
    df = df.sort_index()

    agg_spec = {
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum",
    }

    chunks: list[pd.DataFrame] = []
    for _, day_df in df.groupby(df.index.date, sort=True):
        day_start = day_df.index[0].normalize() + pd.Timedelta(hours=9, minutes=15)
        offset_mins = ((day_df.index - day_start).total_seconds() // 60).astype(int)
        # Assign every bar to a 120-minute bucket anchored at 09:15 IST.
        # Bars slightly before 09:15 are clamped into bucket 0.
        bucket = (offset_mins.to_numpy().clip(min=0) // 120).astype(int)
        grouped = day_df.groupby(bucket, sort=True).agg(agg_spec)
        # Use the first bar's timestamp inside each bucket as the candle timestamp.
        first_ts = day_df.index.to_series().groupby(bucket, sort=True).first()
        grouped.index = pd.DatetimeIndex(first_ts).tz_convert(IST_TZ)
        chunks.append(grouped)

    if not chunks:
        return pd.DataFrame(columns=OHLCV_COLS)

    out = pd.concat(chunks).sort_index()
    out.index.name = "Datetime"
    return out


def _cache_path(cache_dir: Path, ticker: str, interval: str, period: str) -> Path:
    safe_ticker = ticker.replace("^", "").replace("/", "_").replace(".", "_")
    return cache_dir / f"{safe_ticker}_{interval}_{period}.csv"


def _is_cache_fresh(path: Path, ttl_minutes: int) -> bool:
    if not path.exists():
        return False
    age_seconds = time.time() - path.stat().st_mtime
    return age_seconds <= ttl_minutes * 60


def _read_cache(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    return _normalize_ohlcv(df)


def _write_cache(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path)


def fetch_symbol_data(
    ticker: str,
    interval: str,
    period: str,
    config: DataConfig | None = None,
) -> pd.DataFrame:
    """Download OHLCV data for a single Yahoo Finance ticker with disk caching."""
    cfg = config or DataConfig()
    ttl = cfg.cache_ttl_daily_minutes if interval == "1d" else cfg.cache_ttl_hourly_minutes
    cpath = _cache_path(cfg.cache_dir, ticker, interval, period)

    if cfg.use_cache and _is_cache_fresh(cpath, ttl):
        try:
            cached = _read_cache(cpath)
            if not cached.empty:
                return cached
        except Exception as exc:
            logger.debug("Cache read failed for %s: %s", cpath, exc)

    last_err: Exception | None = None
    for attempt in range(2):
        try:
            raw = yf.download(
                tickers=ticker,
                period=period,
                interval=interval,
                auto_adjust=False,
                progress=False,
                threads=False,
            )
            norm = _normalize_ohlcv(raw)
            if not norm.empty:
                if cfg.use_cache:
                    _write_cache(cpath, norm)
                return norm
            break
        except Exception as exc:
            last_err = exc
            time.sleep(0.5 * (attempt + 1))

    if last_err:
        logger.warning("Failed downloading %s (%s): %s", ticker, interval, last_err)

    # Fallback to stale cache if available
    if cpath.exists():
        try:
            return _read_cache(cpath)
        except Exception:
            pass

    return pd.DataFrame(columns=OHLCV_COLS)


def fetch_multi_timeframe(
    ticker: str,
    config: DataConfig | None = None,
) -> dict[str, pd.DataFrame]:
    """Fetch 1D and 1H data for a ticker and derive session-aligned 2H bars."""
    cfg = config or DataConfig()
    df_1d = fetch_symbol_data(ticker, interval="1d", period=cfg.daily_period, config=cfg)
    df_1h = fetch_symbol_data(ticker, interval="1h", period=cfg.hourly_period, config=cfg)
    df_2h = resample_to_2h(df_1h) if not df_1h.empty else pd.DataFrame(columns=OHLCV_COLS)
    return {"1d": df_1d, "1h": df_1h, "2h": df_2h}
