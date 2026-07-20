"""
Market Scanner + Sector Strength
===================================
Scans the configured universe (see universe.py) and surfaces top gainers,
top losers, unusual volume, and bullish breakouts — the market-wide
discovery feature, as opposed to just scoring a fixed watchlist.

Also computes a real, data-driven sector strength ranking by running the
same scoring engine over sector ETFs (XLK, XLF, etc.) rather than guessing.
"""

import concurrent.futures as cf

from signal_engine import analyze
from data_fetcher import fetch_universe_batch, fetch_ticker_data
from universe import STOCK_UNIVERSE, CRYPTO_UNIVERSE, SECTOR_ETFS, ALL_UNIVERSE, lookup


def scan_universe(period="4mo", include_crypto=True, max_workers=1):
    """Fetch + score the whole universe. Returns (results, failures).
    Uses a single batched download (fast) rather than one request per
    ticker."""
    items = STOCK_UNIVERSE + (CRYPTO_UNIVERSE if include_crypto else [])
    tickers = [i["ticker"] for i in items]

    data, fetch_failures = fetch_universe_batch(tickers, period=period)

    results = []
    score_failures = dict(fetch_failures)
    for item in items:
        ticker = item["ticker"]
        if ticker not in data:
            continue
        try:
            asset_class = "crypto" if item in CRYPTO_UNIVERSE else "stock"
            r = analyze(ticker, item["name"], asset_class, data[ticker], sector=item.get("sector"))
            results.append(r)
        except Exception as e:  # noqa: BLE001
            score_failures[ticker] = str(e)

    return results, score_failures


def top_gainers(results, n=10):
    return sorted(results, key=lambda r: -r["day_change_pct"])[:n]


def top_losers(results, n=10):
    return sorted(results, key=lambda r: r["day_change_pct"])[:n]


def unusual_volume(results, n=10, min_ratio=1.5):
    candidates = [r for r in results if r["vol_ratio"] >= min_ratio]
    return sorted(candidates, key=lambda r: -r["vol_ratio"])[:n]


def breakouts(results, n=10):
    """Bullish breakout: price pushing through the upper Bollinger Band
    with above-average volume and a bullish composite score."""
    candidates = []
    for r in results:
        bb = r.get("bollinger")
        if not bb:
            continue
        near_upper = r["price"] >= bb["upper"] * 0.995
        if near_upper and r["vol_ratio"] > 1.1 and r["composite_score"] >= 55:
            candidates.append(r)
    return sorted(candidates, key=lambda r: -r["composite_score"])[:n]


def breakdowns(results, n=10):
    """Bearish breakdown: price pushing through the lower Bollinger Band
    with above-average volume."""
    candidates = []
    for r in results:
        bb = r.get("bollinger")
        if not bb:
            continue
        near_lower = r["price"] <= bb["lower"] * 1.005
        if near_lower and r["vol_ratio"] > 1.1 and r["composite_score"] <= 45:
            candidates.append(r)
    return sorted(candidates, key=lambda r: r["composite_score"])[:n]


def sector_strength(period="4mo"):
    """Score every sector ETF the same way as any stock — real data,
    real indicators, ranked. This is the "sector strength" signal."""
    tickers = [e["ticker"] for e in SECTOR_ETFS]
    data, failures = fetch_universe_batch(tickers, period=period)
    results = []
    for etf in SECTOR_ETFS:
        ticker = etf["ticker"]
        if ticker not in data:
            continue
        try:
            r = analyze(ticker, etf["name"], "stock", data[ticker], sector=etf["sector"])
            results.append({
                "sector": etf["sector"],
                "etf": ticker,
                "score": r["composite_score"],
                "direction": r["direction"],
                "day_change_pct": r["day_change_pct"],
                "mom20": r["mom20"],
            })
        except Exception:  # noqa: BLE001
            continue
    return sorted(results, key=lambda r: -r["score"])
