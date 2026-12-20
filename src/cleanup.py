"""Preview expired, generated files. Never touch saved portfolios or user settings."""

import argparse
import time

from market_sentiment import config

PATTERNS = (
    "news/news_*.json",
    "news/reddit_*.json",
    "tweets/tweets_*.json",
    "results/*_filters.json",
    "prompts/gpt-prompts/*_prompt.txt",
    "prompts/google-prompts/*_prompt.txt",
)


def cleanup_all(*, apply: bool = False) -> int:
    cutoff = time.time() - 24 * 60 * 60
    root = config.OUTPUT_DIR.resolve()
    failed = False
    for pattern in PATTERNS:
        for path in root.glob(pattern):
            try:
                if path.is_symlink() or not path.resolve().is_relative_to(root):
                    continue
                if path.is_file() and path.stat().st_mtime < cutoff:
                    if apply:
                        path.unlink()
                    print("Removed" if apply else "Would remove", path.relative_to(root))
            except OSError:
                failed = True
                print("Could not process", path.relative_to(root))
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", action="store_true", help="Delete files older than 24 hours")
    raise SystemExit(cleanup_all(apply=parser.parse_args().apply))
