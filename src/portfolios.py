"""Local Streamlit portfolio storage, compatible with saved_portfolios.json."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

Portfolios = dict[str, list[str]]
_lock = Lock()


def load_portfolios(path: Path) -> Portfolios:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict) or not all(
        name.strip() and isinstance(items, list) and all(isinstance(item, str) for item in items)
        for name, items in data.items()
    ):
        raise ValueError("Invalid portfolio data")
    return data


def save_portfolios(path: Path, previous: Portfolios, updated: Portfolios) -> None:
    """Reject stale session writes and avoid truncating data on interruption."""
    with _lock:
        if load_portfolios(path) != previous:
            raise ValueError("Saved portfolios changed")
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False
            ) as stream:
                temporary = Path(stream.name)
                json.dump(updated, stream, ensure_ascii=False, indent=2)
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
