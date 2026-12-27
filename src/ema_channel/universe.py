"""Fetch and cache the Nifty Midcap 100 stock universe."""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from ema_channel.config import FALLBACK_UNIVERSE_CSV, NSE_MIDCAP_100_URL

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StockInfo:
    """Metadata for a single NSE equity constituent."""

    symbol: str
    yf_ticker: str
    company_name: str
    industry: str
    isin: str = ""
    upstox_instrument_key: str = ""


def _parse_universe_df(df: pd.DataFrame) -> list[StockInfo]:
    """Normalize NSE constituent CSV DataFrame into StockInfo records."""
    df = df.rename(columns=lambda c: c.strip())
    if "Symbol" not in df.columns:
        raise ValueError("Universe CSV missing required 'Symbol' column")

    stocks: list[StockInfo] = []
    seen: set[str] = set()
    for _, row in df.iterrows():
        raw_sym = str(row["Symbol"]).strip().upper()
        if not raw_sym or raw_sym == "NAN" or raw_sym in seen:
            continue
        seen.add(raw_sym)
        raw_isin = str(row.get("ISIN Code", "")).strip().upper()
        isin = "" if not raw_isin or raw_isin == "NAN" else raw_isin
        instrument_key = f"NSE_EQ|{isin}" if isin else ""
        stocks.append(
            StockInfo(
                symbol=raw_sym,
                yf_ticker=f"{raw_sym}.NS",
                company_name=str(row.get("Company Name", raw_sym)).strip(),
                industry=str(row.get("Industry", "Unknown")).strip(),
                isin=isin,
                upstox_instrument_key=instrument_key,
            )
        )
    return stocks


def load_nifty_midcap_100(
    refresh: bool = False,
    fallback_csv: Path = FALLBACK_UNIVERSE_CSV,
    limit: int | None = None,
    symbols: list[str] | None = None,
) -> list[StockInfo]:
    """Load Nifty Midcap 100 stocks from NSE Indices CSV with local fallback.

    Args:
        refresh: If True, attempt to download fresh CSV from NSE Indices first.
        fallback_csv: Local CSV path used when offline or download fails.
        limit: Optional maximum number of constituents to return.
        symbols: Optional explicit symbol filter (e.g. ["DIXON", "POLYCAB"]).
    """
    df: pd.DataFrame | None = None

    if refresh or not fallback_csv.exists():
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept": "text/csv,*/*;q=0.8",
            "Referer": "https://www.niftyindices.com/",
        }
        try:
            resp = requests.get(NSE_MIDCAP_100_URL, headers=headers, timeout=15)
            resp.raise_for_status()
            parsed = pd.read_csv(io.StringIO(resp.text))
            if "Symbol" in [c.strip() for c in parsed.columns] and len(parsed) >= 50:
                df = parsed
                fallback_csv.parent.mkdir(parents=True, exist_ok=True)
                fallback_csv.write_text(resp.text, encoding="utf-8")
                logger.info("Downloaded %d Nifty Midcap 100 symbols", len(df))
        except Exception as exc:
            logger.warning("Could not fetch live NSE CSV (%s); using fallback", exc)

    if df is None:
        if not fallback_csv.exists():
            raise FileNotFoundError(f"Fallback universe CSV not found: {fallback_csv}")
        df = pd.read_csv(fallback_csv)

    stocks = _parse_universe_df(df)

    if symbols:
        wanted = {s.strip().upper().removesuffix(".NS") for s in symbols}
        found = [s for s in stocks if s.symbol in wanted]
        found_syms = {s.symbol for s in found}
        for sym in sorted(wanted - found_syms):
            found.append(
                StockInfo(
                    symbol=sym,
                    yf_ticker=f"{sym}.NS",
                    company_name=sym,
                    industry="Custom",
                )
            )
        stocks = found

    if limit is not None and limit > 0:
        stocks = stocks[:limit]

    return stocks
