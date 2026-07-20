# AI Trading Assistant

A full local web application implementing the product plan: a live market
dashboard, a market scanner across a broad universe (not just your
watchlist), an AI signal engine with confidence scores, morning/afternoon/
evening reports with genuinely different content, full trade recommendation
pages, paper trading, performance analytics, in-app alerts, and settings —
all running on real market data, on your own machine.

## Running it

**One-time setup:**
1. Install Python from [python.org/downloads](https://www.python.org/downloads/) — check "Add python.exe to PATH" during install.
2. Open a terminal in this folder and run:
   ```
   pip install -r requirements.txt
   ```

**Every time you want to use it:**
```
python app.py
```
or just double-click `run.bat`. Then open **http://127.0.0.1:8000** in your
browser. Leave the terminal window open while you use it — closing it stops
the server. Press `Ctrl+C` in the terminal to stop it cleanly.

The first Scanner load fetches and scores ~80 stocks + 15 crypto assets in
one batch, which can take 20–60 seconds depending on your connection; after
that it's cached for 5 minutes so switching tabs is instant.

## What's in the app

| Tab | What it does | Maps to plan section |
|---|---|---|
| **Dashboard** | Bullish/bearish/neutral counts, today's top pick, watchlist snapshot, live sector strength | "Live market dashboard" |
| **Scanner** | Top gainers, top losers, unusual volume, bullish breakouts, bearish breakdowns — across the full universe in `universe.py`, not just your watchlist | "Market scanner" |
| **Watchlist** | Full AI-scored cards for everything you're tracking; add/remove tickers from the top-right search box | "User login and portfolio watchlists" (single-user, no login needed for personal use) |
| **Reports** | Morning (best setups + support/resistance + overnight movers), Afternoon (momentum leaders/laggards + RSI reversal candidates), Evening (winners/losers + next-session watchlist) — three different views, not one relabeled scan | "Morning/afternoon/evening reports" |
| **Paper Trading** | Open/close hypothetical positions at real prices, track win rate and P/L | "Paper trading mode" |
| **Analytics** | Win rate, average win/loss, equity curve chart | "Performance analytics" |
| **Settings** | Add tickers, and an honest status panel showing which data sources are live vs. need your own API key | Data source configuration |

Click any ticker card anywhere in the app to open its full **trade
recommendation page**: asset name, reason (plain-English explanation),
entry range, stop-loss, target 1 & 2, exit conditions, risk level, a price
chart, detected candlestick patterns, and real recent news headlines.

**Alerts**: the app watches your watchlist and logs an in-app alert (bell
icon, top right) whenever a ticker's signal flips direction (e.g. Neutral →
Bullish). If you allow browser notifications when prompted, you'll also get
a desktop notification. This is a real, working alert mechanism — it just
requires the app to be open in a tab. Email/WhatsApp delivery needs a paid
provider account (see "Honest limitations" below).

## Architecture

```
app.py              FastAPI backend — all API endpoints, serves the frontend
signal_engine.py     Indicators (RSI, MACD, Bollinger, ATR, VWAP), candlestick
                      pattern detection, headline sentiment, composite scoring
data_fetcher.py       All network calls: live OHLCV + real news via yfinance
universe.py            The scanner's universe (~80 stocks, 11 sector ETFs, 15 crypto)
scanner.py               Gainers/losers/volume/breakout filters, sector strength
reports.py                 Morning/afternoon/evening report content logic
storage.py                  Watchlist, paper trades, and alerts — local JSON files
frontend/index.html          The app shell
frontend/app.js                All frontend logic (vanilla JS, no build step)
frontend/styles.css              Dark trading-platform theme
data/                              Created on first run — your watchlist, paper trades, alerts
```

This matches the plan's tech stack choice of a Python backend with a web
frontend. Storage uses local JSON files instead of PostgreSQL/TimescaleDB +
Redis — the right tradeoff for a single-user personal tool (zero setup,
same data model), and easy to swap for a real database later if you ever
need multi-user support.

## Honest limitations — what's real vs. not connected

Every price, indicator, chart, and news headline in this app is real,
live data — nothing is fabricated. A few pieces from the original spec need
paid third-party accounts that only you can sign up for, so instead of
faking them, the app clearly marks them as **not connected** (see the
Settings tab):

- **Social sentiment** (StockTwits/Reddit/X) — needs a paid API tier.
- **Options flow** (Unusual Whales, Benzinga, etc.) — needs a paid subscription.
- **On-chain metrics** (Glassnode, Nansen) — needs a paid subscription.
- **WhatsApp/email delivery** of alerts — needs a Twilio/Meta Business or
  email provider account. In-app + desktop notifications work today for free.

What **is** real: price/volume/technicals (RSI, MACD, Bollinger, ATR,
moving averages, a daily-bar VWAP approximation), candlestick pattern
detection, sector strength (computed live from sector ETFs, not guessed),
and news sentiment (real headlines from Yahoo Finance, scored with a
transparent keyword heuristic — labeled as such, not presented as a
trained model).

Also worth knowing: "scan global stocks and cryptocurrencies in real time"
in the original plan implies continuous, second-by-second market-wide
coverage, which needs a paid institutional data feed and always-on server
infrastructure. This app scans on-demand (each time you open a tab or hit
refresh) across a curated universe of ~95 liquid, well-known assets — a
practical, honest approximation for personal use, not literally every
listed instrument worldwide.

### On data accuracy

All price/volume/technical data comes from Yahoo Finance via the `yfinance`
library — free, no key required, and accurate enough for a personal
decision-support tool. Worth knowing: it's an unofficial wrapper, not a
licensed commercial feed, and independent testing has found occasional
deviations (mostly on illiquid/international tickers, rarely on large-cap
US names) — not suitable for automated/algorithmic trading, which this app
doesn't do. A free optional second source is supported: add a Finnhub API
key (finnhub.io, no card required, 60 req/min free tier) to a `.env` file
in this folder (see `.env.example`) and the signal detail page will show a
live price cross-check against Yahoo's number, flagging any disagreement
over 1.5%. The Settings tab shows whether it's actually working (it makes a
real test call, not just "is a key present").

## Editing your watchlist / scanner universe

- **Watchlist**: use the search box (top right) or the Settings tab — no
  file editing needed, it's saved to `data/watchlist.json`.
- **Scanner universe**: edit `universe.py` directly to add/remove the
  stocks, sector ETFs, or crypto pairs the Scanner covers.

## Troubleshooting

- **`'python' is not recognized...`** — reinstall Python and check "Add
  python.exe to PATH", or use `py app.py` instead.
- **`ModuleNotFoundError`** — run `pip install -r requirements.txt` again.
- **Scanner tab is slow on first load** — normal, it's fetching ~95 tickers
  in one batch; subsequent loads within 5 minutes are instant (cached).
- **A ticker fails to load** — check the symbol is a valid Yahoo Finance
  ticker (crypto needs the `-USD` suffix, e.g. `DOGE-USD`).
- **Port 8000 already in use** — close any other program using that port,
  or edit the `port=8000` line at the bottom of `app.py`.

## Going further

- **Run it continuously**: use Windows Task Scheduler to start `app.py` at
  login, or deploy it to a small always-on VPS if you want it reachable from
  your phone.
- **Real WhatsApp/email alerts**: sign up for Twilio (WhatsApp Business API)
  or any email provider, drop the credentials into a `.env` file, and add a
  ~15-line delivery function next to `storage.log_alert()` in `app.py`.
- **Paid data sources**: once you have a Benzinga/Unusual Whales/Glassnode
  key, add a fetch function in `data_fetcher.py` and a new weighted
  component in `signal_engine.analyze()` — the scoring engine was built to
  make this a small addition, not a redesign.
- **Mobile app**: this backend already exposes a clean REST API
  (`/api/watchlist`, `/api/scanner`, `/api/signal/{ticker}`, etc.) — a
  Flutter or React Native app per the original plan could consume it
  directly with no backend changes.

## Disclaimer

This is a personal, informational tool. It does not constitute financial
advice, and technical indicators do not guarantee future results. Nothing
here executes real trades — paper trading is entirely hypothetical.
