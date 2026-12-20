"""Run from a checkout with python src/main.py AAPL --demo."""

from market_sentiment.main import analyze_ticker, cli

__all__ = ["analyze_ticker", "cli"]


if __name__ == "__main__":
    raise SystemExit(cli())
