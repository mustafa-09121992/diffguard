"""Self-contained dark-mode HTML report generator for diffguard migration verification."""

from __future__ import annotations

import html
import json

from .invariants import InvariantResult
from .profiler import TableDiff


def render_html_report(diffs: list[TableDiff], invariants: list[InvariantResult]) -> str:
    total_anomalies = sum(len(d.anomalies) for d in diffs)
    failed_invs = sum(1 for i in invariants if not i.passed)
    overall_pass = (total_anomalies == 0 and failed_invs == 0)

    table_rows = []
    for d in diffs:
        if not d.anomalies:
            table_rows.append(
                f"<tr><td><code>{html.escape(d.table)}</code></td>"
                f"<td>{d.rows_before} &rarr; {d.rows_after}</td>"
                f"<td><span class='badge pass'>PASS</span></td>"
                f"<td style='color:#8b9bb4'>All {d.columns_checked} columns healthy</td></tr>"
            )
        else:
            for a in d.anomalies:
                cls = "crit" if a.severity == "CRITICAL" else "warn"
                table_rows.append(
                    f"<tr><td><code>{html.escape(d.table)}.{html.escape(a.column)}</code></td>"
                    f"<td>{d.rows_before} &rarr; {d.rows_after}</td>"
                    f"<td><span class='badge {cls}'>{html.escape(a.severity)}</span></td>"
                    f"<td><strong>{html.escape(a.kind)}</strong>: {html.escape(a.message)}</td></tr>"
                )

    inv_cards = []
    for inv in invariants:
        cls = "pass" if inv.passed else "crit"
        status = "PASS (0 violations)" if inv.passed else f"FAIL ({inv.violations} violation(s))"
        samples = (
            f"<pre>{html.escape(json.dumps(inv.sample_violations, indent=2))}</pre>"
            if inv.sample_violations
            else ""
        )
        inv_cards.append(
            f"<div class='inv-card'>"
            f"<div class='inv-head'><strong>{html.escape(inv.invariant)}</strong>"
            f"<span class='badge {cls}'>{status}</span></div>"
            f"<pre class='sql'>{html.escape(inv.sql)}</pre>{samples}</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>diffguard — Migration Verification Report</title>
<style>
  :root {{
    --bg:#0b0f17; --surface:#121826; --border:#243047; --text:#e6edf3; --muted:#8b9bb4;
    --green:#3fb950; --amber:#e3b341; --red:#f85149; --cyan:#38bdf8;
    --mono:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;
    --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:var(--sans); background:var(--bg); color:var(--text); padding:24px 20px 44px; }}
  .wrap {{ max-width:980px; margin:0 auto; display:flex; flex-direction:column; gap:18px; }}
  .hero {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px 20px; }}
  .hero h1 {{ font-size:19px; }}
  .hero p {{ font-size:12.5px; color:var(--muted); margin-top:3px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; }}
  .kpi {{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:14px; }}
  .kpi .lbl {{ font-size:11px; text-transform:uppercase; color:var(--muted); letter-spacing:.05em; }}
  .kpi .val {{ font-size:24px; font-weight:700; font-family:var(--mono); margin-top:4px; }}
  .card {{ background:var(--surface); border:1px solid var(--border); border-radius:10px; padding:16px; }}
  .card h2 {{ font-size:12px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin-bottom:12px; }}
  table {{ width:100%; border-collapse:collapse; font-size:12.5px; }}
  th {{ text-align:left; color:var(--muted); font-size:11px; padding:8px; border-bottom:1px solid var(--border); }}
  td {{ padding:9px 8px; border-bottom:1px solid #1b2436; vertical-align:top; }}
  code {{ font-family:var(--mono); color:var(--cyan); }}
  .badge {{ font-family:var(--mono); font-size:10.5px; font-weight:700; padding:2px 8px; border-radius:999px; }}
  .badge.pass {{ background:rgba(63,185,80,.16); color:var(--green); }}
  .badge.warn {{ background:rgba(227,179,65,.18); color:var(--amber); }}
  .badge.crit {{ background:rgba(248,81,73,.18); color:var(--red); }}
  .inv-card {{ background:#0d1320; border:1px solid var(--border); border-radius:8px; padding:12px; margin-bottom:10px; }}
  .inv-head {{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; margin-bottom:8px; font-size:13px; }}
  pre {{ background:#090d16; border:1px solid #1d273b; border-radius:6px; padding:9px; font-family:var(--mono); font-size:11.5px; overflow-x:auto; color:#d2deec; margin-top:6px; }}
  pre.sql {{ color:#93c5fd; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>diffguard — Migration Verification Report</h1>
      <p>Statistical Column Profiling &amp; Natural-Language-to-SQL Invariant Verification</p>
    </div>
    <span class="badge {'pass' if overall_pass else 'crit'}">{'MIGRATION SAFE' if overall_pass else 'ANOMALIES DETECTED'}</span>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="lbl">Tables Diffed</div><div class="val">{len(diffs)}</div></div>
    <div class="kpi"><div class="lbl">Silent Anomalies</div><div class="val" style="color:{'var(--green)' if total_anomalies==0 else 'var(--red)'}">{total_anomalies}</div></div>
    <div class="kpi"><div class="lbl">SQL Invariants</div><div class="val">{len(invariants)}</div></div>
    <div class="kpi"><div class="lbl">Invariant Failures</div><div class="val" style="color:{'var(--green)' if failed_invs==0 else 'var(--red)'}">{failed_invs}</div></div>
  </div>

  <div class="card">
    <h2>Statistical Column &amp; Schema Diff</h2>
    <table>
      <thead><tr><th>Target</th><th>Rows</th><th>Severity</th><th>Finding</th></tr></thead>
      <tbody>{''.join(table_rows)}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>Natural-Language-to-SQL Invariants</h2>
    {''.join(inv_cards) or '<p style="color:var(--muted);font-size:13px;">No invariants specified.</p>'}
  </div>
</div>
</body>
</html>
"""
