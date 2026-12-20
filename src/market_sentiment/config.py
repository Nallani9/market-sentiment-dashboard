"""Read only explicitly supported settings, without changing the process environment."""

import os
from pathlib import Path

from dotenv import dotenv_values

_CHECKOUT = Path(__file__).resolve().parents[2]
_DEFAULT = _CHECKOUT if (_CHECKOUT / "src/app.py").is_file() else Path.home() / ".market-sentiment"
PROJECT_ROOT = Path(os.environ.get("MARKET_SENTIMENT_HOME") or _DEFAULT).expanduser().resolve()
OUTPUT_DIR = PROJECT_ROOT / "output"

_REQUIRED = {
    "reddit": ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT"),
    "tweets": ("TWITTER_BEARER_TOKEN",),
    "openai": ("OPENAI_API_KEY",),
    "gemini": ("GEMINI_API_KEY",),
}


def settings() -> dict[str, str]:
    # No automatic parent-directory discovery or interpolation of unrelated secrets.
    local = dotenv_values(PROJECT_ROOT / ".env", interpolate=False, encoding="utf-8-sig")
    names = {name for keys in _REQUIRED.values() for name in keys}
    names.update(("OPENAI_MODEL", "GEMINI_MODEL"))
    return {name: (os.getenv(name, local.get(name)) or "").strip() for name in names}


def available_providers() -> dict[str, bool]:
    values = settings()
    return {provider: all(values[key] for key in keys) for provider, keys in _REQUIRED.items()}
