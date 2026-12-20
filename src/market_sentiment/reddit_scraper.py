"""Read-only search of public Reddit posts, with an explicit client configuration."""

from .config import settings
from .storage import symbol


def fetch_reddit_posts(ticker: str) -> list[str]:
    import praw

    ticker = symbol(ticker)
    values = settings()
    with praw.Reddit(
        client_id=values["REDDIT_CLIENT_ID"],
        client_secret=values["REDDIT_CLIENT_SECRET"],
        user_agent=values["REDDIT_USER_AGENT"],
        check_for_updates=False,
        timeout=15,
    ) as reddit:
        reddit.read_only = True
        posts = reddit.subreddit("wallstreetbets").search(ticker, limit=5)
        return [f"{post.title} {post.selftext}".strip() for post in posts]
