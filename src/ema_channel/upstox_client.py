"""Lightweight Upstox Historical & Intraday Candle Data API V3 client."""

from __future__ import annotations

import logging
import os
import re
import time
from datetime import date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from ema_channel.config import IST_TZ, UPSTOX_API_BASE, UPSTOX_TOKEN_ENV

logger = logging.getLogger(__name__)

OHLCV_COLS = ["Open", "High", "Low", "Close", "Volume"]
_IST_ZONE = ZoneInfo(IST_TZ)


class UpstoxError(RuntimeError):
    """Base error for Upstox API interactions."""


class UpstoxAuthError(UpstoxError):
    """Raised when the Upstox access token is missing, invalid, or expired (HTTP 401)."""


class UpstoxInvalidKeyError(UpstoxError):
    """Raised when Upstox rejects an instrument key (HTTP 400)."""


def parse_period_days(period: str) -> int:
    """Convert shorthand periods like '2y', '6mo', '730d', '90d' into calendar days."""
    text = period.strip().lower()
    m = re.fullmatch(r"(\d+)\s*(y|mo|m|w|d)", text)
    if not m:
        raise ValueError(f"Unsupported period format: {period!r}")
    amount = int(m.group(1))
    unit = m.group(2)
    if unit == "y":
        return amount * 365
    if unit in {"mo", "m"}:
        return amount * 30
    if unit == "w":
        return amount * 7
    return amount


def interval_to_v3(interval: str) -> tuple[str, int]:
    """Map CLI/internal intervals ('1d', '1h', '2h') to Upstox V3 (unit, interval)."""
    low = interval.strip().lower()
    if low == "1d":
        return ("days", 1)
    if low == "1h":
        return ("hours", 1)
    if low == "2h":
        return ("hours", 2)
    raise ValueError(f"Unsupported Upstox interval: {interval!r}")


def build_date_chunks(
    start_date: date,
    end_date: date,
    max_chunk_days: int,
) -> list[tuple[date, date]]:
    """Split [start_date, end_date] inclusive into windows of at most max_chunk_days."""
    if start_date > end_date:
        return []
    chunks: list[tuple[date, date]] = []
    cur = start_date
    step = timedelta(days=max_chunk_days - 1)
    while cur <= end_date:
        chunk_end = min(cur + step, end_date)
        chunks.append((cur, chunk_end))
        cur = chunk_end + timedelta(days=1)
    return chunks


def candles_to_dataframe(candles: list[list] | None) -> pd.DataFrame:
    """Convert Upstox candle arrays [ts, o, h, l, c, v, oi] to IST OHLCV DataFrame."""
    if not candles:
        return pd.DataFrame(columns=OHLCV_COLS)

    rows = []
    for item in candles:
        if not item or len(item) < 6:
            continue
        rows.append((item[0], item[1], item[2], item[3], item[4], item[5]))

    if not rows:
        return pd.DataFrame(columns=OHLCV_COLS)

    df = pd.DataFrame(rows, columns=["Datetime", *OHLCV_COLS])
    idx = pd.to_datetime(df["Datetime"], errors="coerce", utc=True)
    df = df.assign(Datetime=idx).dropna(subset=["Datetime"])
    if df.empty:
        return pd.DataFrame(columns=OHLCV_COLS)

    df["Datetime"] = df["Datetime"].dt.tz_convert(IST_TZ)
    df = df.set_index("Datetime")
    for col in OHLCV_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Open", "High", "Low", "Close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df[OHLCV_COLS]


def resolve_upstox_token(explicit_token: str | None = None) -> str:
    """Resolve Upstox bearer token from explicit arg or UPSTOX_ACCESS_TOKEN env var."""
    token = (explicit_token or os.getenv(UPSTOX_TOKEN_ENV) or "").strip()
    if not token:
        raise UpstoxAuthError(
            f"Missing Upstox access token. Set the {UPSTOX_TOKEN_ENV} environment "
            "variable (or pass --source yfinance to fall back to Yahoo Finance)."
        )
    return token


class UpstoxClient:
    """HTTP client for Upstox Historical & Intraday Candle Data V3 endpoints."""

    def __init__(
        self,
        access_token: str | None = None,
        base_url: str = UPSTOX_API_BASE,
        request_delay_s: float = 0.05,
        timeout_s: float = 20.0,
        max_retries: int = 3,
        session: requests.Session | None = None,
    ) -> None:
        self.access_token = resolve_upstox_token(access_token)
        self.base_url = base_url.rstrip("/")
        self.request_delay_s = max(0.0, request_delay_s)
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.access_token}",
        }

    def _get_json(self, path: str, params: dict[str, str | int] | None = None) -> dict:
        url = f"{self.base_url}{path}"
        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            if self.request_delay_s > 0:
                time.sleep(self.request_delay_s)
            try:
                resp = self.session.get(
                    url,
                    headers=self._headers(),
                    params=params,
                    timeout=self.timeout_s,
                )
            except requests.RequestException as exc:
                last_err = exc
                time.sleep(0.5 * (2**attempt))
                continue

            if resp.status_code == 401:
                raise UpstoxAuthError(
                    f"Upstox rejected access token (HTTP 401). Generate a fresh daily "
                    f"token and update {UPSTOX_TOKEN_ENV}."
                )
            if resp.status_code == 429:
                wait_s = 1.5 * (2**attempt)
                logger.warning("Upstox rate limit (429) on %s; retrying in %.1fs", path, wait_s)
                time.sleep(wait_s)
                continue
            if resp.status_code == 400 and "instrument" in resp.text.lower():
                raise UpstoxInvalidKeyError(f"Invalid Upstox instrument key ({path}): {resp.text}")
            if resp.status_code >= 500:
                last_err = UpstoxError(f"Upstox server error HTTP {resp.status_code}: {resp.text}")
                time.sleep(0.5 * (2**attempt))
                continue
            if resp.status_code >= 400:
                raise UpstoxError(f"Upstox HTTP {resp.status_code} on {path}: {resp.text}")

            payload = resp.json()
            if isinstance(payload, dict) and payload.get("status") not in {None, "success"}:
                raise UpstoxError(f"Upstox API error on {path}: {payload}")
            return payload

        raise UpstoxError(f"Upstox request failed after {self.max_retries} attempts ({path}): {last_err}")

    def search_nse_instrument_key(self, symbol: str) -> str | None:
        """Look up an NSE equity instrument_key (e.g. 'NSE_EQ|INE...') by trading symbol."""
        sym = symbol.strip().upper().removesuffix(".NS")
        payload = self._get_json(
            "/v2/instruments/search",
            params={"query": sym, "exchanges": "NSE", "segments": "EQ", "records": 5},
        )
        items = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            return None

        for item in items:
            tsym = str(item.get("trading_symbol", "")).strip().upper()
            key = str(item.get("instrument_key", "")).strip()
            if tsym == sym and key:
                return key
        for item in items:
            key = str(item.get("instrument_key", "")).strip()
            if key:
                return key
        return None

    def get_news(
        self,
        category: str = "instrument_keys",
        instrument_keys: list[str] | None = None,
        page_number: int = 1,
        page_size: int = 100,
    ) -> dict[str, list[dict]]:
        """Fetch past-7-day news from GET /v2/news (max 30 instrument_keys per call)."""
        if category not in {"instrument_keys", "positions", "holdings"}:
            raise ValueError(f"Invalid Upstox news category: {category!r}")
        params: dict[str, str | int] = {
            "category": category,
            "page_number": max(1, min(100, page_number)),
            "page_size": max(1, min(100, page_size)),
        }
        if category == "instrument_keys":
            keys = [k.strip() for k in (instrument_keys or []) if k and k.strip()]
            if not keys:
                return {}
            if len(keys) > 30:
                raise ValueError("Upstox News API allows at most 30 instrument_keys per request")
            params["instrument_keys"] = ",".join(keys)

        payload = self._get_json("/v2/news", params=params)
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, dict) else {}

    def get_fii_data(
        self,
        data_types: tuple[str, ...] = (
            "NSE_EQ|CASH",
            "NSE_FO|INDEX_FUTURES",
            "NSE_FO|STOCK_FUTURES",
        ),
        interval: str = "1D",
        from_date: str | None = None,
    ) -> dict[str, list[dict]]:
        """Fetch Foreign Institutional Investor (FII) flows from GET /v2/market/fii."""
        params: list[tuple[str, str]] = [("data_type", dt) for dt in data_types]
        params.append(("interval", interval))
        if from_date:
            params.append(("from", from_date))
        payload = self._get_json("/v2/market/fii", params=params)  # type: ignore[arg-type]
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, dict) else {}

    def get_dii_data(
        self,
        interval: str = "1D",
        from_date: str | None = None,
    ) -> dict[str, list[dict]]:
        """Fetch Domestic Institutional Investor (DII) NSE cash flows from GET /v2/market/dii."""
        params: dict[str, str] = {"data_type": "NSE_EQ|CASH", "interval": interval}
        if from_date:
            params["from"] = from_date
        payload = self._get_json("/v2/market/dii", params=params)
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, dict) else {}

    def get_pcr(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        expiry: str = "current_week",
        on_date: str | None = None,
        bucket_interval: int = 60,
    ) -> dict:
        """Fetch Put-Call Ratio (PCR) from GET /v2/market/pcr."""
        target_date = on_date or datetime.now(_IST_ZONE).date().isoformat()
        params: dict[str, str | int] = {
            "instrument_key": instrument_key,
            "expiry": expiry,
            "date": target_date,
            "bucket_interval": bucket_interval,
        }
        payload = self._get_json("/v2/market/pcr", params=params)
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, dict) else {}

    def get_key_ratios(self, isin: str) -> list[dict]:
        """Fetch P/E, P/B, ROA, ROE, ROCE, EV/EBITDA vs sector from GET /v2/fundamentals/{isin}/key-ratios."""
        clean_isin = isin.strip().upper()
        if not clean_isin:
            return []
        payload = self._get_json(f"/v2/fundamentals/{clean_isin}/key-ratios")
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, list) else []

    def get_share_holdings(self, isin: str) -> list[dict]:
        """Fetch quarterly shareholding pattern from GET /v2/fundamentals/{isin}/share-holdings."""
        clean_isin = isin.strip().upper()
        if not clean_isin:
            return []
        payload = self._get_json(f"/v2/fundamentals/{clean_isin}/share-holdings")
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, list) else []

    def get_corporate_actions(self, isin: str) -> list[dict]:
        """Fetch dividends, bonus, splits, rights from GET /v2/fundamentals/{isin}/corporate-actions."""
        clean_isin = isin.strip().upper()
        if not clean_isin:
            return []
        payload = self._get_json(f"/v2/fundamentals/{clean_isin}/corporate-actions")
        data = payload.get("data") if isinstance(payload, dict) else None
        return data if isinstance(data, list) else []

    def get_brokerage(
        self,
        instrument_token: str,
        quantity: int,
        price: float,
        product: str = "D",
        transaction_type: str = "BUY",
    ) -> dict:
        """Fetch exact brokerage, STT, GST, stamp duty & DP charges from GET /v2/charges/brokerage."""
        if quantity <= 0 or price <= 0:
            return {}
        params: dict[str, str | int | float] = {
            "instrument_token": instrument_token,
            "quantity": int(quantity),
            "product": product,
            "transaction_type": transaction_type.upper(),
            "price": round(float(price), 2),
        }
        payload = self._get_json("/v2/charges/brokerage", params=params)  # type: ignore[arg-type]
        data = payload.get("data") if isinstance(payload, dict) else None
        charges = data.get("charges") if isinstance(data, dict) else None
        return charges if isinstance(charges, dict) else {}

    def fetch_historical_candles(
        self,
        instrument_key: str,
        interval: str,
        period: str,
        chunk_days_hourly: int = 85,
        today: date | None = None,
        include_intraday: bool = True,
    ) -> pd.DataFrame:
        """Fetch historical V3 candles (chunked for hourly) plus optional today's intraday bar."""
        unit, v3_interval = interval_to_v3(interval)
        encoded_key = quote(instrument_key, safe="")
        now_ist = today or datetime.now(_IST_ZONE).date()
        total_days = parse_period_days(period)
        start_date = now_ist - timedelta(days=total_days)
        hist_end = now_ist - timedelta(days=1)

        all_candles: list[list] = []
        if unit == "hours":
            ranges = build_date_chunks(start_date, hist_end, max_chunk_days=chunk_days_hourly)
        else:
            ranges = [(start_date, hist_end)] if start_date <= hist_end else []

        for from_d, to_d in ranges:
            path = (
                f"/v3/historical-candle/{encoded_key}/{unit}/{v3_interval}/"
                f"{to_d.isoformat()}/{from_d.isoformat()}"
            )
            payload = self._get_json(path)
            candles = (payload.get("data") or {}).get("candles") or []
            all_candles.extend(candles)

        if include_intraday:
            intraday_path = f"/v3/historical-candle/intraday/{encoded_key}/{unit}/{v3_interval}"
            try:
                intraday_payload = self._get_json(intraday_path)
                intraday_candles = (intraday_payload.get("data") or {}).get("candles") or []
                all_candles.extend(intraday_candles)
            except UpstoxAuthError:
                raise
            except UpstoxInvalidKeyError:
                raise
            except UpstoxError as exc:
                logger.debug("Intraday fetch skipped for %s (%s): %s", instrument_key, interval, exc)

        return candles_to_dataframe(all_candles)
