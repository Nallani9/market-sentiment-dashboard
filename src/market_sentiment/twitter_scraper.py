"""Search recent posts on X without waiting for a rate-limit window."""

import time

import requests

from .config import settings
from .storage import symbol


def fetch_tweets_with_retry(ticker: str, retries: int = 3) -> list[str]:
    ticker = symbol(ticker)
    bearer = settings()["TWITTER_BEARER_TOKEN"]
    for attempt in range(max(1, retries)):
        response = requests.get(
            "https://api.x.com/2/tweets/search/recent",
            params={"query": f"{ticker} stock -is:retweet lang:en", "max_results": 10},
            headers={"Authorization": f"Bearer {bearer}"},
            timeout=(5, 15),
        )
        if response.status_code in {500, 502, 503, 504} and attempt + 1 < retries:
            time.sleep(2**attempt)
            continue
        response.raise_for_status()
        payload = response.json()
        if payload.get("errors") and not payload.get("data"):
            raise ValueError("X did not return results.")
        return [tweet["text"] for tweet in payload.get("data", [])]
    raise RuntimeError("X is unavailable.")
