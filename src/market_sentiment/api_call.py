"""Isolate provider errors from reports and keep last good source caches."""

import json
import time
from collections.abc import Callable
from pathlib import Path

from . import config
from .news_scraper import fetch_news_from_api
from .reddit_scraper import fetch_reddit_posts
from .storage import symbol, write_json
from .twitter_scraper import fetch_tweets_with_retry

FETCHERS: dict[str, Callable[[str], list[str]]] = {
    "news": fetch_news_from_api,
    "reddit": fetch_reddit_posts,
    "tweets": fetch_tweets_with_retry,
}
CACHE_SECONDS = 12 * 60 * 60


def _texts(value: object) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("Expected a list of text items.")
    return [item.strip() for item in value if item.strip()]


def _cached(path: Path) -> list[str] | None:
    """A valid empty response supersedes earlier items. Only None means a cache miss."""
    try:
        if 0 <= time.time() - path.stat().st_mtime < CACHE_SECONDS:
            return _texts(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return None


def collect(
    source: str, ticker: str, *, configured: bool, refresh: bool, warnings: list[str]
) -> tuple[list[str], str]:
    if not configured:
        return [], "Not configured"
    fetch = FETCHERS[source]
    folder = "tweets" if source == "tweets" else "news"
    path = config.OUTPUT_DIR / folder / f"{source}_{symbol(ticker)}.json"
    cached = _cached(path)
    if cached is not None and not refresh:
        return cached, "Cached"
    try:
        texts = _texts(fetch(ticker))
    except Exception:  # noqa: BLE001 - isolate failures across unrelated provider SDKs
        # SDK exceptions can contain request URLs, tokens, headers or remote error bodies.
        if cached is not None:
            warnings.append(f"Could not refresh {source}. Using the cached response.")
            return cached, "Cached"
        warnings.append(f"Could not load {source}.")
        return [], "Unavailable"
    try:
        write_json(path, texts)
    except OSError:
        warnings.append(f"Could not cache {source} locally.")
    return texts, "Live" if texts else "Empty"
