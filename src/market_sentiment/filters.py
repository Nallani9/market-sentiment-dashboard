"""Optional company fundamentals, stored separately from sentiment until export."""

from . import config
from .storage import symbol, write_json


def save_filtered_data(ticker: str, data: dict) -> None:
    write_json(config.OUTPUT_DIR / "results" / f"{symbol(ticker)}_filters.json", data)


def stock_filters(ticker: str) -> dict:
    import yfinance as yf

    info = yf.Ticker(symbol(ticker)).info
    return {
        "Industry": info.get("industry"),
        "Sector": info.get("sector"),
        "P/E Ratio": info.get("trailingPE"),
        "EPS": info.get("trailingEps"),
        "Forward PE": info.get("forwardPE"),
        "Market Cap": info.get("marketCap"),
    }
