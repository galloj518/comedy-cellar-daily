from __future__ import annotations

import json
from pathlib import Path

from ticketresell.models import PortfolioPosition, RankedEvent


def write_html_dashboard(
    path: Path,
    *,
    events: list[RankedEvent],
    portfolio: list[PortfolioPosition],
    bankroll: float,
) -> None:
    metrics = build_metrics(events, portfolio, bankroll)
    payload = {
        "events": [event.to_dict() for event in events],
        "portfolio": [position.to_dict() for position in portfolio],
        "metrics": metrics,
    }

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TicketResell Dashboard</title>
  <style>
    :root {{
      --bg: #0a0f1d;
      --panel: #11182a;
      --panel-2: #18233b;
      --text: #eef4ff;
      --muted: #aab8d4;
      --accent: #74f2ce;
      --accent-2: #ffd166;
      --danger: #ff8f8f;
      --border: rgba(255,255,255,0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      color: var(--text);
      background: linear-gradient(180deg, #09101c 0%, #0d1423 100%);
    }}
    .shell {{ width: min(1320px, calc(100% - 24px)); margin: 0 auto; padding: 24px 0 40px; }}
    .hero, .panel {{ background: var(--panel); border: 1px solid var(--border); border-radius: 24px; }}
    .hero {{ padding: 24px; display: grid; gap: 20px; }}
    .eyebrow {{ color: var(--accent-2); text-transform: uppercase; letter-spacing: 0.12em; font-size: 12px; margin: 0 0 10px; }}
    h1, h2, h3, p {{ margin: 0; }}
    h1 {{ font-size: clamp(2.2rem, 5vw, 4rem); }}
    .sub {{ color: var(--muted); margin-top: 10px; max-width: 70ch; line-height: 1.6; }}
    .stats {{ display: grid; gap: 14px; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
    .stat {{ padding: 16px; background: var(--panel-2); border: 1px solid var(--border); border-radius: 18px; }}
    .label {{ color: var(--accent-2); text-transform: uppercase; letter-spacing: 0.1em; font-size: 11px; }}
    .value {{ display: block; margin-top: 8px; font-size: 1.6rem; }}
    .grid {{ display: grid; gap: 18px; grid-template-columns: 1.6fr 1fr; margin-top: 22px; }}
    .panel {{ padding: 20px; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
    th, td {{ text-align: left; padding: 12px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
    th {{ color: var(--accent-2); font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; }}
    td {{ color: var(--muted); }}
    .strong {{ color: var(--text); font-weight: 700; }}
    .pill {{ display: inline-block; padding: 6px 9px; border-radius: 999px; background: rgba(116,242,206,0.12); color: var(--text); font-size: 12px; margin: 2px 6px 2px 0; }}
    .pill-risk {{ background: rgba(255,143,143,0.16); }}
    .breakdown {{ display: grid; gap: 10px; margin-top: 16px; }}
    .bar-row {{ display: grid; gap: 6px; }}
    .bar {{ height: 10px; border-radius: 999px; background: rgba(255,255,255,0.06); overflow: hidden; }}
    .bar > span {{ display: block; height: 100%; background: linear-gradient(90deg, var(--accent), #8cb7ff); }}
    @media (max-width: 980px) {{
      .stats, .grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <section class="hero">
      <div>
        <p class="eyebrow">Operator Console</p>
        <h1>TicketResell Dashboard</h1>
        <p class="sub">This dashboard turns the model into a decision surface: verified presales, buy thresholds, listing guidance, scenario pricing, and bankroll-aware portfolio allocation.</p>
      </div>
      <div class="stats">
        <article class="stat"><span class="label">Tracked events</span><strong class="value">{metrics["event_count"]}</strong></article>
        <article class="stat"><span class="label">Avg conviction</span><strong class="value">{metrics["avg_conviction"]}</strong></article>
        <article class="stat"><span class="label">Portfolio capital</span><strong class="value">${metrics["portfolio_capital"]}</strong></article>
        <article class="stat"><span class="label">Expected revenue</span><strong class="value">${metrics["portfolio_revenue"]}</strong></article>
      </div>
    </section>

    <section class="grid">
      <article class="panel">
        <p class="eyebrow">Top Opportunities</p>
        <h2>Ranked watchlist</h2>
        <table id="events-table">
          <thead>
            <tr>
              <th>Event</th>
              <th>Pricing</th>
              <th>Decision</th>
              <th>Scores</th>
              <th>Scenario</th>
              <th>Risk</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </article>

      <aside class="panel">
        <p class="eyebrow">Bankroll Plan</p>
        <h2>Suggested portfolio</h2>
        <p class="sub">Bankroll: ${bankroll:.0f}. Uses conviction, confidence, margin, and risk to suggest position sizes.</p>
        <table id="portfolio-table">
          <thead>
            <tr>
              <th>Position</th>
              <th>Capital</th>
              <th>Revenue</th>
              <th>Profit</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
        <div class="breakdown" id="breakdown-panel"></div>
      </aside>
    </section>
  </div>
  <script>
    const data = {json.dumps(payload)};
    const eventBody = document.querySelector("#events-table tbody");
    const portfolioBody = document.querySelector("#portfolio-table tbody");
    const breakdownPanel = document.querySelector("#breakdown-panel");

    for (const event of data.events) {{
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>
          <div class="strong">${{event.artist}}</div>
          <div>${{event.venue}}</div>
          <div>${{event.event_date}}</div>
        </td>
        <td>
          <div>Face $${{Math.round(event.face_value)}}</div>
          <div>Current $${{Math.round(event.current_market_price)}}</div>
          <div class="strong">Predicted $${{Math.round(event.predicted_market_price)}}</div>
        </td>
        <td>
          <div>Max buy <span class="strong">$${{Math.round(event.max_buy_price)}}</span></div>
          <div>Target buy <span class="strong">$${{Math.round(event.target_buy_price)}}</span></div>
          <div>List <span class="strong">$${{Math.round(event.recommended_listing_price)}}</span></div>
        </td>
        <td>
          <div>Conviction <span class="strong">${{event.conviction_score}}</span></div>
          <div>Confidence <span class="strong">${{event.confidence_band}}</span></div>
          <div>Sell-through <span class="strong">${{Math.round(event.sale_probability * 100)}}%</span></div>
        </td>
        <td>
          <div>Quick $${{Math.round(event.quick_sale_listing_price)}}</div>
          <div>Base $${{Math.round(event.base_market_price)}}</div>
          <div>Bull $${{Math.round(event.bull_market_price)}}</div>
        </td>
        <td>${{renderRisks(event.risk_flags)}}</td>
      `;
      row.addEventListener("click", () => renderBreakdown(event));
      eventBody.append(row);
    }}

    for (const position of data.portfolio) {{
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>
          <div class="strong">${{position.artist}}</div>
          <div>${{position.tickets}} ticket(s) | ${{position.confidence_band}}</div>
        </td>
        <td>${{money(position.capital_committed)}}</td>
        <td>${{money(position.expected_revenue)}}</td>
        <td>${{money(position.expected_profit)}}</td>
      `;
      portfolioBody.append(row);
    }}

    if (data.events.length > 0) {{
      renderBreakdown(data.events[0]);
    }}

    function renderBreakdown(event) {{
      const parts = Object.entries(event.score_breakdown)
        .sort((a, b) => b[1] - a[1])
        .map(([label, value]) => `
          <div class="bar-row">
            <div>${{label.replaceAll("_", " ")}} <span class="strong">${{Number(value).toFixed(1)}}</span></div>
            <div class="bar"><span style="width:${{Math.min(100, Math.round(value * 100 / 30))}}%"></span></div>
          </div>
        `)
        .join("");
      breakdownPanel.innerHTML = `
        <p class="eyebrow">Score Breakdown</p>
        <h3>${{event.artist}} at ${{event.venue}}</h3>
        <p class="sub">${{event.recommendation}} Buy under ${{Math.round(event.max_buy_price)}} and start listing near ${{Math.round(event.recommended_listing_price)}}.</p>
        ${{parts}}
      `;
    }}

    function renderRisks(flags) {{
      if (!flags || flags.length === 0) return '<span class="pill">None</span>';
      return flags.map((flag) => `<span class="pill pill-risk">${{flag}}</span>`).join("");
    }}

    function money(value) {{
      return new Intl.NumberFormat("en-US", {{
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 0
      }}).format(value);
    }}
  </script>
</body>
</html>"""

    path.write_text(html, encoding="utf-8")


def build_metrics(events: list[RankedEvent], portfolio: list[PortfolioPosition], bankroll: float) -> dict[str, float]:
    capital = round(sum(position.capital_committed for position in portfolio), 2)
    revenue = round(sum(position.expected_revenue for position in portfolio), 2)
    profit = round(sum(position.expected_profit for position in portfolio), 2)
    return {
        "event_count": len(events),
        "avg_conviction": round(sum(event.conviction_score for event in events) / len(events)) if events else 0,
        "portfolio_capital": round(capital, 2),
        "portfolio_revenue": round(revenue, 2),
        "portfolio_profit": round(profit, 2),
        "unused_bankroll": round(bankroll - capital, 2),
    }
