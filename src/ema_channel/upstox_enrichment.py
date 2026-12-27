"""Cached Upstox API enrichment helpers for the multi-agent trading desk.

Provides compact, token-friendly summaries for:
  - market_regime_agent: FII/DII institutional flows & Nifty 50 PCR
  - trade_quality_agent: Key financial ratios (vs sector) & shareholding QoQ deltas
  - news_catalyst_agent: Corporate actions (dividends, splits, bonus, rights)
  - risk_assessment_agent: Exact round-trip brokerage, STT, stamp duty, GST & DP charges
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from ema_channel.config import CACHE_DIR, IST_TZ
from ema_channel.upstox_client import UpstoxAuthError, UpstoxClient, UpstoxError

logger = logging.getLogger(__name__)
_IST_ZONE = ZoneInfo(IST_TZ)


def _summarize_flow_series(records: list[dict] | None) -> dict:
    if not records:
        return {}
    latest = records[0]
    buy = float(latest.get("buy_amount") or 0.0)
    sell = float(latest.get("sell_amount") or 0.0)
    net = buy - sell
    long_c = int(latest.get("total_long_contracts") or 0)
    short_c = int(latest.get("total_short_contracts") or 0)
    ts_ms = latest.get("time_stamp")
    dt_str = ""
    if ts_ms:
        try:
            dt_str = (
                datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=timezone.utc)
                .astimezone(_IST_ZONE)
                .date()
                .isoformat()
            )
        except (TypeError, ValueError):
            dt_str = ""

    out: dict = {
        "date": dt_str,
        "buy_amount": round(buy, 2),
        "sell_amount": round(sell, 2),
        "net_amount": round(net, 2),
    }
    if long_c or short_c:
        out["long_contracts"] = long_c
        out["short_contracts"] = short_c
        out["long_pct"] = round(long_c / max(long_c + short_c, 1) * 100.0, 1)
    return out


def fetch_macro_context(client: UpstoxClient) -> dict:
    """Fetch compact FII, DII, and Nifty 50 PCR context for market_regime_agent."""
    context: dict = {"fii": {}, "dii": {}, "nifty_pcr": {}}
    try:
        fii_raw = client.get_fii_data(
            data_types=("NSE_EQ|CASH", "NSE_FO|INDEX_FUTURES", "NSE_FO|STOCK_FUTURES"),
            interval="1D",
        )
        context["fii"] = {
            seg: _summarize_flow_series(recs)
            for seg, recs in fii_raw.items()
            if isinstance(recs, list) and recs
        }
    except UpstoxAuthError:
        raise
    except UpstoxError as exc:
        logger.debug("FII fetch skipped: %s", exc)

    try:
        dii_raw = client.get_dii_data(interval="1D")
        cash = dii_raw.get("NSE_EQ|CASH")
        if isinstance(cash, list) and cash:
            context["dii"] = _summarize_flow_series(cash)
    except UpstoxAuthError:
        raise
    except UpstoxError as exc:
        logger.debug("DII fetch skipped: %s", exc)

    # Walk back up to 3 calendar days if today is a weekend/holiday with no PCR
    today_ist = datetime.now(_IST_ZONE).date()
    for offset in range(4):
        check_date = (today_ist - timedelta(days=offset)).isoformat()
        try:
            pcr_raw = client.get_pcr(
                instrument_key="NSE_INDEX|Nifty 50",
                expiry="current_week",
                on_date=check_date,
                bucket_interval=60,
            )
            if pcr_raw and pcr_raw.get("pcr") is not None:
                context["nifty_pcr"] = {
                    "date": check_date,
                    "expiry_date": pcr_raw.get("expiry_date"),
                    "pcr": round(float(pcr_raw["pcr"]), 3),
                    "spot_close": pcr_raw.get("spot_closing_price"),
                }
                break
        except UpstoxAuthError:
            raise
        except UpstoxError as exc:
            logger.debug("PCR fetch skipped for %s: %s", check_date, exc)

    return context


def _compact_shareholdings(raw_list: list[dict]) -> dict[str, dict]:
    """Compute latest value and QoQ change for promoters/fii/other_dii/mutual_funds."""
    out: dict[str, dict] = {}
    for item in raw_list:
        cat = str(item.get("category", "")).strip()
        hist = item.get("history")
        if not cat or not isinstance(hist, list) or not hist:
            continue
        latest = hist[0]
        latest_val = float(latest.get("value") or 0.0)
        entry: dict = {"period": latest.get("period"), "value": round(latest_val, 2)}
        if len(hist) >= 2:
            prev_val = float(hist[1].get("value") or 0.0)
            entry["qoq_delta"] = round(latest_val - prev_val, 2)
        out[cat] = entry
    return out


def _compact_corp_actions(raw_list: list[dict], max_items: int = 3) -> list[dict]:
    out: list[dict] = []
    for item in raw_list[:max_items]:
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "name": item.get("name"),
                "ex_date": item.get("expiry_date"),
                "amount": item.get("amount"),
                "ratio": item.get("ratio"),
            }
        )
    return out


def fetch_fundamentals_for_pool(
    candidates: list[tuple[str, str]],
    client: UpstoxClient,
    cache_dir: Path = CACHE_DIR,
    ttl_hours: float = 24.0,
) -> dict[str, dict]:
    """Fetch & cache (24h TTL) key ratios, shareholding QoQ, and corporate actions.

    Args:
        candidates: List of (symbol, isin) pairs.
        client: Authenticated UpstoxClient.
        cache_dir: Directory to store per-symbol JSON cache files.
        ttl_hours: Cache freshness window in hours.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, dict] = {}

    for sym, isin in candidates:
        clean_isin = (isin or "").strip().upper()
        if not clean_isin:
            continue

        cpath = cache_dir / f"upstox_fundamentals_{sym}.json"
        if cpath.exists():
            age_h = (time.time() - cpath.stat().st_mtime) / 3600.0
            if age_h <= ttl_hours:
                try:
                    cached = json.loads(cpath.read_text(encoding="utf-8"))
                    if isinstance(cached, dict):
                        results[sym] = cached
                        continue
                except Exception:
                    pass

        bundle: dict = {
            "key_ratios": [],
            "share_holdings": {},
            "corporate_actions": [],
        }
        try:
            bundle["key_ratios"] = client.get_key_ratios(clean_isin)
        except UpstoxAuthError:
            raise
        except UpstoxError as exc:
            logger.debug("Key ratios skipped for %s: %s", sym, exc)

        try:
            raw_sh = client.get_share_holdings(clean_isin)
            bundle["share_holdings"] = _compact_shareholdings(raw_sh)
        except UpstoxAuthError:
            raise
        except UpstoxError as exc:
            logger.debug("Share holdings skipped for %s: %s", sym, exc)

        try:
            raw_ca = client.get_corporate_actions(clean_isin)
            bundle["corporate_actions"] = _compact_corp_actions(raw_ca, max_items=3)
        except UpstoxAuthError:
            raise
        except UpstoxError as exc:
            logger.debug("Corporate actions skipped for %s: %s", sym, exc)

        if bundle["key_ratios"] or bundle["share_holdings"] or bundle["corporate_actions"]:
            try:
                cpath.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
            except OSError:
                pass
        results[sym] = bundle

    return results


def estimate_round_trip_charges(
    client: UpstoxClient,
    instrument_key: str,
    quantity: int,
    entry_price: float,
    target_price: float,
    product: str = "D",
) -> float:
    """Sum exact BUY + SELL delivery charges from GET /v2/charges/brokerage."""
    if not instrument_key or quantity <= 0 or entry_price <= 0 or target_price <= 0:
        return 0.0
    total = 0.0
    try:
        buy = client.get_brokerage(
            instrument_token=instrument_key,
            quantity=quantity,
            price=entry_price,
            product=product,
            transaction_type="BUY",
        )
        sell = client.get_brokerage(
            instrument_token=instrument_key,
            quantity=quantity,
            price=target_price,
            product=product,
            transaction_type="SELL",
        )
        total = float(buy.get("total") or 0.0) + float(sell.get("total") or 0.0)
    except UpstoxAuthError:
        raise
    except UpstoxError as exc:
        logger.debug("Brokerage estimate skipped for %s: %s", instrument_key, exc)
        return 0.0
    return round(total, 2)
