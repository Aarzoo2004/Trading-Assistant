// AI Trading Assistant — frontend logic. Vanilla JS, no build step.

const state = {
  watchlist: null,
  watchlistFailures: {},
  watchlistSignalFilter: "all",
  scannerCache: {},
  scannerResults: [],
  scannerSignalFilter: "all",
  currentScannerFilter: "gainers",
  currentReport: "morning",
  alertsSeen: 0,
};

// ---------------------------------------------------------------------------
// Formatting helpers
// ---------------------------------------------------------------------------

function fmtPrice(v, assetClass) {
  if (v === null || v === undefined) return "—";
  if (assetClass === "crypto" && v < 10) return "$" + v.toFixed(4);
  return "$" + v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtPct(v, digits = 2) {
  if (v === null || v === undefined) return "—";
  const sign = v >= 0 ? "+" : "";
  return sign + v.toFixed(digits) + "%";
}
function changeClass(v) { return v >= 0 ? "up" : "down"; }
function badgeColor(direction) {
  return { Bullish: "#16a34a", Bearish: "#dc2626", Neutral: "#a1a1aa" }[direction] || "#a1a1aa";
}
function scoreBadge(direction, value) {
  return `<span class="badge ${direction}">${value}</span>`;
}

async function api(path, opts) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || body.error || `Request failed: ${res.status}`);
  }
  return res.json();
}

function toast(msg) {
  const c = document.getElementById("toast-container");
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  c.appendChild(el);
  setTimeout(() => el.remove(), 5000);
}

// ---------------------------------------------------------------------------
// Tab navigation
// ---------------------------------------------------------------------------

const TAB_TITLES = {
  dashboard: ["Dashboard", "Live overview of your watchlist, top pick, and sector strength"],
  scanner: ["Market Scanner", "Discover opportunities across the full universe"],
  watchlist: ["Watchlist", "Your tracked assets, fully scored"],
  reports: ["Reports", "Morning / afternoon / evening briefings"],
  paper: ["Paper Trading", "Practice with real prices, zero real risk"],
  analytics: ["Performance Analytics", "How your paper trades have done"],
  settings: ["Settings", "Watchlist and data source configuration"],
};

document.querySelectorAll(".nav-item").forEach(item => {
  item.addEventListener("click", () => switchTab(item.dataset.tab));
});

function switchTab(tab) {
  document.querySelectorAll(".nav-item").forEach(i => i.classList.toggle("active", i.dataset.tab === tab));
  document.querySelectorAll(".tab-view").forEach(v => v.classList.toggle("active", v.id === "tab-" + tab));
  const [title, sub] = TAB_TITLES[tab];
  document.getElementById("topbar-title").textContent = title;
  document.getElementById("topbar-sub").textContent = sub;
  loadTab(tab);
}

function loadTab(tab) {
  if (tab === "dashboard") loadDashboard();
  else if (tab === "scanner") loadScanner(state.currentScannerFilter);
  else if (tab === "watchlist") loadWatchlist();
  else if (tab === "reports") loadReport(state.currentReport);
  else if (tab === "paper") loadPaperTrading();
  else if (tab === "analytics") loadAnalytics();
  else if (tab === "settings") loadSettings();
}

async function loadSettings() {
  const el = document.getElementById("data-sources-list");
  try {
    const { sources } = await api("/api/data-sources");
    el.innerHTML = sources.map(s => `
      <div class="disconnected-slot" style="${s.connected ? "border-style:solid;border-color:rgba(22,163,74,0.35);color:var(--green)" : ""}">
        <span>${s.name} via ${s.provider}</span>
        <span>${s.connected ? "● Connected" : (s.note || "Not connected")}</span>
      </div>`).join("");
  } catch (e) {
    el.innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

function refreshCurrentTab() {
  const active = document.querySelector(".nav-item.active").dataset.tab;
  loadTab(active);
  toast("Refreshing…");
}

// ---------------------------------------------------------------------------
// Card rendering (shared by dashboard / scanner / watchlist)
// ---------------------------------------------------------------------------

function scoreBar(score, direction) {
  return `<div class="score-track"><div class="score-fill" style="width:${score}%;background:${badgeColor(direction)}"></div></div>`;
}

function buildCard(r, opts = {}) {
  const color = badgeColor(r.direction);
  const changeCls = changeClass(r.day_change_pct);
  const patterns = (r.patterns || []).map(p => `<span class="pill">${p}</span>`).join("");
  return `
  <div class="card" onclick="openSignal('${r.ticker}')">
    <div class="card-top">
      <div>
        <div class="ticker">${r.ticker}</div>
        <div class="name">${r.name}</div>
      </div>
      <div class="badge ${r.direction}">${r.direction}</div>
    </div>
    <div class="price-row">
      <span class="price">${fmtPrice(r.price, r.asset_class)}</span>
      <span class="change ${changeCls}">${fmtPct(r.day_change_pct)} today</span>
    </div>
    <div class="score-row"><span>AI Confidence Score</span><span style="color:${color};font-weight:700">${r.composite_score}/100</span></div>
    ${scoreBar(r.composite_score, r.direction)}
    <p class="mini-explanation">${r.explanation}</p>
    ${patterns ? `<div class="pill-row">${patterns}</div>` : ""}
  </div>`;
}

function cardGrid(results) {
  if (!results || results.length === 0) return `<div class="empty-state">Nothing to show yet.</div>`;
  return `<div class="card-grid">${results.map(r => buildCard(r)).join("")}</div>`;
}

function resultsTable(results) {
  if (!results || results.length === 0) return `<div class="empty-state">Nothing matches this filter.</div>`;
  return `
    <table class="data-table">
      <colgroup><col style="width:6%"><col style="width:32%"><col style="width:16%"><col style="width:16%"><col style="width:14%"><col style="width:16%"></colgroup>
      <thead><tr><th>#</th><th>Asset</th><th>Price</th><th>Change</th><th>Score</th><th>Signal</th></tr></thead>
      <tbody>
        ${results.map((r, i) => `
          <tr onclick="openSignal('${r.ticker}')">
            <td class="rank-cell">${i + 1}</td>
            <td><strong>${r.ticker}</strong> <span style="color:var(--text-dim);font-size:12.5px">${r.name}</span></td>
            <td>${fmtPrice(r.price, r.asset_class)}</td>
            <td><span class="change ${changeClass(r.day_change_pct)}">${fmtPct(r.day_change_pct)}</span></td>
            <td><strong>${r.composite_score}</strong></td>
            <td><span class="badge ${r.direction}">${r.direction}</span></td>
          </tr>`).join("")}
      </tbody>
    </table>`;
}

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

async function loadDashboard() {
  try {
    const { results } = await api("/api/watchlist");
    state.watchlist = results;
    renderDashboardStats(results);
    renderDashboardWatchlistMini(results);
  } catch (e) {
    document.getElementById("dash-watchlist-mini").innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
  try {
    const { sectors } = await api("/api/sector-strength");
    renderSectorStrength(sectors, "dash-sectors");
  } catch (e) {
    document.getElementById("dash-sectors").innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

function statBox(icon, color, value, label) {
  return `<div class="stat-box">
    <div class="stat-icon" style="background:${color}">${icon}</div>
    <div class="stat-text">
      <span class="stat-label">${label.toUpperCase()}</span>
      <span class="stat-sep">|</span>
      <span class="stat-value">${value}</span>
    </div>
    <div class="stat-accent" style="background:${color}"></div>
  </div>`;
}

function renderDashboardStats(results) {
  const bull = results.filter(r => r.direction === "Bullish").length;
  const bear = results.filter(r => r.direction === "Bearish").length;
  const neutral = results.filter(r => r.direction === "Neutral").length;
  document.getElementById("dash-stats").innerHTML =
    statBox("▲", "var(--green)", bull, "Bullish") +
    statBox("▼", "var(--red)", bear, "Bearish") +
    statBox("●", "var(--gray)", neutral, "Neutral") +
    statBox("★", "var(--accent)", results.length, "Tracked");

  if (results.length) {
    const top = [...results].sort((a, b) => b.composite_score - a.composite_score)[0];
    document.getElementById("dash-toppick").innerHTML = `
      <div class="top-pick-banner" onclick="openSignal('${top.ticker}')" style="cursor:pointer">
        <div><div class="label">Highest-conviction pick right now</div>
        <div class="headline">${top.ticker} (${top.name}): ${top.composite_score}/100, ${top.direction}</div></div>
        <div style="max-width:480px;text-align:right">
          <div style="font-size:15px;line-height:1.5;color:rgba(255,255,255,0.92)">${top.short_summary}</div>
          <div style="font-size:13px;color:rgba(255,255,255,0.75);margin-top:6px">View full analysis →</div>
        </div>
      </div>`;
  }
}

function renderDashboardWatchlistMini(results) {
  const top6 = [...results].sort((a, b) => b.composite_score - a.composite_score).slice(0, 6);
  const el = document.getElementById("dash-watchlist-mini");
  if (!top6.length) { el.innerHTML = `<div class="empty-state">No data</div>`; return; }
  el.innerHTML = `
    <table class="data-table">
      <colgroup><col style="width:10%"><col style="width:48%"><col style="width:21%"><col style="width:21%"></colgroup>
      <thead><tr><th>#</th><th>Asset</th><th>Price</th><th>Score</th></tr></thead>
      <tbody>
        ${top6.map((r, i) => `
          <tr class="${i === 0 ? "top-row" : ""}" onclick="openSignal('${r.ticker}')">
            <td class="rank-cell">${i + 1}</td>
            <td><strong>${r.ticker}</strong> <span style="color:var(--text-dim);font-size:12.5px">${r.name}</span></td>
            <td>${fmtPrice(r.price, r.asset_class)}</td>
            <td><strong>${r.composite_score}</strong></td>
          </tr>`).join("")}
      </tbody>
    </table>`;
}

let sectorChart = null;

function renderSectorStrength(sectors, elId) {
  const container = document.getElementById(elId);
  if (!sectors || !sectors.length) {
    container.innerHTML = `<div class="empty-state">Unavailable</div>`;
    return;
  }
  if (!window.Chart) {
    // Fallback if Chart.js hasn't loaded for some reason — plain bar rows.
    container.innerHTML = sectors.map(s => `
      <div class="sector-row">
        <div class="sector-name">${s.sector}</div>
        <div class="sector-bar-track"><div class="sector-bar-fill" style="width:${s.score}%;background:${badgeColor(s.direction)}"></div></div>
        <div class="sector-score">${s.score}</div>
      </div>`).join("");
    return;
  }

  const sorted = [...sectors].sort((a, b) => b.score - a.score);
  container.innerHTML = `<canvas id="${elId}-canvas" height="${Math.max(220, sorted.length * 32)}"></canvas>`;
  const ctx = document.getElementById(`${elId}-canvas`);
  const style = getComputedStyle(document.documentElement);
  const gridColor = style.getPropertyValue("--border");
  const tickColor = style.getPropertyValue("--text-dim");

  if (sectorChart) sectorChart.destroy();
  sectorChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: sorted.map(s => s.sector),
      datasets: [{
        data: sorted.map(s => s.score),
        backgroundColor: sorted.map(s => badgeColor(s.direction)),
        borderRadius: 4,
        maxBarThickness: 18,
      }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: { label: ctxItem => `${ctxItem.raw}/100 · ${sorted[ctxItem.dataIndex].direction}` },
        },
      },
      scales: {
        x: { min: 0, max: 100, grid: { color: gridColor }, ticks: { color: tickColor } },
        y: { grid: { display: false }, ticks: { color: tickColor, font: { size: 12 } } },
      },
    },
  });
}

// ---------------------------------------------------------------------------
// Scanner
// ---------------------------------------------------------------------------

document.querySelectorAll('[data-filter]').forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll('[data-filter]').forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    state.currentScannerFilter = tab.dataset.filter;
    loadScanner(tab.dataset.filter);
  });
});

document.getElementById("signal-filter-select").addEventListener("change", (e) => {
  state.scannerSignalFilter = e.target.value;
  renderScannerResults();
});

function renderScannerResults() {
  const el = document.getElementById("scanner-results");
  const filtered = state.scannerSignalFilter === "all"
    ? state.scannerResults
    : state.scannerResults.filter(r => r.direction === state.scannerSignalFilter);
  el.innerHTML = resultsTable(filtered);
}

async function loadScanner(filter) {
  const el = document.getElementById("scanner-results");
  el.innerHTML = `<div class="loading">Scanning the universe. First scan can take up to a minute…</div>`;
  try {
    const data = await api(`/api/scanner?filter=${filter}&include_crypto=true`);
    document.getElementById("scanner-universe-size").textContent = data.universe_size;
    state.scannerResults = data.results;
    renderScannerResults();
  } catch (e) {
    el.innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

// ---------------------------------------------------------------------------
// Watchlist
// ---------------------------------------------------------------------------

async function loadWatchlist() {
  const el = document.getElementById("watchlist-results");
  el.innerHTML = `<div class="loading">Loading…</div>`;
  try {
    const { results, failures } = await api("/api/watchlist");
    state.watchlist = results;
    state.watchlistFailures = failures;
    renderWatchlistResults();
  } catch (e) {
    el.innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

function renderWatchlistResults() {
  const el = document.getElementById("watchlist-results");
  const results = state.watchlist || [];
  const filtered = state.watchlistSignalFilter && state.watchlistSignalFilter !== "all"
    ? results.filter(r => r.direction === state.watchlistSignalFilter)
    : results;
  let html = resultsTable([...filtered].sort((a, b) => b.composite_score - a.composite_score));
  const failures = state.watchlistFailures;
  if (failures && Object.keys(failures).length) {
    html += `<p style="color:var(--text-faint);font-size:11.5px;padding:12px 16px 0">Could not fetch: ${Object.keys(failures).join(", ")}</p>`;
  }
  el.innerHTML = html;
}

document.getElementById("watchlist-signal-select").addEventListener("change", (e) => {
  state.watchlistSignalFilter = e.target.value;
  renderWatchlistResults();
});

async function addTickerFromSearch() {
  const input = document.getElementById("add-ticker-input");
  const ticker = input.value.trim().toUpperCase();
  if (!ticker) return;
  await addTicker(ticker);
  input.value = "";
}
async function addTickerFromSettings() {
  const ticker = document.getElementById("settings-ticker").value.trim().toUpperCase();
  const assetClass = document.getElementById("settings-asset-class").value;
  if (!ticker) return;
  await addTicker(ticker, assetClass);
  document.getElementById("settings-ticker").value = "";
}
async function addTicker(ticker, assetClass) {
  try {
    await api("/api/watchlist/add", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ticker, asset_class: assetClass }),
    });
    toast(`Added ${ticker} to your watchlist`);
    if (document.getElementById("tab-watchlist").classList.contains("active")) loadWatchlist();
    if (document.getElementById("tab-dashboard").classList.contains("active")) loadDashboard();
  } catch (e) {
    toast(`Couldn't add ${ticker}: ${e.message}`);
  }
}
async function removeTicker(ticker) {
  await api("/api/watchlist/remove", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticker }),
  });
  toast(`Removed ${ticker}`);
  loadWatchlist();
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

document.querySelectorAll('[data-report]').forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll('[data-report]').forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    state.currentReport = tab.dataset.report;
    loadReport(tab.dataset.report);
  });
});

async function loadReport(type) {
  const el = document.getElementById("report-results");
  el.innerHTML = `<div class="loading">Building report…</div>`;
  try {
    const r = await api(`/api/report/${type}`);
    el.innerHTML = renderReport(r);
  } catch (e) {
    el.innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

// Reports are rendered as an editorial briefing: a headline banner, one
// featured pick, then compact scannable lists, rather than the card-grid
// layout used by Scanner/Watchlist. Reads like a newsletter you skim.

function reportHero(eyebrow, headline, text) {
  const now = new Date();
  const dateStr = now.toLocaleDateString(undefined, { weekday: "long", year: "numeric", month: "long", day: "numeric" });
  const timeStr = now.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  return `
    <div class="report-hero">
      <div class="eyebrow">${eyebrow}</div>
      <h1>${headline}</h1>
      <p>${text}</p>
      <div class="date">${dateStr} · ${timeStr}</div>
    </div>`;
}

function featureCard(item, sectionLabel) {
  const levels = item.levels;
  const pills = levels ? `
    <div class="pill-row">
      ${(levels.support || []).map(v => `<span class="pill s">Support $${v}</span>`).join("")}
      ${(levels.resistance || []).map(v => `<span class="pill r">Resistance $${v}</span>`).join("")}
    </div>` : "";
  const rsi = (item.rsi14 !== undefined && item.rsi14 !== null) ? Math.round(item.rsi14) : null;
  return `
    ${sectionLabel ? `<div class="section-label">${sectionLabel}</div>` : ""}
    <div class="feature-card" onclick="openSignal('${item.ticker}')">
      <div class="feature-strip">
        <div class="feature-stats">
          <div class="feature-stat"><div class="stat-k">Ticker</div><div class="stat-v">${item.ticker}</div></div>
          <div class="feature-stat"><div class="stat-k">Price</div><div class="stat-v">${fmtPrice(item.price, item.asset_class)}</div></div>
          ${rsi !== null ? `<div class="feature-stat"><div class="stat-k">RSI</div><div class="stat-v">${rsi}</div></div>` : ""}
        </div>
        <div class="feature-stat feature-stat-score"><div class="stat-k">Score</div><div class="stat-v">${item.composite_score}</div></div>
      </div>
      <div class="feature-body">
        <p class="feature-text">${item.explanation}</p>
        ${pills}
      </div>
    </div>`;
}

function briefRow(ticker, name, rightHtml) {
  return `
    <div class="brief-row" onclick="openSignal('${ticker}')">
      <div class="brief-left"><span class="t">${ticker}</span><span class="n">${name}</span></div>
      <div class="brief-right">${rightHtml}</div>
    </div>`;
}

function briefList(rowsHtml, headHtml) {
  const body = rowsHtml || `<div class="empty-state">Nothing to show.</div>`;
  return `<div class="brief-list">${headHtml || ""}${body}</div>`;
}

function renderReport(r) {
  if (r.type === "morning") {
    const best = r.best_setups || [];
    const movers = r.overnight_movers || [];
    const top = best[0];
    const others = best.slice(1);

    let html = reportHero(
      r.title,
      top ? `${top.ticker} leads today's best setups` : "No standout setups this morning",
      r.summary
    );

    html += top
      ? featureCard(top, "Today's top setup")
      : `<div class="section-label">Today's top setup</div><div class="brief-list"><div class="empty-state">Nothing stands out today.</div></div>`;

    html += `<div class="grid-2" style="margin-top:26px">`;
    html += briefList(others.map(s => briefRow(s.ticker, s.name,
      `<span class="brief-price">${fmtPrice(s.price, s.asset_class)}</span>${scoreBadge(s.direction, s.composite_score)}`)).join(""),
      `<div class="mini-head">Also worth watching</div>`);
    html += briefList(movers.map(m => briefRow(m.ticker, m.name,
      `<span class="brief-price">${fmtPrice(m.price, m.asset_class)}</span><span class="change ${changeClass(m.day_change_pct)}">${fmtPct(m.day_change_pct)}</span>`)).join(""),
      `<div class="mini-head">Overnight movers</div>`);
    html += `</div>`;
    return html;
  }

  if (r.type === "afternoon") {
    const leaders = r.momentum_leaders || [];
    const laggards = r.momentum_laggards || [];
    const reversals = r.reversal_candidates || [];
    const top = leaders[0];

    let html = reportHero(
      r.title,
      top ? `${top.ticker} leads momentum this week` : "Momentum is quiet today",
      r.summary
    );

    html += `<div class="grid-2">`;
    html += briefList(leaders.map(m => briefRow(m.ticker, m.name,
      `<span class="brief-price">${fmtPrice(m.price, m.asset_class)}</span><span class="change up">${fmtPct(m.mom5)}</span>`)).join(""),
      `<div class="mini-head up">Momentum leaders (5-day)</div>`);
    html += briefList(laggards.map(m => briefRow(m.ticker, m.name,
      `<span class="brief-price">${fmtPrice(m.price, m.asset_class)}</span><span class="change down">${fmtPct(m.mom5)}</span>`)).join(""),
      `<div class="mini-head down">Momentum laggards (5-day)</div>`);
    html += `</div>`;

    html += `<div class="section-label">Reversal candidates (RSI extremes)</div>`;
    html += reversals.length
      ? briefList(reversals.map(m => briefRow(m.ticker, m.name,
          `<span class="brief-price">RSI ${m.rsi14.toFixed(0)}</span>${m.rsi14 >= 70 ? `<span class="badge Bearish">Overbought</span>` : `<span class="badge Bullish">Oversold</span>`}`)).join(""))
      : `<div class="brief-list"><div class="empty-state">No RSI extremes right now.</div></div>`;
    return html;
  }

  if (r.type === "evening") {
    const winners = r.winners || [];
    const losers = r.losers || [];
    const nextSession = r.next_session_watchlist || [];
    const top = winners[0];

    let html = reportHero(
      r.title,
      top ? `${top.ticker} led the day` : "A quiet day across the board",
      r.summary
    );

    html += `<div class="section-label">Winners &amp; losers</div>`;
    html += `<div class="grid-2">`;
    html += briefList(winners.map(m => briefRow(m.ticker, m.name,
      `<span class="brief-price">${fmtPrice(m.price, m.asset_class)}</span><span class="change up">${fmtPct(m.day_change_pct)}</span>`)).join(""),
      `<div class="mini-head up">Today's winners</div>`);
    html += briefList(losers.map(m => briefRow(m.ticker, m.name,
      `<span class="brief-price">${fmtPrice(m.price, m.asset_class)}</span><span class="change down">${fmtPct(m.day_change_pct)}</span>`)).join(""),
      `<div class="mini-head down">Today's losers</div>`);
    html += `</div>`;

    if (nextSession.length) {
      html += featureCard({ ...nextSession[0], direction: "Bullish" }, "Carried into tomorrow");
      if (nextSession.length > 1) {
        html += `<div class="section-label">Also on watch</div>`;
        html += briefList(nextSession.slice(1).map(s => briefRow(s.ticker, s.name,
          `<span class="brief-price">${fmtPrice(s.price, s.asset_class)}</span>${scoreBadge("Bullish", s.composite_score)}`)).join(""));
      }
    } else {
      html += `<div class="section-label">Carried into tomorrow</div><div class="brief-list"><div class="empty-state">No strong bullish setups.</div></div>`;
    }
    return html;
  }

  return "";
}

// ---------------------------------------------------------------------------
// Signal detail modal
// ---------------------------------------------------------------------------

async function openSignal(ticker) {
  const modal = document.getElementById("signal-modal");
  modal.classList.add("active");
  document.getElementById("modal-body").innerHTML = `<div class="loading">Loading ${ticker}…</div>`;
  try {
    const r = await api(`/api/signal/${ticker}`);
    document.getElementById("modal-body").innerHTML = renderSignalDetail(r);
    if (window.Chart) drawSparkline(r);
  } catch (e) {
    document.getElementById("modal-body").innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}
function closeModal() { document.getElementById("signal-modal").classList.remove("active"); }

function renderSignalDetail(r) {
  const color = badgeColor(r.direction);
  const news = (r.news || []).map(n => `
    <div class="news-item">
      <a href="${n.link}" target="_blank" rel="noopener">${n.title}</a>
      <div class="pub">${n.publisher}</div>
    </div>`).join("") || `<div class="empty-state" style="padding:14px 0">No recent headlines available.</div>`;

  const patterns = (r.patterns || []).map(p => `<span class="pill">${p}</span>`).join("") || `<span class="pill">No pattern detected</span>`;

  const cc = r.cross_check;
  const crossCheckHtml = cc ? `
    <div style="font-size:11.5px;margin-top:6px;color:${cc.agrees ? "var(--text-faint)" : "var(--red)"}">
      ${cc.agrees ? "✓" : "⚠"} Cross-checked with Finnhub: ${fmtPrice(cc.price, r.asset_class)}
      (${cc.diff_pct >= 0 ? "+" : ""}${cc.diff_pct}% vs Yahoo)
    </div>` : "";

  return `
    <div style="display:flex;justify-content:space-between;align-items:flex-start">
      <div>
        <div style="font-size:20px;font-weight:700">${r.ticker} <span style="font-weight:400;color:var(--text-dim);font-size:14px">${r.name}</span></div>
        <div class="price-row" style="margin-top:6px"><span class="price">${fmtPrice(r.price, r.asset_class)}</span>
          <span class="change ${changeClass(r.day_change_pct)}">${fmtPct(r.day_change_pct)} today</span></div>
        ${crossCheckHtml}
      </div>
      <div class="badge ${r.direction}" style="font-size:13px;padding:6px 14px">${r.composite_score}/100 · ${r.direction}</div>
    </div>

    <canvas id="spark-chart" height="70" style="margin:16px 0"></canvas>

    <p style="font-size:13.5px;line-height:1.6;color:#c7cad1">${r.explanation}</p>

    <div class="pill-row">${patterns}</div>

    <div class="levels-grid">
      <div class="level-box"><div class="l-label">Entry range</div><div class="l-val">${fmtPrice(r.entry_low, r.asset_class)} – ${fmtPrice(r.entry_high, r.asset_class)}</div></div>
      <div class="level-box"><div class="l-label">Stop-loss</div><div class="l-val stop">${fmtPrice(r.stop_loss, r.asset_class)}</div></div>
      <div class="level-box"><div class="l-label">Target 1</div><div class="l-val target">${fmtPrice(r.target1, r.asset_class)}</div></div>
      <div class="level-box"><div class="l-label">Target 2</div><div class="l-val target">${fmtPrice(r.target2, r.asset_class)}</div></div>
    </div>
    <div class="level-box" style="margin-bottom:16px"><div class="l-label">Exit conditions</div><div style="font-size:12.5px;margin-top:4px">${r.exit_condition}</div></div>
    <div class="level-box" style="margin-bottom:16px"><div class="l-label">Risk level</div><div class="l-val">${r.risk_level}</div></div>

    <div style="display:flex;gap:10px;margin-bottom:20px">
      <button class="btn" onclick='openPaperTradeFromModal(${JSON.stringify(r).replace(/'/g, "&apos;")})'>Open paper trade</button>
      <button class="btn secondary" onclick="closeModal()">Close</button>
    </div>

    <div class="panel-head"><h3>Recent headlines</h3></div>
    ${news}
  `;
}

function drawSparkline(r) {
  const ctx = document.getElementById("spark-chart");
  if (!ctx || !r.history) return;
  new Chart(ctx, {
    type: "line",
    data: {
      labels: r.history.map(h => h.date),
      datasets: [{
        data: r.history.map(h => h.close),
        borderColor: badgeColor(r.direction),
        backgroundColor: "transparent",
        borderWidth: 2, pointRadius: 0, tension: 0.15,
      }],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { x: { display: false }, y: { display: false } },
    },
  });
}

async function openPaperTradeFromModal(r) {
  try {
    await api("/api/paper-trades/open", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ticker: r.ticker, name: r.name, direction: r.direction,
        entry_price: r.price, stop_loss: r.stop_loss, target1: r.target1, target2: r.target2,
      }),
    });
    toast(`Paper trade opened: ${r.ticker}`);
    closeModal();
  } catch (e) {
    toast(`Couldn't open trade: ${e.message}`);
  }
}

// ---------------------------------------------------------------------------
// Paper trading tab
// ---------------------------------------------------------------------------

async function loadPaperTrading() {
  try {
    const { trades, analytics } = await api("/api/paper-trades");
    renderPaperStats(analytics);
    const open = trades.filter(t => t.status === "open");
    const closed = trades.filter(t => t.status === "closed").reverse();

    document.getElementById("paper-open").innerHTML = open.length ? open.map(t => `
      <div class="watchlist-row">
        <div><strong>${t.ticker}</strong> <span style="color:var(--text-dim);font-size:11.5px">${t.direction} @ $${t.entry_price.toFixed(2)} · opened ${t.opened_at.slice(0, 10)}</span></div>
        <button class="btn small" id="close-btn-${t.id}" onclick="closeTrade('${t.id}', '${t.ticker}')">Close at current price</button>
      </div>`).join("") : `<div class="empty-state">No open positions. Open one from any signal's detail view.</div>`;

    document.getElementById("paper-closed").innerHTML = closed.length ? closed.map(t => `
      <div class="watchlist-row">
        <div><strong>${t.ticker}</strong> <span style="color:var(--text-dim);font-size:11.5px">${t.direction} @ $${t.entry_price.toFixed(2)} → $${t.exit_price.toFixed(2)}</span></div>
        <span class="change ${t.pnl_pct >= 0 ? "up" : "down"}">${fmtPct(t.pnl_pct)}</span>
      </div>`).join("") : `<div class="empty-state">No closed trades yet.</div>`;
  } catch (e) {
    document.getElementById("paper-open").innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}

function renderPaperStats(a) {
  const pnlUp = a.total_pnl_pct >= 0;
  document.getElementById("paper-stats").innerHTML =
    statBox("◧", "var(--accent)", a.open_trades, "Open") +
    statBox("✓", "var(--green)", a.win_rate !== null ? a.win_rate + "%" : "—", "Win rate") +
    statBox(pnlUp ? "▲" : "▼", pnlUp ? "var(--green)" : "var(--red)", fmtPct(a.total_pnl_pct), "Total P/L") +
    statBox("▦", "var(--gray)", a.closed_trades, "Closed trades");
}

async function closeTrade(id, ticker) {
  // Fetches a real, live current price for the ticker and closes the
  // paper trade with it — no manual guessing, matching the button's label.
  const btn = document.getElementById(`close-btn-${id}`);
  const originalLabel = btn ? btn.textContent : null;
  if (btn) { btn.disabled = true; btn.textContent = "Fetching price…"; }
  try {
    const { price } = await api(`/api/quote/${ticker}`);
    await api(`/api/paper-trades/${id}/close`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ exit_price: price }),
    });
    toast(`Closed ${ticker} at $${price.toFixed(2)}`);
    loadPaperTrading();
  } catch (e) {
    toast(e.message);
    if (btn) { btn.disabled = false; btn.textContent = originalLabel; }
  }
}

// ---------------------------------------------------------------------------
// Analytics tab
// ---------------------------------------------------------------------------

let equityChart = null;

async function loadAnalytics() {
  try {
    const a = await api("/api/paper-trades/analytics");
    document.getElementById("analytics-stats").innerHTML =
      statBox("▦", "var(--accent)", a.total_trades, "Total trades") +
      statBox("✓", "var(--green)", a.win_rate !== null ? a.win_rate + "%" : "—", "Win rate") +
      statBox("▲", "var(--green)", a.avg_win_pct !== null ? fmtPct(a.avg_win_pct) : "—", "Avg win") +
      statBox("▼", "var(--red)", a.avg_loss_pct !== null ? fmtPct(a.avg_loss_pct) : "—", "Avg loss");

    const ctx = document.getElementById("equity-chart");
    if (equityChart) equityChart.destroy();
    if (window.Chart && a.equity_curve.length) {
      equityChart = new Chart(ctx, {
        type: "line",
        data: {
          labels: a.equity_curve.map(p => p.date),
          datasets: [{
            label: "Cumulative P/L %", data: a.equity_curve.map(p => p.cumulative_pnl_pct),
            borderColor: "#4f6df5", backgroundColor: "rgba(79,109,245,0.1)", fill: true, tension: 0.2,
          }],
        },
        options: {
          plugins: { legend: { display: false } },
          scales: {
            y: { grid: { color: getComputedStyle(document.documentElement).getPropertyValue("--border") }, ticks: { color: getComputedStyle(document.documentElement).getPropertyValue("--text-dim") } },
            x: { grid: { display: false }, ticks: { color: getComputedStyle(document.documentElement).getPropertyValue("--text-dim") } },
          },
        },
      });
    }
  } catch (e) {
    toast(e.message);
  }
}

// ---------------------------------------------------------------------------
// Alerts
// ---------------------------------------------------------------------------

async function openAlerts() {
  document.getElementById("alerts-modal").classList.add("active");
  try {
    const { alerts } = await api("/api/alerts");
    document.getElementById("alerts-body").innerHTML = alerts.length ? alerts.map(a => `
      <div class="alert-item">
        <div class="alert-dot"></div>
        <div><div>${a.message}</div><div class="alert-time">${a.created_at.replace("T", " ").slice(0, 16)}</div></div>
      </div>`).join("") : `<div class="empty-state">No alerts yet. They'll appear here when a watchlist signal changes direction.</div>`;
  } catch (e) {
    document.getElementById("alerts-body").innerHTML = `<div class="empty-state">${e.message}</div>`;
  }
}
function closeAlertsModal() { document.getElementById("alerts-modal").classList.remove("active"); }

async function pollAlerts() {
  try {
    const { alerts } = await api("/api/alerts");
    const badge = document.getElementById("alert-badge");
    if (alerts.length > state.alertsSeen) {
      const newOnes = alerts.length - state.alertsSeen;
      badge.style.display = "block";
      badge.textContent = newOnes > 9 ? "9+" : newOnes;
      if (state.alertsSeen > 0 && "Notification" in window && Notification.permission === "granted") {
        new Notification("AI Trading Assistant", { body: alerts[0].message });
      }
    }
  } catch (e) { /* silent — polling shouldn't spam errors */ }
}

if ("Notification" in window && Notification.permission === "default") {
  Notification.requestPermission();
}

// ---------------------------------------------------------------------------
// Theme (light / dark)
// ---------------------------------------------------------------------------

function applyThemeIcon() {
  const isLight = document.documentElement.getAttribute("data-theme") === "light";
  const btn = document.getElementById("theme-toggle-btn");
  if (btn) btn.textContent = isLight ? "☀" : "🌙";
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
  const next = current === "light" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("theme", next);
  applyThemeIcon();
  // Re-render any open charts so their gridline/tick colors match the new theme.
  if (document.getElementById("tab-analytics").classList.contains("active")) loadAnalytics();
  if (document.getElementById("tab-dashboard").classList.contains("active") && state.watchlist) loadDashboard();
}

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------

document.getElementById("signal-modal").addEventListener("click", e => { if (e.target.id === "signal-modal") closeModal(); });
document.getElementById("alerts-modal").addEventListener("click", e => { if (e.target.id === "alerts-modal") closeAlertsModal(); });

applyThemeIcon();
// Sets the topbar title/subtitle for the initially-active tab (Dashboard) —
// without this, the "Loading…" placeholder baked into the HTML never gets
// replaced with the real subtitle text.
const [initTitle, initSub] = TAB_TITLES.dashboard;
document.getElementById("topbar-title").textContent = initTitle;
document.getElementById("topbar-sub").textContent = initSub;
loadDashboard();
setInterval(pollAlerts, 30000);
pollAlerts();
