"""Unit tests for Phase 1 Upstox API enrichment helpers."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from ema_channel.upstox_client import UpstoxClient
from ema_channel.upstox_enrichment import (
    estimate_round_trip_charges,
    fetch_fundamentals_for_pool,
    fetch_macro_context,
)


def _mock_resp(status_code: int, json_data: dict | None = None) -> MagicMock:
    r = MagicMock()
    r.status_code = status_code
    r.text = ""
    r.json.return_value = json_data or {}
    return r


def test_upstox_client_macro_and_fundamental_methods() -> None:
    session = MagicMock()
    session.get.side_effect = [
        _mock_resp(
            200,
            {"status": "success", "data": {"NSE_EQ|CASH": [{"time_stamp": 1777487400000, "buy_amount": 5000, "sell_amount": 4000}]}},
        ),
        _mock_resp(
            200,
            {"status": "success", "data": {"NSE_EQ|CASH": [{"time_stamp": 1777487400000, "buy_amount": 3000, "sell_amount": 2500}]}},
        ),
        _mock_resp(
            200,
            {"status": "success", "data": {"pcr": 0.92, "expiry_date": "2026-12-31", "spot_closing_price": 24100}},
        ),
    ]
    client = UpstoxClient(access_token="tok", request_delay_s=0.0, session=session)
    ctx = fetch_macro_context(client)
    assert ctx["fii"]["NSE_EQ|CASH"]["net_amount"] == 1000.0
    assert ctx["dii"]["net_amount"] == 500.0
    assert ctx["nifty_pcr"]["pcr"] == 0.92


def test_fetch_fundamentals_caches_24h(tmp_path: Path) -> None:
    client = MagicMock(spec=UpstoxClient)
    client.get_key_ratios.return_value = [{"name": "ROE", "company_value": "16%", "sector_value": "12%"}]
    client.get_share_holdings.return_value = [
        {
            "category": "fii",
            "history": [
                {"period": "Sep 2026", "value": 18.5},
                {"period": "Jun 2026", "value": 17.5},
            ],
        }
    ]
    client.get_corporate_actions.return_value = [
        {"name": "Dividend", "expiry_date": "14 Aug 2026", "amount": 5.5, "ratio": None}
    ]

    first = fetch_fundamentals_for_pool([("BHEL", "INE257A01026")], client, cache_dir=tmp_path)
    assert first["BHEL"]["share_holdings"]["fii"]["qoq_delta"] == 1.0
    assert first["BHEL"]["corporate_actions"][0]["name"] == "Dividend"
    assert client.get_key_ratios.call_count == 1

    # Second call hits disk cache
    second = fetch_fundamentals_for_pool([("BHEL", "INE257A01026")], client, cache_dir=tmp_path)
    assert second["BHEL"]["key_ratios"][0]["name"] == "ROE"
    assert client.get_key_ratios.call_count == 1


def test_estimate_round_trip_charges() -> None:
    client = MagicMock(spec=UpstoxClient)
    client.get_brokerage.side_effect = [{"total": 52.5}, {"total": 72.5}]
    total = estimate_round_trip_charges(client, "NSE_EQ|INE257A01026", 100, 450.0, 468.0)
    assert total == 125.0
    assert client.get_brokerage.call_count == 2
