"""
Morning / Afternoon / Evening reports — each shows genuinely different
content computed from the same underlying scored data, matching the report
cadence from the original project plan (not just three copies of one scan).
"""


def _support_resistance(r):
    bb = r.get("bollinger")
    levels = {"support": [], "resistance": []}
    if r.get("sma20"):
        (levels["support"] if r["price"] > r["sma20"] else levels["resistance"]).append(round(r["sma20"], 2))
    if r.get("sma50"):
        (levels["support"] if r["price"] > r["sma50"] else levels["resistance"]).append(round(r["sma50"], 2))
    if bb:
        levels["support"].append(round(bb["lower"], 2))
        levels["resistance"].append(round(bb["upper"], 2))
    levels["support"] = sorted(set(levels["support"]), reverse=True)[:2]
    levels["resistance"] = sorted(set(levels["resistance"]))[:2]
    return levels


def morning_report(watchlist_results, scanner_results):
    """Best setups for the day + key support/resistance + overnight movers."""
    pool = {r["ticker"]: r for r in (scanner_results + watchlist_results)}.values()
    best_setups = sorted(pool, key=lambda r: -r["composite_score"])[:8]
    overnight_movers = sorted(pool, key=lambda r: -abs(r["day_change_pct"]))[:8]

    return {
        "type": "morning",
        "title": "Morning Report",
        "summary": "Best setups for today, key support/resistance levels, and the biggest overnight movers.",
        "best_setups": [
            {**{k: r[k] for k in ("ticker", "name", "price", "composite_score", "direction", "explanation")},
             "levels": _support_resistance(r)}
            for r in best_setups
        ],
        "overnight_movers": [
            {k: r[k] for k in ("ticker", "name", "price", "day_change_pct", "direction")}
            for r in overnight_movers
        ],
        "watchlist": watchlist_results,
    }


def afternoon_report(watchlist_results, scanner_results):
    """Strongest intraday/short-term momentum + reversal candidates."""
    pool = list({r["ticker"]: r for r in (scanner_results + watchlist_results)}.values())
    momentum_leaders = sorted(pool, key=lambda r: -r["mom5"])[:8]
    momentum_laggards = sorted(pool, key=lambda r: r["mom5"])[:8]
    reversal_candidates = [
        r for r in pool
        if r.get("rsi14") is not None and (r["rsi14"] >= 70 or r["rsi14"] <= 30)
    ]
    reversal_candidates.sort(key=lambda r: -abs(r["rsi14"] - 50))

    return {
        "type": "afternoon",
        "title": "Afternoon Update",
        "summary": "Strongest short-term momentum, weakest momentum, and potential reversal setups (RSI extremes).",
        "momentum_leaders": [
            {k: r[k] for k in ("ticker", "name", "price", "mom5", "direction")}
            for r in momentum_leaders
        ],
        "momentum_laggards": [
            {k: r[k] for k in ("ticker", "name", "price", "mom5", "direction")}
            for r in momentum_laggards
        ],
        "reversal_candidates": [
            {k: r[k] for k in ("ticker", "name", "price", "rsi14", "direction", "explanation")}
            for r in reversal_candidates[:8]
        ],
        "watchlist": watchlist_results,
    }


def evening_report(watchlist_results, scanner_results):
    """Today's winners/losers + a bullish watchlist for the next session."""
    pool = list({r["ticker"]: r for r in (scanner_results + watchlist_results)}.values())
    winners = sorted([r for r in pool if r["day_change_pct"] > 0], key=lambda r: -r["day_change_pct"])[:8]
    losers = sorted([r for r in pool if r["day_change_pct"] < 0], key=lambda r: r["day_change_pct"])[:8]
    next_session = sorted(
        [r for r in pool if r["direction"] == "Bullish"],
        key=lambda r: -r["composite_score"],
    )[:8]

    return {
        "type": "evening",
        "title": "Evening Wrap-Up",
        "summary": "What worked today, what to avoid, and the bullish watchlist carried into the next session.",
        "winners": [
            {k: r[k] for k in ("ticker", "name", "price", "day_change_pct", "composite_score")}
            for r in winners
        ],
        "losers": [
            {k: r[k] for k in ("ticker", "name", "price", "day_change_pct", "composite_score")}
            for r in losers
        ],
        "next_session_watchlist": [
            {k: r[k] for k in ("ticker", "name", "price", "composite_score", "explanation")}
            for r in next_session
        ],
        "watchlist": watchlist_results,
    }


REPORT_BUILDERS = {
    "morning": morning_report,
    "afternoon": afternoon_report,
    "evening": evening_report,
}
