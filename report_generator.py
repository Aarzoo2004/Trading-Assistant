"""
AI Trading Assistant — Report Generator
=========================================
Renders the scored signals from signal_engine.analyze() into a polished,
self-contained HTML dashboard styled after the morning/afternoon/evening
report concept in the project plan.
"""

import json
from datetime import datetime

BADGE_COLOR = {"Bullish": "#16a34a", "Bearish": "#dc2626", "Neutral": "#a1a1aa"}
BADGE_BG = {"Bullish": "rgba(22,163,74,0.14)", "Bearish": "rgba(220,38,38,0.14)", "Neutral": "rgba(161,161,170,0.14)"}


def fmt_price(v, asset_class):
    if asset_class == "crypto" and v < 10:
        return f"${v:,.4f}"
    return f"${v:,.2f}"


def score_bar(score, direction):
    color = BADGE_COLOR[direction]
    return f'''
    <div class="score-track">
      <div class="score-fill" style="width:{score}%;background:{color}"></div>
    </div>'''


def card_html(r):
    d = r["direction"]
    color = BADGE_COLOR[d]
    bg = BADGE_BG[d]
    ac = r["asset_class"]
    change_color = "#16a34a" if r["day_change_pct"] >= 0 else "#dc2626"
    change_sign = "+" if r["day_change_pct"] >= 0 else ""
    rsi_txt = f'{r["rsi14"]:.0f}' if r["rsi14"] is not None else "—"
    macd_state = "Bullish cross" if (r["macd"] and r["macd"]["hist"] > 0) else ("Bearish cross" if r["macd"] else "—")

    return f'''
    <div class="card">
      <div class="card-top">
        <div>
          <div class="ticker">{r["ticker"]}</div>
          <div class="name">{r["name"]}</div>
        </div>
        <div class="badge" style="color:{color};background:{bg};border:1px solid {color}55">{d}</div>
      </div>

      <div class="price-row">
        <span class="price">{fmt_price(r["price"], ac)}</span>
        <span class="change" style="color:{change_color}">{change_sign}{r["day_change_pct"]:.2f}% today</span>
      </div>

      <div class="score-row">
        <span class="score-label">AI Confidence Score</span>
        <span class="score-value" style="color:{color}">{r["composite_score"]}/100</span>
      </div>
      {score_bar(r["composite_score"], d)}

      <div class="metrics">
        <div class="metric"><span class="m-label">RSI(14)</span><span class="m-val">{rsi_txt}</span></div>
        <div class="metric"><span class="m-label">MACD</span><span class="m-val">{macd_state}</span></div>
        <div class="metric"><span class="m-label">Volume</span><span class="m-val">{r["vol_ratio"]:.1f}x avg</span></div>
        <div class="metric"><span class="m-label">Risk</span><span class="m-val">{r["risk_level"]}</span></div>
      </div>

      <p class="explanation">{r["explanation"]}</p>

      <div class="levels">
        <div class="level"><span class="l-label">Entry</span><span class="l-val">{fmt_price(r["entry_low"], ac)} – {fmt_price(r["entry_high"], ac)}</span></div>
        <div class="level"><span class="l-label">Stop-loss</span><span class="l-val stop">{fmt_price(r["stop_loss"], ac)}</span></div>
        <div class="level"><span class="l-label">Target 1</span><span class="l-val target">{fmt_price(r["target1"], ac)}</span></div>
        <div class="level"><span class="l-label">Target 2</span><span class="l-val target">{fmt_price(r["target2"], ac)}</span></div>
      </div>
      <div class="asof">As of {r["as_of"]} close</div>
    </div>'''


def section_html(title, subtitle, items):
    cards = "\n".join(card_html(r) for r in items)
    return f'''
    <section>
      <div class="section-head">
        <h2>{title}</h2>
        <span class="section-sub">{subtitle}</span>
      </div>
      <div class="card-grid">
        {cards}
      </div>
    </section>'''


def build_report(results, report_title="Morning Report", report_date=None):
    report_date = report_date or datetime.now().strftime("%A, %B %d, %Y")

    stocks = sorted([r for r in results if r["asset_class"] == "stock"], key=lambda r: -r["composite_score"])
    cryptos = sorted([r for r in results if r["asset_class"] == "crypto"], key=lambda r: -r["composite_score"])

    n_bull = sum(1 for r in results if r["direction"] == "Bullish")
    n_bear = sum(1 for r in results if r["direction"] == "Bearish")
    n_neut = sum(1 for r in results if r["direction"] == "Neutral")

    top_pick = max(results, key=lambda r: r["composite_score"])

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Trading Assistant — {report_title}</title>
<style>
  :root {{
    --bg: #0b0d12;
    --panel: #12151c;
    --panel-2: #171b24;
    --border: #22262f;
    --text: #e7e9ee;
    --text-dim: #9aa0ac;
    --accent: #6366f1;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    padding: 32px 24px 64px;
  }}
  .wrap {{ max-width: 1180px; margin: 0 auto; }}
  header {{
    display: flex; justify-content: space-between; align-items: flex-end;
    flex-wrap: wrap; gap: 16px;
    border-bottom: 1px solid var(--border);
    padding-bottom: 20px; margin-bottom: 28px;
  }}
  header h1 {{ margin: 0 0 4px; font-size: 26px; letter-spacing: -0.5px; }}
  header .sub {{ color: var(--text-dim); font-size: 14px; }}
  .disclaimer-pill {{
    font-size: 11px; color: var(--text-dim); background: var(--panel);
    border: 1px solid var(--border); border-radius: 20px; padding: 6px 14px;
  }}
  .summary-bar {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px;
    margin-bottom: 36px;
  }}
  .summary-box {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px 18px;
  }}
  .summary-box .big {{ font-size: 26px; font-weight: 700; }}
  .summary-box .lab {{ font-size: 12px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.5px; margin-top: 4px; }}
  section {{ margin-bottom: 40px; }}
  .section-head {{ display: flex; align-items: baseline; gap: 12px; margin-bottom: 16px; }}
  .section-head h2 {{ margin: 0; font-size: 19px; }}
  .section-sub {{ color: var(--text-dim); font-size: 13px; }}
  .card-grid {{
    display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 16px;
  }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px; display: flex; flex-direction: column;
  }}
  .card-top {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px; }}
  .ticker {{ font-size: 17px; font-weight: 700; }}
  .name {{ font-size: 12px; color: var(--text-dim); }}
  .badge {{ font-size: 11px; font-weight: 600; padding: 4px 10px; border-radius: 20px; white-space: nowrap; }}
  .price-row {{ display: flex; align-items: baseline; gap: 10px; margin-bottom: 12px; }}
  .price {{ font-size: 22px; font-weight: 700; }}
  .change {{ font-size: 13px; font-weight: 600; }}
  .score-row {{ display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px; }}
  .score-label {{ color: var(--text-dim); }}
  .score-value {{ font-weight: 700; }}
  .score-track {{ height: 6px; background: #23272f; border-radius: 4px; overflow: hidden; margin-bottom: 14px; }}
  .score-fill {{ height: 100%; border-radius: 4px; }}
  .metrics {{
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px;
    background: var(--panel-2); border-radius: 10px; padding: 10px 8px; margin-bottom: 12px;
  }}
  .metric {{ display: flex; flex-direction: column; align-items: center; text-align: center; }}
  .m-label {{ font-size: 10px; color: var(--text-dim); text-transform: uppercase; }}
  .m-val {{ font-size: 12.5px; font-weight: 600; margin-top: 2px; }}
  .explanation {{ font-size: 13px; line-height: 1.5; color: #c7cad1; margin: 0 0 14px; flex-grow: 1; }}
  .levels {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }}
  .level {{ display: flex; justify-content: space-between; font-size: 12px; background: var(--panel-2); padding: 7px 10px; border-radius: 8px; }}
  .l-label {{ color: var(--text-dim); }}
  .l-val {{ font-weight: 600; }}
  .l-val.stop {{ color: #f87171; }}
  .l-val.target {{ color: #4ade80; }}
  .asof {{ font-size: 10.5px; color: #5b616c; margin-top: 4px; }}
  footer {{
    margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border);
    font-size: 12px; color: var(--text-dim); line-height: 1.6;
  }}
  .top-pick {{
    background: linear-gradient(135deg, rgba(99,102,241,0.12), rgba(99,102,241,0.03));
    border: 1px solid rgba(99,102,241,0.35); border-radius: 14px; padding: 18px 20px; margin-bottom: 36px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
  }}
  .top-pick .label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: var(--accent); font-weight: 700; }}
  .top-pick .ticker-big {{ font-size: 20px; font-weight: 700; margin-top: 4px; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>AI Trading Assistant — {report_title}</h1>
      <div class="sub">{report_date} · {len(results)} assets scanned · stocks + crypto</div>
    </div>
    <div class="disclaimer-pill">Decision support only — not financial advice</div>
  </header>

  <div class="summary-bar">
    <div class="summary-box"><div class="big" style="color:{BADGE_COLOR['Bullish']}">{n_bull}</div><div class="lab">Bullish signals</div></div>
    <div class="summary-box"><div class="big" style="color:{BADGE_COLOR['Bearish']}">{n_bear}</div><div class="lab">Bearish signals</div></div>
    <div class="summary-box"><div class="big" style="color:{BADGE_COLOR['Neutral']}">{n_neut}</div><div class="lab">Neutral / mixed</div></div>
    <div class="summary-box"><div class="big">{len(results)}</div><div class="lab">Total scanned</div></div>
  </div>

  <div class="top-pick">
    <div>
      <div class="label">Highest-conviction setup today</div>
      <div class="ticker-big">{top_pick["ticker"]} — {top_pick["name"]} · {top_pick["composite_score"]}/100 {top_pick["direction"]}</div>
    </div>
    <div style="max-width:520px;font-size:13px;color:#c7cad1">{top_pick["explanation"]}</div>
  </div>

  {section_html("Stocks", f"{len(stocks)} tickers · ranked by AI confidence score", stocks)}
  {section_html("Crypto", f"{len(cryptos)} assets · ranked by AI confidence score", cryptos)}

  <footer>
    <strong>How this works:</strong> each score blends trend (35%), momentum via RSI/MACD (30%), mean-reversion position within Bollinger Bands (15%), and volume confirmation (20%) into a single 0–100 confidence score, computed from real daily OHLCV price history. Entry ranges, stop-losses, and targets are derived from each asset's 14-day Average True Range (ATR).<br><br>
    <strong>Disclaimer:</strong> This report is generated for personal, informational use only and does not constitute investment advice. Past price action and technical indicators do not guarantee future results. Always size positions according to your own risk tolerance.
  </footer>
</div>
</body>
</html>'''
    return html


if __name__ == "__main__":
    print("This module is a library used by generate_report.py — run that instead:")
    print("    python generate_report.py")
