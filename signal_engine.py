"""
AI Trading Assistant — Signal Engine
=====================================
Core scoring engine: takes OHLCV rows (and optionally real news headlines)
for a ticker, computes technical indicators + basic price-action patterns,
fuses them into a weighted confidence score, and generates entry/stop/target
levels plus a plain-English explanation.

This module has no network code and no hardcoded ticker list — it just
scores data handed to it. See data_fetcher.py for how that data gets pulled
live, and note what this module does NOT do: it never invents a number. If
an indicator can't be computed (not enough history) it's left out of the
score rather than guessed.
"""

import math

# ---------------------------------------------------------------------------
# Technical indicators (plain-Python, no external TA lib needed)
# ---------------------------------------------------------------------------

def sma(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def ema_series(values, period):
    if len(values) < period:
        return []
    k = 2 / (period + 1)
    out = [sum(values[:period]) / period]
    for v in values[period:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def rsi(values, period=14):
    if len(values) < period + 1:
        return None
    deltas = [values[i] - values[i - 1] for i in range(1, len(values))]
    gains = [max(d, 0) for d in deltas]
    losses = [max(-d, 0) for d in deltas]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def macd(values, fast=12, slow=26, signal=9):
    if len(values) < slow + signal:
        return None
    ema_fast = ema_series(values, fast)
    ema_slow = ema_series(values, slow)
    offset = len(ema_fast) - len(ema_slow)
    macd_line = [ema_fast[i + offset] - ema_slow[i] for i in range(len(ema_slow))]
    if len(macd_line) < signal:
        return None
    signal_line = ema_series(macd_line, signal)
    hist = macd_line[-1] - signal_line[-1]
    prev_hist = None
    if len(signal_line) > 1:
        macd_prev = macd_line[len(macd_line) - len(signal_line):][-2]
        prev_hist = macd_prev - signal_line[-2]
    return {
        "macd": macd_line[-1],
        "signal": signal_line[-1],
        "hist": hist,
        "prev_hist": prev_hist,
    }


def bollinger(values, period=20, num_std=2):
    if len(values) < period:
        return None
    window = values[-period:]
    mid = sum(window) / period
    variance = sum((x - mid) ** 2 for x in window) / period
    std = math.sqrt(variance)
    return {"mid": mid, "upper": mid + num_std * std, "lower": mid - num_std * std, "std": std}


def atr(rows, period=14):
    if len(rows) < period + 1:
        return None
    trs = []
    for i in range(1, len(rows)):
        h, l, pc = rows[i]["high"], rows[i]["low"], rows[i - 1]["close"]
        tr = max(h - l, abs(h - pc), abs(l - pc))
        trs.append(tr)
    if len(trs) < period:
        return None
    a = sum(trs[:period]) / period
    for t in trs[period:]:
        a = (a * (period - 1) + t) / period
    return a


def vwap(rows, period=20):
    """Volume-weighted average price over the trailing `period` daily bars
    (a daily-bar approximation of intraday VWAP — labeled as such in the UI,
    not presented as tick-level VWAP)."""
    if len(rows) < period:
        return None
    window = rows[-period:]
    num = sum(((r["high"] + r["low"] + r["close"]) / 3) * r["volume"] for r in window)
    den = sum(r["volume"] for r in window)
    if den == 0:
        return None
    return num / den


# ---------------------------------------------------------------------------
# Basic candlestick / price-action pattern detection
# ---------------------------------------------------------------------------

def detect_patterns(rows):
    """Look at the most recent 1-2 candles for a small set of well-known
    price-action patterns. Returns a list of pattern name strings (empty if
    none detected) — real, computed directly from OHLC, not guessed."""
    if len(rows) < 2:
        return []
    patterns = []
    cur, prev = rows[-1], rows[-2]

    cur_body = abs(cur["close"] - cur["open"])
    cur_range = cur["high"] - cur["low"] or 1e-9
    prev_body = abs(prev["close"] - prev["open"])

    cur_bullish = cur["close"] > cur["open"]
    prev_bullish = prev["close"] > prev["open"]

    # Engulfing patterns
    if not prev_bullish and cur_bullish and cur["open"] <= prev["close"] and cur["close"] >= prev["open"] and cur_body > prev_body:
        patterns.append("Bullish engulfing")
    if prev_bullish and not cur_bullish and cur["open"] >= prev["close"] and cur["close"] <= prev["open"] and cur_body > prev_body:
        patterns.append("Bearish engulfing")

    # Doji: tiny body relative to range
    if cur_body / cur_range < 0.1:
        patterns.append("Doji (indecision)")

    # Hammer: small body in top third of range, long lower wick, little/no upper wick
    upper_wick = cur["high"] - max(cur["open"], cur["close"])
    lower_wick = min(cur["open"], cur["close"]) - cur["low"]
    if cur_body / cur_range < 0.35 and lower_wick > 2 * cur_body and upper_wick < cur_body:
        patterns.append("Hammer (potential bounce)")

    # Shooting star: small body in bottom third, long upper wick
    if cur_body / cur_range < 0.35 and upper_wick > 2 * cur_body and lower_wick < cur_body:
        patterns.append("Shooting star (potential reversal down)")

    return patterns


# ---------------------------------------------------------------------------
# Lightweight, honest headline sentiment
# ---------------------------------------------------------------------------
# Keyword-based, not a trained model — labeled as such everywhere it's shown.
# Real headlines in, a simple transparent heuristic out; never fabricated.

_POSITIVE_WORDS = {
    "beat", "beats", "surge", "surges", "soar", "soars", "rally", "rallies",
    "upgrade", "upgrades", "upgraded", "record", "strong", "growth", "buy",
    "outperform", "bullish", "gain", "gains", "jump", "jumps", "profit",
    "win", "wins", "top", "tops", "raise", "raised", "raises", "boost",
    "boosts", "positive", "optimis", "expand", "expands", "breakthrough",
}
_NEGATIVE_WORDS = {
    "miss", "misses", "missed", "plunge", "plunges", "crash", "crashes",
    "downgrade", "downgrades", "downgraded", "weak", "decline", "declines",
    "sell", "underperform", "bearish", "loss", "losses", "cut", "cuts",
    "lawsuit", "probe", "recall", "fall", "falls", "drop", "drops", "warn",
    "warns", "warning", "concern", "concerns", "layoff", "layoffs",
    "investigation", "fraud", "delay", "delays",
}


def score_headlines(headlines):
    """headlines: list of title strings. Returns (score 0-100, matched_words)
    or (None, []) if there's nothing to score (never fabricates a neutral
    score from zero data — caller should just omit the component)."""
    if not headlines:
        return None, []
    pos, neg, matched = 0, 0, []
    for title in headlines:
        words = {w.strip(".,!?:;\"'()").lower() for w in title.split()}
        p = words & _POSITIVE_WORDS
        n = words & _NEGATIVE_WORDS
        pos += len(p)
        neg += len(n)
        matched.extend(sorted(p | n))
    total = pos + neg
    if total == 0:
        return 50, []  # headlines exist but carry no detectable sentiment words
    score = 50 + (pos - neg) / total * 50
    return round(max(0, min(100, score))), matched


# ---------------------------------------------------------------------------
# Scoring engine
# ---------------------------------------------------------------------------

MIN_ROWS_REQUIRED = 40  # need ~40+ daily bars for MACD(12,26,9) to be meaningful


def analyze(ticker, name, asset_class, rows, headlines=None, sector=None):
    """Score one asset. `rows` must be sorted oldest-first and contain at
    least MIN_ROWS_REQUIRED bars with open/high/low/close/volume.
    `headlines` (optional) is a list of real news title strings."""
    if len(rows) < MIN_ROWS_REQUIRED:
        raise ValueError(
            f"{ticker}: only {len(rows)} bars of history, need at least {MIN_ROWS_REQUIRED}"
        )

    closes = [r["close"] for r in rows]
    volumes = [r["volume"] for r in rows]
    last = rows[-1]
    price = last["close"]

    sma20 = sma(closes, 20)
    sma50 = sma(closes, 50)
    rsi14 = rsi(closes, 14)
    macd_data = macd(closes)
    bb = bollinger(closes, 20)
    atr14 = atr(rows, 14)
    vwap20 = vwap(rows, 20)
    vol_avg20 = sma(volumes, 20)
    vol_ratio = (last["volume"] / vol_avg20) if vol_avg20 else 1.0
    patterns = detect_patterns(rows)
    sentiment_score, matched_words = score_headlines(headlines)

    prev_close = rows[-2]["close"] if len(rows) > 1 else price
    day_change_pct = (price - prev_close) / prev_close * 100
    mom5 = (price - closes[-6]) / closes[-6] * 100 if len(closes) > 6 else 0
    mom20 = (price - closes[-21]) / closes[-21] * 100 if len(closes) > 21 else 0
    period_high = max(closes)
    period_low = min(closes)

    # ---- component scores, each 0-100 ----
    reasons = []

    # Trend component: price vs SMA20/SMA50/VWAP alignment
    trend_score = 50
    if sma20 and sma50:
        if price > sma20 > sma50:
            trend_score = 85
            reasons.append(f"price (${price:,.2f}) is above both its 20-day (${sma20:,.2f}) and 50-day (${sma50:,.2f}) moving averages, confirming an established uptrend")
        elif price < sma20 < sma50:
            trend_score = 15
            reasons.append(f"price (${price:,.2f}) is below both its 20-day (${sma20:,.2f}) and 50-day (${sma50:,.2f}) moving averages, confirming an established downtrend")
        elif price > sma20:
            trend_score = 65
            reasons.append(f"price is above its 20-day average (${sma20:,.2f}) but the longer-term trend is still mixed")
        else:
            trend_score = 35
            reasons.append(f"price is below its 20-day average (${sma20:,.2f}), a short-term headwind")
    elif sma20:
        trend_score = 65 if price > sma20 else 35
    if vwap20:
        if price > vwap20 * 1.01:
            trend_score = min(100, trend_score + 5)
        elif price < vwap20 * 0.99:
            trend_score = max(0, trend_score - 5)

    # Momentum component: MACD + RSI
    momentum_score = 50
    if macd_data:
        if macd_data["hist"] > 0:
            momentum_score += 20
            reasons.append("MACD is above its signal line, a bullish momentum signal")
        else:
            momentum_score -= 20
            reasons.append("MACD is below its signal line, a bearish momentum signal")
        if macd_data["prev_hist"] is not None:
            if macd_data["hist"] > macd_data["prev_hist"]:
                momentum_score += 5
            else:
                momentum_score -= 5
    if rsi14 is not None:
        if 50 <= rsi14 <= 70:
            momentum_score += 15
            reasons.append(f"RSI at {rsi14:.0f} shows healthy bullish momentum without being overbought")
        elif rsi14 > 70:
            momentum_score -= 10
            reasons.append(f"RSI at {rsi14:.0f} is in overbought territory, raising pullback risk")
        elif 30 <= rsi14 < 50:
            momentum_score -= 5
            reasons.append(f"RSI at {rsi14:.0f} is soft but not yet oversold")
        else:
            momentum_score += 10
            reasons.append(f"RSI at {rsi14:.0f} is oversold, which can precede a bounce")
    momentum_score = max(0, min(100, momentum_score))

    # Volatility / mean-reversion component: position within Bollinger Bands
    volatility_score = 50
    if bb:
        band_width = bb["upper"] - bb["lower"]
        if band_width > 0:
            position = (price - bb["lower"]) / band_width
            if position < 0.15:
                volatility_score = 70
                reasons.append("price is near the lower Bollinger Band, a potential bounce zone")
            elif position > 0.85:
                volatility_score = 30
                reasons.append("price is near the upper Bollinger Band, a potential pullback zone")
            else:
                volatility_score = 50

    # Volume confirmation component
    volume_score = 50
    if vol_ratio > 1.5 and day_change_pct > 0:
        volume_score = 80
        reasons.append(f"volume is running {vol_ratio:.1f}x the 20-day average on an up day, confirming buyer interest")
    elif vol_ratio > 1.5 and day_change_pct < 0:
        volume_score = 20
        reasons.append(f"volume is running {vol_ratio:.1f}x the 20-day average on a down day, a distribution warning sign")
    elif vol_ratio < 0.6:
        volume_score = 45
        reasons.append("volume is unusually light, so the current move lacks strong conviction")

    # Price-action patterns nudge the score a little and get called out
    if patterns:
        bullish_patterns = {"Bullish engulfing", "Hammer (potential bounce)"}
        bearish_patterns = {"Bearish engulfing", "Shooting star (potential reversal down)"}
        if any(p in bullish_patterns for p in patterns):
            volatility_score = min(100, volatility_score + 10)
        if any(p in bearish_patterns for p in patterns):
            volatility_score = max(0, volatility_score - 10)
        reasons.append(f"the latest candle shows a {patterns[0].lower()} pattern")

    # ---- weighted composite (headline sentiment only counted if we have real headlines) ----
    if sentiment_score is not None:
        weights = {"trend": 0.30, "momentum": 0.25, "volatility": 0.12, "volume": 0.18, "sentiment": 0.15}
        if matched_words:
            reasons.append(f"recent headlines skew {'positive' if sentiment_score > 55 else 'negative' if sentiment_score < 45 else 'neutral'} ({', '.join(matched_words[:3])})")
        composite = (
            trend_score * weights["trend"]
            + momentum_score * weights["momentum"]
            + volatility_score * weights["volatility"]
            + volume_score * weights["volume"]
            + sentiment_score * weights["sentiment"]
        )
    else:
        weights = {"trend": 0.35, "momentum": 0.30, "volatility": 0.15, "volume": 0.20}
        composite = (
            trend_score * weights["trend"]
            + momentum_score * weights["momentum"]
            + volatility_score * weights["volatility"]
            + volume_score * weights["volume"]
        )
    composite = round(max(1, min(99, composite)))

    if composite >= 65:
        direction = "Bullish"
    elif composite <= 35:
        direction = "Bearish"
    else:
        direction = "Neutral"

    # ---- entry / stop-loss / target levels (ATR-based) ----
    atr_val = atr14 if atr14 else price * 0.02
    risk_pct = atr_val / price * 100
    if risk_pct < 2:
        risk_level = "Low"
    elif risk_pct < 4.5:
        risk_level = "Medium"
    else:
        risk_level = "High"

    if direction == "Bullish":
        entry_low, entry_high = price * 0.997, price * 1.005
        stop_loss = price - 1.5 * atr_val
        target1 = price + 1.5 * atr_val
        target2 = price + 3.0 * atr_val
        exit_condition = f"Exit if price closes below ${stop_loss:,.2f} (stop) or take profit into strength near ${target2:,.2f}; trail the stop up to break-even once Target 1 is hit."
    elif direction == "Bearish":
        entry_low, entry_high = price * 0.995, price * 1.003
        stop_loss = price + 1.5 * atr_val
        target1 = price - 1.5 * atr_val
        target2 = price - 3.0 * atr_val
        exit_condition = f"Exit (cover) if price closes above ${stop_loss:,.2f} (stop) or take profit near ${target2:,.2f}; trail the stop down to break-even once Target 1 is hit."
    else:
        entry_low, entry_high = price * 0.995, price * 1.005
        stop_loss = price - 1.2 * atr_val
        target1 = price + 1.2 * atr_val
        target2 = price + 2.2 * atr_val
        exit_condition = "Signals are mixed. Consider waiting for a clearer trend/momentum alignment before sizing a full position."

    explanation = _build_explanation(ticker, direction, composite, reasons, mom5, mom20)
    # A one-fact takeaway for glanceable surfaces (e.g. the dashboard's top-pick
    # banner) — the full multi-factor breakdown lives in `explanation` instead,
    # shown on the signal detail page so the banner itself isn't a wall of text.
    if reasons:
        short_summary = reasons[0][0].upper() + reasons[0][1:] + "."
    else:
        short_summary = f"{ticker} scores {composite}/100 ({direction})."

    return {
        "ticker": ticker,
        "name": name,
        "asset_class": asset_class,
        "sector": sector,
        "price": price,
        "day_change_pct": day_change_pct,
        "mom5": mom5,
        "mom20": mom20,
        "period_high": period_high,
        "period_low": period_low,
        "rsi14": rsi14,
        "sma20": sma20,
        "sma50": sma50,
        "macd": macd_data,
        "bollinger": bb,
        "atr": atr_val,
        "vwap20": vwap20,
        "vol_ratio": vol_ratio,
        "patterns": patterns,
        "sentiment_score": sentiment_score,
        "composite_score": composite,
        "direction": direction,
        "risk_level": risk_level,
        "entry_low": entry_low,
        "entry_high": entry_high,
        "stop_loss": stop_loss,
        "target1": target1,
        "target2": target2,
        "exit_condition": exit_condition,
        "explanation": explanation,
        "short_summary": short_summary,
        "reasons": reasons,
        "as_of": last["date"].strftime("%b %d, %Y"),
        "history": [{"date": r["date"].strftime("%Y-%m-%d"), "close": r["close"]} for r in rows[-60:]],
    }


def _build_explanation(ticker, direction, score, reasons, mom5, mom20):
    lead = {
        "Bullish": f"{ticker} scores {score}/100 (Bullish).",
        "Bearish": f"{ticker} scores {score}/100 (Bearish).",
        "Neutral": f"{ticker} scores {score}/100 (Neutral): signals are mixed.",
    }[direction]
    momentum_note = ""
    if abs(mom5) > 0.1:
        momentum_note = f" It has moved {mom5:+.1f}% over the last 5 sessions and {mom20:+.1f}% over the last 20."
    reason_text = " ".join(r[0].upper() + r[1:] + "." for r in reasons[:4])
    return f"{lead}{momentum_note} {reason_text}"
