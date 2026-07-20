"""
AI Trading Assistant — backend API + app server
===================================================
Run with:  python app.py
Then open: http://127.0.0.1:8000

A FastAPI backend (matching the tech stack in the original project plan)
serving both the JSON API and the frontend. Everything here reads real data
via data_fetcher.py — nothing in this file fabricates a price, indicator,
or headline.
"""

import time
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from signal_engine import analyze
from data_fetcher import (
    fetch_ticker_data, fetch_news, fetch_company_name, fetch_quote,
    fetch_finnhub_quote, finnhub_connected,
)
from universe import lookup
import scanner
import reports
import storage

app = FastAPI(title="AI Trading Assistant")

BASE_DIR = Path(__file__).parent
FRONTEND_DIR = BASE_DIR / "frontend"

# ---------------------------------------------------------------------------
# Tiny in-process cache so switching tabs doesn't re-fetch everything.
# ---------------------------------------------------------------------------
_cache = {}
_cache_lock = threading.Lock()
CACHE_TTL = {"scanner": 300, "sector": 300, "watchlist": 120}


def _cached(key, ttl, builder):
    with _cache_lock:
        entry = _cache.get(key)
        if entry and time.time() - entry["t"] < ttl:
            return entry["v"]
    value = builder()
    with _cache_lock:
        _cache[key] = {"t": time.time(), "v": value}
    return value


def _invalidate(prefix):
    with _cache_lock:
        for k in list(_cache.keys()):
            if k.startswith(prefix):
                del _cache[k]


# ---------------------------------------------------------------------------
# Core scoring helpers
# ---------------------------------------------------------------------------

def _score_one(item, with_news):
    rows = fetch_ticker_data(item["ticker"])
    headlines = None
    if with_news:
        news = fetch_news(item["ticker"], limit=6)
        headlines = [n["title"] for n in news] if news else None
    return analyze(item["ticker"], item["name"], item["asset_class"], rows,
                    headlines=headlines, sector=item.get("sector"))


def score_watchlist(with_news=True):
    """Scores every watchlist ticker concurrently — each ticker needs a
    price fetch + a news fetch, both blocking I/O, so threading this cuts
    wall-clock time roughly by the watchlist size instead of adding up."""
    wl = storage.get_watchlist()
    results, failures = [], {}
    with ThreadPoolExecutor(max_workers=min(12, max(1, len(wl)))) as pool:
        future_to_item = {pool.submit(_score_one, item, with_news): item for item in wl}
        for future in as_completed(future_to_item):
            item = future_to_item[future]
            try:
                results.append(future.result())
            except Exception as e:  # noqa: BLE001
                failures[item["ticker"]] = str(e)
    _check_alerts(results)
    return results, failures


_last_seen_direction = {}


def _check_alerts(results):
    """Log an in-app alert whenever a watchlist ticker's direction changes
    (e.g. Neutral -> Bullish) — this is the real, working half of the
    'alerts when conditions change' feature. Email/WhatsApp delivery needs
    your own provider credentials; see README for the hook point."""
    for r in results:
        prev = _last_seen_direction.get(r["ticker"])
        if prev is not None and prev != r["direction"]:
            storage.log_alert(
                r["ticker"], r["name"],
                f"{r['ticker']} flipped from {prev} to {r['direction']} ({r['composite_score']}/100)",
                level="alert",
            )
        _last_seen_direction[r["ticker"]] = r["direction"]


# ---------------------------------------------------------------------------
# API — Watchlist
# ---------------------------------------------------------------------------

@app.get("/api/watchlist")
def api_get_watchlist():
    results, failures = _cached("watchlist", CACHE_TTL["watchlist"], score_watchlist)
    return {"results": results, "failures": failures}


@app.post("/api/watchlist/add")
def api_add_watchlist(payload: dict = Body(...)):
    ticker = payload.get("ticker", "").upper().strip()
    if not ticker:
        raise HTTPException(400, "ticker is required")
    info = lookup(ticker)
    name = payload.get("name") or info["name"]
    if name == ticker:
        # Not in our curated universe (lookup() fell back to the raw symbol)
        # — get the real company/asset name instead of showing "AAPL: AAPL".
        name = fetch_company_name(ticker)
    asset_class = payload.get("asset_class") or ("crypto" if ticker.endswith("-USD") else "stock")
    wl = storage.add_to_watchlist(ticker, name, asset_class, payload.get("sector") or info.get("sector"))
    _invalidate("watchlist")
    return {"watchlist": wl}


@app.post("/api/watchlist/remove")
def api_remove_watchlist(payload: dict = Body(...)):
    ticker = payload.get("ticker", "").upper().strip()
    wl = storage.remove_from_watchlist(ticker)
    _invalidate("watchlist")
    return {"watchlist": wl}


# ---------------------------------------------------------------------------
# API — Signal detail
# ---------------------------------------------------------------------------

@app.get("/api/signal/{ticker}")
def api_signal_detail(ticker: str):
    ticker = ticker.upper()
    try:
        rows = fetch_ticker_data(ticker)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"Could not fetch data for {ticker}: {e}")
    news = fetch_news(ticker, limit=8)
    headlines = [n["title"] for n in news] if news else None
    info = lookup(ticker)
    asset_class = "crypto" if ticker.endswith("-USD") else "stock"
    result = analyze(ticker, info["name"], asset_class, rows, headlines=headlines, sector=info.get("sector"))
    result["news"] = news
    result["cross_check"] = _finnhub_cross_check(ticker, result["price"])
    return result


def _finnhub_cross_check(ticker, yahoo_price):
    """Compares Yahoo's price against Finnhub's, when a Finnhub key is
    configured. Returns None (not an error) if Finnhub isn't set up, the
    symbol isn't supported there, or the request fails — the app never
    blocks on this, it's purely an optional second opinion."""
    finnhub_price = fetch_finnhub_quote(ticker)
    if finnhub_price is None or not yahoo_price:
        return None
    diff_pct = round(((finnhub_price - yahoo_price) / yahoo_price) * 100, 2)
    return {
        "source": "Finnhub",
        "price": finnhub_price,
        "diff_pct": diff_pct,
        "agrees": abs(diff_pct) < 1.5,
    }


# ---------------------------------------------------------------------------
# API — Scanner + sector strength
# ---------------------------------------------------------------------------

@app.get("/api/scanner")
def api_scanner(filter: str = "gainers", include_crypto: bool = True):
    results, failures = _cached(f"scanner:{include_crypto}", CACHE_TTL["scanner"],
                                 lambda: scanner.scan_universe(include_crypto=include_crypto))
    filter_fns = {
        "gainers": scanner.top_gainers,
        "losers": scanner.top_losers,
        "volume": scanner.unusual_volume,
        "breakouts": scanner.breakouts,
        "breakdowns": scanner.breakdowns,
    }
    fn = filter_fns.get(filter)
    if not fn:
        raise HTTPException(400, f"unknown filter '{filter}'")
    return {"results": fn(results, n=15), "universe_size": len(results), "failures": failures}


@app.get("/api/sector-strength")
def api_sector_strength():
    return {"sectors": _cached("sector", CACHE_TTL["sector"], scanner.sector_strength)}


# ---------------------------------------------------------------------------
# API — Reports
# ---------------------------------------------------------------------------

@app.get("/api/report/{report_type}")
def api_report(report_type: str):
    if report_type not in reports.REPORT_BUILDERS:
        raise HTTPException(400, f"unknown report type '{report_type}'")
    watchlist_results, _ = _cached("watchlist", CACHE_TTL["watchlist"], score_watchlist)
    scanner_results, _ = _cached("scanner:True", CACHE_TTL["scanner"],
                                  lambda: scanner.scan_universe(include_crypto=True))
    return reports.REPORT_BUILDERS[report_type](watchlist_results, scanner_results)


# ---------------------------------------------------------------------------
# API — Paper trading
# ---------------------------------------------------------------------------

@app.get("/api/paper-trades")
def api_get_paper_trades():
    return {"trades": storage.get_paper_trades(), "analytics": storage.paper_trading_analytics()}


@app.post("/api/paper-trades/open")
def api_open_paper_trade(payload: dict = Body(...)):
    required = ["ticker", "name", "direction", "entry_price", "stop_loss", "target1", "target2"]
    missing = [k for k in required if k not in payload]
    if missing:
        raise HTTPException(400, f"missing fields: {missing}")
    trade = storage.open_paper_trade(**{k: payload[k] for k in required},
                                      size=payload.get("size", 1.0))
    return {"trade": trade}


@app.get("/api/quote/{ticker}")
def api_quote(ticker: str):
    """A fast current-price lookup — powers 'close at current price' so
    that label is actually true, not a manually-typed guess."""
    try:
        price = fetch_quote(ticker.upper())
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, f"Could not fetch a current price for {ticker}: {e}")
    return {"ticker": ticker.upper(), "price": price}


@app.post("/api/paper-trades/{trade_id}/close")
def api_close_paper_trade(trade_id: str, payload: dict = Body(default={})):
    exit_price = payload.get("exit_price")
    if exit_price is None:
        raise HTTPException(400, "exit_price is required")
    trade = storage.close_paper_trade(trade_id, exit_price)
    if not trade:
        raise HTTPException(404, "trade not found or already closed")
    return {"trade": trade}


@app.get("/api/paper-trades/analytics")
def api_paper_trade_analytics():
    return storage.paper_trading_analytics()


# ---------------------------------------------------------------------------
# API — Alerts
# ---------------------------------------------------------------------------

@app.get("/api/alerts")
def api_get_alerts():
    return {"alerts": storage.get_alerts()}


# ---------------------------------------------------------------------------
# API — Data source status (Settings tab, honest connection reporting)
# ---------------------------------------------------------------------------

@app.get("/api/data-sources")
def api_data_sources():
    finnhub_status = _check_finnhub()
    return {"sources": [
        {"name": "Price / volume / technicals", "provider": "Yahoo Finance", "connected": True},
        {"name": "News headlines", "provider": "Yahoo Finance", "connected": True},
        {"name": "Price cross-check (stocks)", "provider": "Finnhub", **finnhub_status},
        {"name": "Social sentiment", "provider": "StockTwits / Reddit / X", "connected": False, "note": "Requires paid API key"},
        {"name": "Options flow", "provider": "Unusual Whales / Benzinga", "connected": False, "note": "Requires paid API key"},
        {"name": "On-chain metrics", "provider": "Glassnode / Nansen", "connected": False, "note": "Requires paid API key"},
        {"name": "WhatsApp / Email alerts", "provider": "Twilio / email provider", "connected": False, "note": "Requires provider account"},
    ]}


def _check_finnhub():
    """Not just 'is a key present' — actually makes one live test call so
    Settings never claims 'Connected' for a key that's missing, wrong, or
    expired."""
    if not finnhub_connected():
        return {"connected": False, "note": "Add FINNHUB_API_KEY to .env — free tier, no card required"}
    test_price = fetch_finnhub_quote("AAPL")
    if test_price is None:
        return {"connected": False, "note": "Key configured but the test call failed — check the key at finnhub.io"}
    return {"connected": True, "note": None}


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------

app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc):
    return JSONResponse(status_code=500, content={"error": str(exc)})


if __name__ == "__main__":
    import os
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    # Bind 0.0.0.0 so this also works unmodified on Render/Railway/etc.,
    # which route external traffic to the container on $PORT. Locally this
    # still opens at http://127.0.0.1:<port>.
    host = os.environ.get("HOST", "0.0.0.0")
    print("\nAI Trading Assistant is starting...")
    print(f"Open http://127.0.0.1:{port} in your browser once it says 'Application startup complete'.\n")
    uvicorn.run(app, host=host, port=port)
