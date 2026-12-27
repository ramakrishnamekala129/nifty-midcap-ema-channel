"""Unit tests for Upstox News API (GET /v2/news) and optional RSS/DuckDuckGo fallback."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ema_channel.news_fetcher import (
    NewsHeadline,
    fetch_stock_news,
    fetch_upstox_news_for_candidates,
    parse_google_news_rss,
)
from ema_channel.upstox_client import UpstoxAuthError, UpstoxClient

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>BHEL NSE stock news - Google News</title>
    <item>
      <title>BHEL wins Rs 5,000 crore power order - Economic Times</title>
      <link>https://example.com/bhel-order</link>
      <pubDate>Sun, 27 Dec 2026 06:00:00 GMT</pubDate>
      <source url="https://economictimes.indiatimes.com">Economic Times</source>
    </item>
    <item>
      <title>BHEL Q3 outlook remains strong - Mint</title>
      <link>https://example.com/bhel-q3</link>
      <pubDate>Sat, 26 Dec 2026 10:00:00 GMT</pubDate>
      <source url="https://www.livemint.com">Mint</source>
    </item>
  </channel>
</rss>
"""


def _mock_resp(status_code: int, json_data: dict | None = None, text: str = "") -> MagicMock:
    r = MagicMock()
    r.status_code = status_code
    r.text = text
    r.json.return_value = json_data or {}
    return r


def test_upstox_client_get_news_sends_params_and_enforces_limit() -> None:
    session = MagicMock()
    session.get.return_value = _mock_resp(
        200,
        {
            "status": "success",
            "data": {
                "NSE_EQ|INE257A01026": [
                    {
                        "heading": "BHEL bags order",
                        "summary": "New thermal order",
                        "article_link": "https://upstox.com/news/bhel",
                        "published_time": 1776251261821,
                    }
                ]
            },
        },
    )
    client = UpstoxClient(access_token="tok", request_delay_s=0.0, session=session)
    data = client.get_news(
        category="instrument_keys",
        instrument_keys=["NSE_EQ|INE257A01026", "NSE_EQ|INE347G01014"],
    )
    assert "NSE_EQ|INE257A01026" in data
    call_kwargs = session.get.call_args.kwargs
    assert call_kwargs["params"]["category"] == "instrument_keys"
    assert call_kwargs["params"]["instrument_keys"] == "NSE_EQ|INE257A01026,NSE_EQ|INE347G01014"

    with pytest.raises(ValueError, match="at most 30"):
        client.get_news(
            category="instrument_keys",
            instrument_keys=[f"NSE_EQ|K{i}" for i in range(31)],
        )


def test_fetch_upstox_news_batches_over_30_keys_and_formats_ist() -> None:
    client = MagicMock(spec=UpstoxClient)
    client.get_news.side_effect = [
        {
            "NSE_EQ|K0": [
                {
                    "heading": "Older",
                    "summary": "S1",
                    "article_link": "https://upstox.com/1",
                    "published_time": 1776200000000,
                },
                {
                    "heading": "Newer",
                    "summary": "S2",
                    "article_link": "https://upstox.com/2",
                    "published_time": 1776251261821,
                },
            ]
        },
        {},
    ]
    candidates = [(f"SYM{i}", f"NSE_EQ|K{i}") for i in range(32)]
    res = fetch_upstox_news_for_candidates(candidates, client=client, max_items=1)
    assert client.get_news.call_count == 2
    assert len(res["SYM0"]) == 1
    assert res["SYM0"][0]["title"] == "Newer"
    assert res["SYM0"][0]["summary"] == "S2"
    assert res["SYM0"][0]["provider"] == "upstox-news"
    assert "+05:30" in res["SYM0"][0]["published"]
    assert res["SYM31"] == []


def test_fetch_upstox_news_handles_auth_error_gracefully() -> None:
    client = MagicMock(spec=UpstoxClient)
    client.get_news.side_effect = UpstoxAuthError("expired")
    res = fetch_upstox_news_for_candidates([("BHEL", "NSE_EQ|INE257A01026")], client=client)
    assert res == {"BHEL": []}


def test_parse_google_news_rss() -> None:
    items = parse_google_news_rss(SAMPLE_RSS, max_items=5)
    assert len(items) == 2
    assert items[0].source == "Economic Times"
    assert items[0].provider == "google-news-rss"
    assert "5,000 crore" in items[0].title


def test_fetch_stock_news_falls_back_to_google_news_rss() -> None:
    session = MagicMock()
    session.get.return_value = _mock_resp(200, text=SAMPLE_RSS)

    with patch("ema_channel.news_fetcher._fetch_duckduckgo", return_value=[]):
        items = fetch_stock_news("BHEL", company_name="BHEL Ltd", max_items=2, session=session)

    assert len(items) == 2
    assert items[0].provider == "google-news-rss"
    called_url = session.get.call_args.args[0]
    assert "hl=en-IN" in called_url and "BHEL" in called_url


def test_fetch_stock_news_prefers_duckduckgo_when_available() -> None:
    ddg_item = NewsHeadline(
        title="BHEL breakout alert",
        source="Reuters",
        published="2026-12-27",
        url="https://example.com/ddg",
        provider="duckduckgo",
    )
    session = MagicMock()
    with patch("ema_channel.news_fetcher._fetch_duckduckgo", return_value=[ddg_item]):
        items = fetch_stock_news("BHEL", session=session)

    assert items == [ddg_item]
    session.get.assert_not_called()
