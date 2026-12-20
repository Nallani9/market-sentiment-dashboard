"""Fetch Google News RSS headlines without an API key."""

import feedparser
import requests

from .storage import symbol


def fetch_news_from_api(ticker: str) -> list[str]:
    response = requests.get(
        "https://news.google.com/rss/search",
        params={"q": f"{symbol(ticker)} stock"},
        timeout=(5, 15),
    )
    response.raise_for_status()
    feed = feedparser.parse(response.content)
    if not feed.entries and (feed.bozo or not feed.version):
        raise ValueError("News returned an invalid RSS feed.")
    return [entry.title for entry in feed.entries[:10] if entry.get("title")]
