"""Self-contained HTML scorecard generator for EdgeTrafficSim App 2 (AB Benchmark CLI)."""

from __future__ import annotations

import html
from typing import Any, Dict


def render_html_scorecard(payload: Dict[str, Any]) -> str:
    """Render an accessible Light/Dark HTML scorecard summarizing A/B matrix sweeps."""
    rows_html = ""
    for r in payload.get("results", []):
        rows_html += (
            "<tr>"
            f"<td>{html.escape(str(r['profile']))}</td>"
            f"<td>{html.escape(str(r['signal_policy']))}</td>"
            f"<td>{html.escape(str(r['routing_mode']))}</td>"
            f"<td>{html.escape(str(r['incident_node']))}</td>"
            f"<td><strong>{r['throughput_veh']}</strong></td>"
            f"<td>{r['travel_time_s']} s</td>"
            f"<td>{r['wait_time_s']} s</td>"
            f"<td>{r['speed_mps']} m/s</td>"
            f"<td>{r['rerouted_total']}</td>"
            f"<td>{r['path_predictability_pct']}%</td>"
            "</tr>"
        )

    ab_cards = ""
    for ab in payload.get("ab_comparisons", []):
        ab_cards += (
            "<div class='card'>"
            f"<h3>{html.escape(str(ab['current_run_id']))} vs {html.escape(str(ab['baseline_run_id']))}</h3>"
            f"<p>Throughput Gain: <strong>{ab['throughput_delta']:+d} veh ({ab['throughput_pct']:+.1f}%)</strong> | "
            f"Wait Delay Change: <strong>{ab['wait_time_delta']:+.2f}s ({ab['wait_time_pct']:+.1f}%)</strong> | "
            f"CAV Reroutes: <strong>{ab['rerouted_cur']}</strong></p>"
            "</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>EdgeTrafficSim A/B Benchmark Scorecard</title>
  <style>
    :root {{ --bg:#f8fafc; --fg:#0f172a; --card:#ffffff; --border:#cbd5e1; --accent:#0369a1; }}
    @media (prefers-color-scheme: dark) {{
      :root {{ --bg:#0b1120; --fg:#f8fafc; --card:#131e32; --border:#1e293b; --accent:#38bdf8; }}
    }}
    body {{ font-family: system-ui, sans-serif; background: var(--bg); color: var(--fg); margin: 24px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 14px; margin-bottom: 14px; }}
    table {{ width: 100%; border-collapse: collapse; background: var(--card); }}
    th, td {{ border: 1px solid var(--border); padding: 8px 10px; text-align: left; font-size: 13px; }}
    th {{ color: var(--accent); }}
  </style>
</head>
<body>
  <h1>EdgeTrafficSim — Headless A/B Policy Benchmark Scorecard</h1>
  <p>Incident Node: <strong>{html.escape(str(payload.get('incident_node')))}</strong> | Seed: <strong>{payload.get('seed')}</strong></p>
  {ab_cards}
  <table>
    <thead>
      <tr>
        <th>Scenario</th><th>Signal Policy</th><th>Routing Mode</th><th>Incident</th>
        <th>Throughput</th><th>Travel Time</th><th>Wait Delay</th><th>Avg Speed</th>
        <th>CAV Reroutes</th><th>Predictability</th>
      </tr>
    </thead>
    <tbody>{rows_html}</tbody>
  </table>
</body>
</html>
"""
