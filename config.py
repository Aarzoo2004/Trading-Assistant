"""
Local configuration — loads optional secrets (like a Finnhub API key) from a
.env file next to this one, if present. No third-party dependency needed;
this is a tiny, dependency-free .env parser.

.env is never required. Without it, the app runs exactly as before, using
only free Yahoo Finance data. If you add FINNHUB_API_KEY, the app uses it
as an optional second price source to cross-check Yahoo's numbers on the
signal detail page — see data_fetcher.fetch_finnhub_quote().
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
_ENV_FILE = BASE_DIR / ".env"


def _load_dotenv():
    if not _ENV_FILE.exists():
        return
    for line in _ENV_FILE.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


_load_dotenv()

FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "").strip()
