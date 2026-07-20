"""
Local persistence — plain JSON files under data/. This is a personal,
single-user app, so a full Postgres/Redis stack (as in the original plan's
tech-stack section) would be overkill; this keeps the same data model but
in a form that needs zero setup. Swap in a real database later without
touching the API layer if you ever need multi-user support.
"""

import json
import os
import uuid
from pathlib import Path
from datetime import datetime

# Locally this is just ./data next to the code. On a host with an ephemeral
# filesystem (e.g. a serverless platform) you'd need external storage instead
# — but on Render/Railway-style hosts, set DATA_DIR to a mounted persistent
# disk path (e.g. /data) so the watchlist/paper trades/alerts survive
# restarts and deploys instead of resetting to DEFAULT_WATCHLIST each time.
DATA_DIR = Path(os.environ.get("DATA_DIR") or (Path(__file__).parent / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_FILE = DATA_DIR / "watchlist.json"
PAPER_TRADES_FILE = DATA_DIR / "paper_trades.json"
ALERTS_FILE = DATA_DIR / "alerts.json"

DEFAULT_WATCHLIST = [
    {"ticker": "AAPL", "name": "Apple Inc.", "asset_class": "stock", "sector": "Technology"},
    {"ticker": "MSFT", "name": "Microsoft Corp.", "asset_class": "stock", "sector": "Technology"},
    {"ticker": "NVDA", "name": "NVIDIA Corp.", "asset_class": "stock", "sector": "Technology"},
    {"ticker": "AMZN", "name": "Amazon.com Inc.", "asset_class": "stock", "sector": "Consumer Discretionary"},
    {"ticker": "TSLA", "name": "Tesla Inc.", "asset_class": "stock", "sector": "Consumer Discretionary"},
    {"ticker": "GOOGL", "name": "Alphabet Inc.", "asset_class": "stock", "sector": "Communication Services"},
    {"ticker": "META", "name": "Meta Platforms Inc.", "asset_class": "stock", "sector": "Communication Services"},
    {"ticker": "AMD", "name": "Advanced Micro Devices", "asset_class": "stock", "sector": "Technology"},
    {"ticker": "BTC-USD", "name": "Bitcoin", "asset_class": "crypto", "sector": "Crypto"},
    {"ticker": "ETH-USD", "name": "Ethereum", "asset_class": "crypto", "sector": "Crypto"},
    {"ticker": "SOL-USD", "name": "Solana", "asset_class": "crypto", "sector": "Crypto"},
    {"ticker": "BNB-USD", "name": "BNB", "asset_class": "crypto", "sector": "Crypto"},
    {"ticker": "XRP-USD", "name": "XRP", "asset_class": "crypto", "sector": "Crypto"},
]


def _read(path, default):
    if not path.exists():
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default


def _write(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------

def get_watchlist():
    return _read(WATCHLIST_FILE, DEFAULT_WATCHLIST)


def add_to_watchlist(ticker, name, asset_class, sector=None):
    wl = get_watchlist()
    if any(w["ticker"] == ticker for w in wl):
        return wl
    wl.append({"ticker": ticker, "name": name, "asset_class": asset_class, "sector": sector or "Unknown"})
    _write(WATCHLIST_FILE, wl)
    return wl


def remove_from_watchlist(ticker):
    wl = [w for w in get_watchlist() if w["ticker"] != ticker]
    _write(WATCHLIST_FILE, wl)
    return wl


# ---------------------------------------------------------------------------
# Paper trading
# ---------------------------------------------------------------------------

def get_paper_trades():
    return _read(PAPER_TRADES_FILE, [])


def open_paper_trade(ticker, name, direction, entry_price, stop_loss, target1, target2, size=1.0):
    trades = get_paper_trades()
    trade = {
        "id": str(uuid.uuid4())[:8],
        "ticker": ticker,
        "name": name,
        "direction": direction,
        "entry_price": entry_price,
        "stop_loss": stop_loss,
        "target1": target1,
        "target2": target2,
        "size": size,
        "status": "open",
        "opened_at": datetime.now().isoformat(),
        "closed_at": None,
        "exit_price": None,
        "pnl_pct": None,
    }
    trades.append(trade)
    _write(PAPER_TRADES_FILE, trades)
    return trade


def close_paper_trade(trade_id, exit_price):
    trades = get_paper_trades()
    for t in trades:
        if t["id"] == trade_id and t["status"] == "open":
            t["status"] = "closed"
            t["closed_at"] = datetime.now().isoformat()
            t["exit_price"] = exit_price
            direction_mult = 1 if t["direction"] == "Bullish" else -1
            t["pnl_pct"] = round(direction_mult * (exit_price - t["entry_price"]) / t["entry_price"] * 100, 2)
            _write(PAPER_TRADES_FILE, trades)
            return t
    return None


def paper_trading_analytics():
    trades = get_paper_trades()
    closed = [t for t in trades if t["status"] == "closed"]
    open_trades = [t for t in trades if t["status"] == "open"]
    wins = [t for t in closed if t["pnl_pct"] > 0]
    losses = [t for t in closed if t["pnl_pct"] <= 0]

    equity_curve = []
    cumulative = 0.0
    for t in sorted(closed, key=lambda x: x["closed_at"]):
        cumulative += t["pnl_pct"]
        equity_curve.append({"date": t["closed_at"][:10], "cumulative_pnl_pct": round(cumulative, 2)})

    return {
        "total_trades": len(trades),
        "open_trades": len(open_trades),
        "closed_trades": len(closed),
        "win_count": len(wins),
        "loss_count": len(losses),
        "win_rate": round(len(wins) / len(closed) * 100, 1) if closed else None,
        "avg_win_pct": round(sum(t["pnl_pct"] for t in wins) / len(wins), 2) if wins else None,
        "avg_loss_pct": round(sum(t["pnl_pct"] for t in losses) / len(losses), 2) if losses else None,
        "total_pnl_pct": round(sum(t["pnl_pct"] for t in closed), 2) if closed else 0,
        "equity_curve": equity_curve,
    }


# ---------------------------------------------------------------------------
# Alerts log (in-app notification history)
# ---------------------------------------------------------------------------

def get_alerts():
    return _read(ALERTS_FILE, [])


def log_alert(ticker, name, message, level="info"):
    alerts = get_alerts()
    alerts.insert(0, {
        "id": str(uuid.uuid4())[:8],
        "ticker": ticker,
        "name": name,
        "message": message,
        "level": level,
        "created_at": datetime.now().isoformat(),
    })
    alerts = alerts[:200]  # keep the log bounded
    _write(ALERTS_FILE, alerts)
    return alerts
