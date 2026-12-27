"""Unit tests for Upstox API V3 client, chunking, caching, and ISIN universe mapping."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ema_channel.config import DataConfig
from ema_channel.data_loader import _cache_path, fetch_multi_timeframe_for_stock
from ema_channel.universe import load_nifty_midcap_100
from ema_channel.upstox_client import (
    UpstoxAuthError,
    UpstoxClient,
    UpstoxInvalidKeyError,
    build_date_chunks,
    candles_to_dataframe,
)


def _mock_response(status_code: int, json_data: dict | None = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.json.return_value = json_data or {}
    return resp


def test_universe_populates_isin_and_upstox_instrument_key() -> None:
    stocks = load_nifty_midcap_100()
    assert len(stocks) > 0
    for stock in stocks:
        assert stock.isin, f"Missing ISIN for {stock.symbol}"
        assert stock.upstox_instrument_key == f"NSE_EQ|{stock.isin}"


def test_build_date_chunks_hourly_limits() -> None:
    chunks = build_date_chunks(date(2025, 1, 1), date(2026, 12, 31), max_chunk_days=85)
    assert len(chunks) == 9
    assert chunks[0][0] == date(2025, 1, 1)
    assert chunks[-1][1] == date(2026, 12, 31)
    for start, end in chunks:
        assert (end - start).days + 1 <= 85


def test_candles_to_dataframe_normalizes_ist_and_deduplicates() -> None:
    candles = [
        ["2026-12-24T10:15:00+05:30", 101, 105, 100, 104, 1500, 0],
        ["2026-12-24T09:15:00+05:30", 100, 102, 99, 101, 1200, 0],
        ["2026-12-24T10:15:00+05:30", 101, 106, 100, 105, 1800, 0],  # duplicate, keep last
    ]
    df = candles_to_dataframe(candles)
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert len(df) == 2
    assert str(df.index.tz) == "Asia/Kolkata"
    assert df.index.is_monotonic_increasing
    assert df.iloc[1]["Close"] == 105
    assert df.iloc[1]["Volume"] == 1800


def test_missing_token_raises_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("UPSTOX_ACCESS_TOKEN", raising=False)
    with pytest.raises(UpstoxAuthError):
        UpstoxClient()


def test_http_401_raises_auth_error() -> None:
    session = MagicMock()
    session.get.return_value = _mock_response(401, text="Unauthorized")
    client = UpstoxClient(access_token="dummy", request_delay_s=0.0, session=session)
    with pytest.raises(UpstoxAuthError):
        client.fetch_historical_candles(
            "NSE_EQ|INE438A01022",
            interval="1d",
            period="30d",
            today=date(2026, 12, 27),
        )


def test_http_429_retries_and_succeeds() -> None:
    session = MagicMock()
    session.get.side_effect = [
        _mock_response(429, text="Too Many Requests"),
        _mock_response(
            200,
            {
                "status": "success",
                "data": {
                    "candles": [["2026-12-26T00:00:00+05:30", 440, 445, 438, 442, 10000, 0]]
                },
            },
        ),
        _mock_response(200, {"status": "success", "data": {"candles": []}}),
    ]
    client = UpstoxClient(access_token="dummy", request_delay_s=0.0, session=session)
    with patch("ema_channel.upstox_client.time.sleep"):
        df = client.fetch_historical_candles(
            "NSE_EQ|INE438A01022",
            interval="1d",
            period="30d",
            today=date(2026, 12, 27),
        )
    assert len(df) == 1
    assert df.iloc[0]["Close"] == 442
    assert session.get.call_count == 3


def test_http_400_invalid_instrument_key_raises_specific_error() -> None:
    session = MagicMock()
    session.get.return_value = _mock_response(400, text="Invalid Instrument key")
    client = UpstoxClient(access_token="dummy", request_delay_s=0.0, session=session)
    with pytest.raises(UpstoxInvalidKeyError):
        client.fetch_historical_candles(
            "NSE_EQ|BADISIN",
            interval="1d",
            period="30d",
            today=date(2026, 12, 27),
        )


def test_cache_path_namespaces_upstox_and_fetches_via_client(tmp_path: Path) -> None:
    upstox_cpath = _cache_path(tmp_path, "APOLLOTYRE", "1d", "2y", prefix="upstox")
    yf_cpath = _cache_path(tmp_path, "APOLLOTYRE.NS", "1d", "2y")
    assert upstox_cpath.name == "upstox_APOLLOTYRE_1d_2y.csv"
    assert yf_cpath.name == "APOLLOTYRE_NS_1d_2y.csv"

    session = MagicMock()
    session.get.side_effect = [
        _mock_response(
            200,
            {
                "status": "success",
                "data": {
                    "candles": [["2026-12-26T00:00:00+05:30", 440, 445, 438, 442, 10000, 0]]
                },
            },
        ),
        _mock_response(200, {"status": "success", "data": {"candles": []}}),
        _mock_response(
            200,
            {
                "status": "success",
                "data": {
                    "candles": [
                        ["2026-12-26T09:15:00+05:30", 440, 443, 439, 442, 2000, 0],
                        ["2026-12-26T10:15:00+05:30", 442, 445, 441, 444, 3000, 0],
                    ]
                },
            },
        ),
        _mock_response(200, {"status": "success", "data": {"candles": []}}),
    ]
    client = UpstoxClient(access_token="dummy", request_delay_s=0.0, session=session)
    stock = load_nifty_midcap_100(symbols=["APOLLOTYRE"])[0]
    cfg = DataConfig(
        source="upstox",
        daily_period="30d",
        hourly_period="30d",
        cache_dir=tmp_path,
    )
    bundle = fetch_multi_timeframe_for_stock(stock, config=cfg, upstox_client=client)
    assert len(bundle["1d"]) == 1
    assert len(bundle["1h"]) == 2
    assert len(bundle["2h"]) == 1
    assert (tmp_path / "upstox_APOLLOTYRE_1d_30d.csv").exists()
    assert (tmp_path / "upstox_APOLLOTYRE_1h_30d.csv").exists()
