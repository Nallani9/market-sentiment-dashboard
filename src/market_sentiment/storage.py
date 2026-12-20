"""Validate symbols before using them in queries or paths. Replace files atomically."""

import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile


def symbol(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9]{1,12}(?:[.-][A-Za-z0-9]{1,6})?", value):
        raise ValueError("Use a ticker such as AAPL, BRK.B or BTC-USD.")
    if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9]", value.upper().split(".")[0]):
        raise ValueError("This symbol is reserved as a Windows device name.")
    return value.upper()


def parse_tickers(csv: str) -> list[str]:
    tickers = list(dict.fromkeys(symbol(t) for t in csv.split(",") if t.strip()))
    if not tickers:
        raise ValueError("Enter at least one ticker.")
    return tickers


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            json.dump(data, temp, ensure_ascii=False, indent=2, allow_nan=False)
            temp.write("\n")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
