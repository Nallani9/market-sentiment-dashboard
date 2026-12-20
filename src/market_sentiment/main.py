"""Shared orchestration for Streamlit and the command line."""

import argparse
import json

from .api_call import FETCHERS, collect
from .config import available_providers
from .demo import sample_items
from .filters import save_filtered_data, stock_filters
from .gemini_summarizer import summarize_with_gemini
from .gpt_summarizer import summarize_with_gpt
from .sentiment import evaluate
from .storage import parse_tickers, symbol

SUMMARIZERS = {"openai": summarize_with_gpt, "gemini": summarize_with_gemini}


def analyze_ticker(
    ticker: str,
    *,
    demo: bool = False,
    model: str = "local",
    force_refresh: bool = False,
    fundamentals: bool = False,
) -> dict:
    ticker = symbol(ticker)
    if model != "local" and model not in SUMMARIZERS:
        raise ValueError("Choose local, openai or gemini.")

    warnings: list[str] = []
    if demo:
        items = sample_items(ticker)
        sources = dict.fromkeys(items, "Demo")
        model = "local"
    else:
        enabled = {"news": True, **available_providers()}
        items, sources = {}, {}
        for source in FETCHERS:
            items[source], sources[source] = collect(
                source, ticker, configured=enabled[source], refresh=force_refresh, warnings=warnings
            )

    score, label, summary = evaluate([text for texts in items.values() for text in texts])
    used = "local"
    if score is not None and model != "local":
        if not enabled[model]:
            warnings.append(f"{model} is not configured. Using the local summary.")
        else:
            try:
                summary = SUMMARIZERS[model](ticker, **items)
                used = model
            except Exception:  # noqa: BLE001 - never expose provider exceptions in reports
                warnings.append(f"{model} was unavailable. Using the local summary.")

    filters = {}
    if fundamentals and not demo:
        try:
            filters = stock_filters(ticker)
        except Exception:  # noqa: BLE001 - keep sentiment available if yfinance fails
            warnings.append("Fundamentals could not be loaded.")

    result = {
        "ticker": ticker,
        "demo": demo,
        **items,
        "sources": sources,
        "score": score,
        "sentiment": label,
        "summary": summary,
        "model": used,
        "value_filters": filters,
        "warnings": warnings,
    }
    if not demo:
        try:
            save_filtered_data(ticker, result)
        except (OSError, TypeError, ValueError):
            warnings.append("Could not save this report locally.")
    return result


def cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score headlines and social posts using VADER.")
    parser.add_argument("tickers", nargs="*", help="Space- or comma-separated symbols")
    parser.add_argument("--demo", action="store_true", help="Use synthetic data offline")
    parser.add_argument("--refresh", action="store_true", help="Refresh cached sources")
    parser.add_argument("--fundamentals", action="store_true", help="Fetch company fundamentals")
    parser.add_argument(
        "--model",
        choices=["local", *SUMMARIZERS],
        default="local",
        help="Optional external summary provider for live runs",
    )
    parser.add_argument("--json", action="store_true", help="Print a JSON array")
    args = parser.parse_args(argv)
    raw = ",".join(args.tickers) if args.tickers else input("Enter tickers (e.g. AAPL,AMD): ")
    try:
        tickers = parse_tickers(raw)
    except ValueError as exc:
        parser.error(str(exc))

    reports = [
        analyze_ticker(
            ticker,
            demo=args.demo,
            model=args.model,
            force_refresh=args.refresh,
            fundamentals=args.fundamentals,
        )
        for ticker in tickers
    ]
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        if args.demo:
            print("DEMO | Synthetic examples only")
        for report in reports:
            score = report["score"]
            value = "n/a" if score is None else f"{score:+.4f}"
            print(f"{report['ticker']} | {report['sentiment']} ({value})")
            print(report["summary"])
            print(" | ".join(f"{key}: {val}" for key, val in report["sources"].items()))
            for key, val in report["value_filters"].items():
                print(f"{key}: {val}")
            for message in report["warnings"]:
                print(f"Warning: {message}")
    return 0 if all(report["score"] is not None for report in reports) else 1


if __name__ == "__main__":
    raise SystemExit(cli())
