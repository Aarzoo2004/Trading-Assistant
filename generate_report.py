"""
AI Trading Assistant — main entry point
==========================================
Fetches live data for everything in watchlist.py, scores it with
signal_engine.analyze(), renders the result with report_generator, and
saves an HTML report you can open in any browser.

Usage:
    python generate_report.py                  # auto-picks Morning/Afternoon/Evening by clock time
    python generate_report.py --title "Morning Report"
    python generate_report.py --no-open         # don't auto-open the report in your browser
"""

import argparse
import json
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from watchlist import WATCHLIST
from data_fetcher import fetch_ticker_data
from signal_engine import analyze
from report_generator import build_report

REPORTS_DIR = Path(__file__).parent / "reports"


def auto_title():
    hour = datetime.now().hour
    if hour < 12:
        return "Morning Report"
    if hour < 17:
        return "Afternoon Update"
    return "Evening Wrap-Up"


def run(title=None, auto_open=True, period="4mo"):
    title = title or auto_title()
    results = []
    errors = []

    print(f"Scanning {len(WATCHLIST)} assets...")
    for item in WATCHLIST:
        ticker = item["ticker"]
        try:
            rows = fetch_ticker_data(ticker, period=period)
            result = analyze(ticker, item["name"], item["asset_class"], rows)
            results.append(result)
            print(f"  {ticker:10s} {result['composite_score']:3d}/100  {result['direction']}")
        except Exception as e:  # noqa: BLE001 - keep scanning the rest of the watchlist
            errors.append((ticker, str(e)))
            print(f"  {ticker:10s} FAILED — {e}")

    if not results:
        print("\nNo data could be fetched for any ticker. Check your internet connection.")
        sys.exit(1)

    REPORTS_DIR.mkdir(exist_ok=True)

    html = build_report(results, report_title=title)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    dated_path = REPORTS_DIR / f"report_{stamp}.html"
    latest_path = REPORTS_DIR / "latest.html"
    dated_path.write_text(html, encoding="utf-8")
    latest_path.write_text(html, encoding="utf-8")

    with open(REPORTS_DIR / "latest.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\nSaved: {dated_path}")
    print(f"Saved: {latest_path}")
    if errors:
        print(f"\n{len(errors)} ticker(s) failed to fetch: {', '.join(t for t, _ in errors)}")

    if auto_open:
        webbrowser.open(latest_path.resolve().as_uri())

    return dated_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate an AI trading signal report.")
    parser.add_argument("--title", default=None, help='Report title, e.g. "Morning Report"')
    parser.add_argument("--no-open", action="store_true", help="Don't auto-open the report in your browser")
    parser.add_argument("--period", default="4mo", help="History window to fetch (yfinance period string, default 4mo)")
    args = parser.parse_args()

    run(title=args.title, auto_open=not args.no_open, period=args.period)
