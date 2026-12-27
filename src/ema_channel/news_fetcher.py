"""News headline fetcher for Indian equities.

Primary provider: Official Upstox News API (`GET /v2/news?category=instrument_keys`),
returning past-7-day headlines + summaries for up to 30 instrument keys per request.

Optional fallback (`news_source="rss"` or `"auto"`): DuckDuckGo (when `ddgs` is
installed and reachable) with Google News India RSS (`hl=en-IN&gl=IN&ceid=IN:en`).
"""

from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import requests

from ema_channel.config import IST_TZ
from ema_channel.upstox_client import UpstoxAuthError, UpstoxClient, UpstoxError

logger = logging.getLogger(__name__)

GNEWS_RSS_URL = "https://news.google.com/rss/search"
DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
_IST_ZONE = ZoneInfo(IST_TZ)
_UPSTOX_NEWS_BATCH_SIZE = 30


@dataclass(frozen=True)
class NewsHeadline:
    """Single recent news article for a stock."""

    title: str
    source: str
    published: str
    url: str
    provider: str  # "upstox-news", "duckduckgo", or "google-news-rss"
    summary: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _format_unix_ms_ist(ts_ms: object) -> str:
    """Convert Unix millisecond timestamp to ISO-8601 string in Asia/Kolkata IST."""
    try:
        ms = float(ts_ms)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    if ms <= 0:
        return ""
    dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).astimezone(_IST_ZONE)
    return dt.isoformat(timespec="minutes")


def fetch_upstox_news_for_candidates(
    candidates: list[tuple[str, str]],
    client: UpstoxClient,
    max_items: int = 4,
    page_size: int = 100,
) -> dict[str, list[dict]]:
    """Fetch past-7-day news via Upstox News API (batched <= 30 instrument keys per call).

    Args:
        candidates: List of (symbol, upstox_instrument_key) tuples.
        client: Authenticated UpstoxClient instance.
        max_items: Maximum articles retained per symbol (most recent first).
        page_size: Upstox API page size (1..100).
    """
    valid_pairs = [(sym, key.strip()) for sym, key in candidates if key and key.strip()]
    out: dict[str, list[dict]] = {sym: [] for sym, _ in candidates}
    if not valid_pairs:
        return out

    key_to_syms: dict[str, list[str]] = {}
    for sym, key in valid_pairs:
        key_to_syms.setdefault(key, []).append(sym)
    unique_keys = list(key_to_syms.keys())

    for i in range(0, len(unique_keys), _UPSTOX_NEWS_BATCH_SIZE):
        batch = unique_keys[i : i + _UPSTOX_NEWS_BATCH_SIZE]
        try:
            raw_map = client.get_news(
                category="instrument_keys",
                instrument_keys=batch,
                page_number=1,
                page_size=page_size,
            )
        except UpstoxAuthError as exc:
            logger.warning("Upstox News API authentication failed: %s", exc)
            return out
        except UpstoxError as exc:
            logger.warning("Upstox News API request failed for batch of %d keys: %s", len(batch), exc)
            continue

        for key, articles in raw_map.items():
            if not isinstance(articles, list):
                continue
            parsed: list[NewsHeadline] = []
            for item in articles:
                if not isinstance(item, dict):
                    continue
                heading = str(item.get("heading", "")).strip()
                if not heading:
                    continue
                summary = str(item.get("summary", "")).strip()
                link = str(item.get("article_link", "")).strip()
                pub = _format_unix_ms_ist(item.get("published_time"))
                parsed.append(
                    NewsHeadline(
                        title=heading,
                        summary=summary,
                        source="Upstox News",
                        published=pub,
                        url=link,
                        provider="upstox-news",
                    )
                )
            # Sort newest first if timestamps are present
            parsed.sort(key=lambda h: h.published, reverse=True)
            serialized = [h.to_dict() for h in parsed[:max_items]]
            for sym in key_to_syms.get(key, []):
                out[sym] = serialized

    return out


def _fetch_duckduckgo(query: str, max_items: int) -> list[NewsHeadline]:
    """Try fetching news via `ddgs` or `duckduckgo_search` if installed."""
    ddgs_cls = None
    try:
        from ddgs import DDGS  # type: ignore[import-not-found]

        ddgs_cls = DDGS
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # type: ignore[import-not-found]

            ddgs_cls = DDGS
        except ImportError:
            return []

    try:
        with ddgs_cls() as ddgs:
            raw = list(ddgs.news(query, region="in-en", max_results=max_items))
    except Exception as exc:
        logger.debug("DuckDuckGo news fetch failed for %r: %s", query, exc)
        return []

    headlines: list[NewsHeadline] = []
    for item in raw[:max_items]:
        title = str(item.get("title", "")).strip()
        if not title:
            continue
        headlines.append(
            NewsHeadline(
                title=title,
                source=str(item.get("source", "")).strip(),
                published=str(item.get("date", "")).strip(),
                url=str(item.get("url", "")).strip(),
                provider="duckduckgo",
            )
        )
    return headlines


def parse_google_news_rss(xml_text: str, max_items: int = 5) -> list[NewsHeadline]:
    """Parse Google News RSS XML into NewsHeadline records."""
    if not xml_text or not xml_text.strip():
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.debug("Google News RSS XML parse failed: %s", exc)
        return []

    headlines: list[NewsHeadline] = []
    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None else ""
        published = (item.findtext("pubDate") or "").strip()
        url = (item.findtext("link") or "").strip()
        headlines.append(
            NewsHeadline(
                title=title,
                source=source,
                published=published,
                url=url,
                provider="google-news-rss",
            )
        )
        if len(headlines) >= max_items:
            break
    return headlines


def _fetch_google_news_rss(
    query: str,
    max_items: int = 5,
    timeout_s: float = 10.0,
    session: requests.Session | None = None,
) -> list[NewsHeadline]:
    """Fetch recent India stock news via Google News RSS (no API key required)."""
    url = f"{GNEWS_RSS_URL}?q={quote_plus(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    http = session or requests.Session()
    try:
        resp = http.get(url, headers={"User-Agent": DEFAULT_UA}, timeout=timeout_s)
        if resp.status_code != 200:
            logger.debug("Google News RSS HTTP %d for %r", resp.status_code, query)
            return []
        return parse_google_news_rss(resp.text, max_items=max_items)
    except requests.RequestException as exc:
        logger.debug("Google News RSS request failed for %r: %s", query, exc)
        return []


def fetch_stock_news(
    symbol: str,
    company_name: str = "",
    max_items: int = 5,
    prefer_ddg: bool = True,
    timeout_s: float = 10.0,
    session: requests.Session | None = None,
) -> list[NewsHeadline]:
    """Fetch recent headlines for an NSE stock using DuckDuckGo with Google News RSS fallback."""
    sym = symbol.strip().upper().removesuffix(".NS")
    query = (
        f"{sym} {company_name} NSE stock news".strip()
        if company_name and company_name.upper() != sym
        else f"{sym} NSE stock news"
    )

    if prefer_ddg:
        ddg_hits = _fetch_duckduckgo(query, max_items=max_items)
        if ddg_hits:
            return ddg_hits

    return _fetch_google_news_rss(query, max_items=max_items, timeout_s=timeout_s, session=session)


def fetch_news_for_candidates(
    candidates: list[tuple[str, str]],
    max_items: int = 4,
    max_workers: int = 4,
    prefer_ddg: bool = True,
    news_source: str = "upstox",
    symbol_to_key: dict[str, str] | None = None,
    upstox_client: UpstoxClient | None = None,
    upstox_access_token: str | None = None,
) -> dict[str, list[dict]]:
    """Fetch news for candidates using Upstox News API (default), RSS/DDG, or auto fallback."""
    if not candidates:
        return {}

    out: dict[str, list[dict]] = {sym: [] for sym, _ in candidates}
    if news_source in {"upstox", "auto"}:
        client = upstox_client
        if client is None:
            try:
                client = UpstoxClient(access_token=upstox_access_token)
            except UpstoxAuthError as exc:
                logger.warning("Upstox News unavailable (%s).", exc)
                if news_source == "upstox":
                    return out

        if client is not None and symbol_to_key:
            pairs = [(sym, symbol_to_key.get(sym, "")) for sym, _ in candidates]
            out = fetch_upstox_news_for_candidates(pairs, client=client, max_items=max_items)
            if news_source == "upstox":
                return out

    # Fill missing entries for "auto" or fetch all for "rss"
    missing = (
        [(sym, cname) for sym, cname in candidates if not out.get(sym)]
        if news_source == "auto"
        else candidates
    )
    if not missing:
        return out

    def _one(pair: tuple[str, str]) -> tuple[str, list[dict]]:
        sym, cname = pair
        hits = fetch_stock_news(sym, company_name=cname, max_items=max_items, prefer_ddg=prefer_ddg)
        return sym, [h.to_dict() for h in hits]

    with ThreadPoolExecutor(max_workers=max(1, min(max_workers, len(missing)))) as pool:
        for sym, items in pool.map(_one, missing):
            out[sym] = items
    return out
