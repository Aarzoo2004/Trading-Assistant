"""
AI Trading Assistant — Live Data Fetcher
==========================================
Everything that talks to the outside world lives here. Uses yfinance
(free, no API key) for price history and real news headlines. Nothing in
this file fabricates data — if a fetch fails, it's reported as a failure,
never silently replaced with placeholder numbers.
"""

import time
import logging
import yfinance as yf
import requests

from config import FINNHUB_API_KEY

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"


def _rows_from_history(hist):
    rows = []
    for date, row in hist.iterrows():
        rows.append({
            "date": date.to_pydatetime(),
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "adj_close": float(row["Close"]),
            "volume": float(row["Volume"]),
        })
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_ticker_data(ticker, period="4mo", retries=2, retry_delay=2):
    """Fetch daily OHLCV history for one ticker. Returns a list of dicts
    sorted oldest-first. Raises RuntimeError if it can't be fetched."""
    last_error = None
    for attempt in range(retries + 1):
        try:
            hist = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=True)
            if hist is None or hist.empty:
                raise ValueError("empty response")
            return _rows_from_history(hist)
        except Exception as e:  # noqa: BLE001 - retry on any transient error
            last_error = e
            if attempt < retries:
                time.sleep(retry_delay)
    raise RuntimeError(f"Could not fetch data for {ticker}: {last_error}")


def fetch_universe_batch(tickers, period="4mo", retries=1, retry_delay=2):
    """Fetch daily OHLCV for many tickers in as few requests as possible.
    Returns (data, failures) where data is {ticker: rows} for everything
    that succeeded, and failures is {ticker: error message} for what didn't.
    Falls back to per-ticker fetching for anything missing from the batch
    response (yfinance sometimes drops a symbol from a batch silently)."""
    data = {}
    failures = {}

    for attempt in range(retries + 1):
        try:
            raw = yf.download(
                tickers, period=period, interval="1d",
                group_by="ticker", auto_adjust=True,
                threads=True, progress=False,
            )
            break
        except Exception as e:  # noqa: BLE001
            if attempt < retries:
                time.sleep(retry_delay)
                continue
            raw = None

    if raw is not None and not raw.empty:
        for ticker in tickers:
            try:
                if len(tickers) == 1:
                    sub = raw
                else:
                    sub = raw[ticker]
                sub = sub.dropna(how="all")
                if sub.empty:
                    raise ValueError("no rows for this ticker in batch response")
                data[ticker] = _rows_from_history(sub)
            except Exception as e:  # noqa: BLE001
                failures[ticker] = str(e)
    else:
        for t in tickers:
            failures[t] = "batch download failed"

    # retry anything missing individually — batch downloads occasionally
    # drop a symbol even when most of the request succeeds
    for ticker in list(failures.keys()):
        try:
            data[ticker] = fetch_ticker_data(ticker, period=period, retries=1, retry_delay=1)
            del failures[ticker]
        except Exception as e:  # noqa: BLE001
            failures[ticker] = str(e)

    return data, failures


def fetch_company_name(ticker):
    """Real company/asset name via Yahoo Finance, for tickers the user adds
    that aren't in universe.py's curated list. Falls back to the ticker
    symbol itself (never a fabricated name) if the lookup fails."""
    try:
        info = yf.Ticker(ticker).get_info()
        return info.get("shortName") or info.get("longName") or ticker
    except Exception:  # noqa: BLE001
        return ticker


def fetch_quote(ticker):
    """A fast, lightweight current-price check (small history window) —
    used when closing a paper trade so 'close at current price' is real,
    not a guess. Raises RuntimeError if unavailable."""
    rows = fetch_ticker_data(ticker, period="5d", retries=1, retry_delay=1)
    if not rows:
        raise RuntimeError(f"no recent price for {ticker}")
    return rows[-1]["close"]


def finnhub_connected():
    """True if a Finnhub API key is configured (via .env). Used by Settings
    to honestly report connection status."""
    return bool(FINNHUB_API_KEY)


def fetch_finnhub_quote(ticker):
    """Optional second price source (Finnhub free tier) used to cross-check
    Yahoo Finance's number on the signal detail page. Returns None — never
    raises — if no key is configured, the symbol isn't supported (e.g. most
    crypto pairs use a different Finnhub symbol format), or the request
    fails for any reason. The token is sent as a header, not a URL query
    parameter, so it never ends up in logs or browser history."""
    if not FINNHUB_API_KEY or ticker.endswith("-USD"):
        return None
    try:
        resp = requests.get(
            f"{FINNHUB_BASE_URL}/quote",
            params={"symbol": ticker},
            headers={"X-Finnhub-Token": FINNHUB_API_KEY},
            timeout=4,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        price = data.get("c")  # "current price"
        if not price:
            return None
        return float(price)
    except Exception:  # noqa: BLE001 - cross-check is best-effort only
        return None


def fetch_news(ticker, limit=6):
    """Real recent headlines for a ticker via Yahoo Finance (no API key).
    Returns a list of {title, publisher, link, published}. Returns an empty
    list (not fabricated data) if none are available."""
    try:
        items = yf.Ticker(ticker).news or []
    except Exception:  # noqa: BLE001
        return []

    out = []
    for item in items[:limit]:
        content = item.get("content", item)  # yfinance has changed this shape across versions
        title = content.get("title") or item.get("title")
        publisher = (content.get("provider") or {}).get("displayName") if isinstance(content.get("provider"), dict) else item.get("publisher")
        link = (content.get("canonicalUrl") or {}).get("url") if isinstance(content.get("canonicalUrl"), dict) else item.get("link")
        published = content.get("pubDate") or item.get("providerPublishTime")
        if title:
            out.append({
                "title": title,
                "publisher": publisher or "Unknown",
                "link": link or "",
                "published": published,
            })
    return out
