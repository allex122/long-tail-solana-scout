#!/usr/bin/env python3
"""Static dashboard builder — renders dashboard.json as one HTML file.

No JS framework, no external requests. Data: CoinGecko API.
"""

import html
import json


def _usd(v):
    if v is None:
        return "—"
    if v < 0.01:
        return f"${v:.6f}"
    if v < 1:
        return f"${v:.4f}"
    return f"${v:,.0f}"


def _pct(v):
    return "—" if v is None else f"{v:+.1f}%"


def _age(v):
    return "—" if v is None else f"{v:.1f}h"


VERDICT_COLOR = {"SHORTLIST": "#15803d", "WATCH": "#b45309", "AVOID": "#b91c1c"}


def build_dashboard(dash, out_path):
    toks = dash.get("tokens", [])
    counts = dash.get("counts", {})
    sol = dash.get("sol", {})
    rows = []
    for t in toks:
        color = VERDICT_COLOR.get(t["verdict"], "#555")
        addr = html.escape(t.get("pool_address") or "")
        rows.append(
            "<tr>"
            f"<td><b>{html.escape(t.get('name') or '?')}</b><br>"
            f"<small><a href='https://www.geckoterminal.com/solana/pools/{addr}' "
            f"target='_blank' rel='noopener'>{addr[:10]}…</a></small></td>"
            f"<td style='color:{color}'><b>{t['verdict']}</b> ({t['risk_score']})</td>"
            f"<td>{_usd(t.get('fdv_usd'))}</td>"
            f"<td>{_usd(t.get('reserve_usd'))}</td>"
            f"<td>{_usd(t.get('volume_24h'))}</td>"
            f"<td>{_pct(t.get('chg_24h'))}</td>"
            f"<td>{_age(t.get('age_h'))}</td>"
            "</tr>"
        )
    body = "\n".join(rows) if rows else "<tr><td colspan='7'>No pools this run.</td></tr>"
    stamp = html.escape(str(dash.get("stamp", "")))
    mode = html.escape(str(dash.get("mode", "")))
    sol_txt = (
        f"SOL {_usd(sol.get('price'))} ({_pct(sol.get('chg24'))} 24h)"
        if sol.get("price") else "SOL price unavailable"
    )
    fails = dash.get("failures") or []
    fail_html = (
        "<p><b>Source failures this run:</b> " + html.escape("; ".join(fails)) + "</p>"
        if fails else ""
    )
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Solana Long-Tail Scout — {stamp}</title>
<style>
body{{font-family:system-ui,Arial,sans-serif;max-width:980px;margin:32px auto;padding:0 16px;color:#111}}
h1{{font-size:22px}} table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{border:1px solid #ddd;padding:8px;text-align:left}} th{{background:#f4f4f4}}
small{{color:#666}} .meta{{color:#555}} .foot{{color:#888;font-size:12px;margin-top:16px}}
</style></head><body>
<h1>🔭 Solana Long-Tail Scout</h1>
<p class="meta">Autonomous agent: watches newly created Solana pools, risk-scores each
token on live CoinGecko data, and publishes a ranked shortlist with a grounded memo per token.</p>
<p class="meta">Run {stamp} · mode: {mode} · {sol_txt}</p>
<p><b>Scanned {counts.get('scanned', 0)}</b> new pools:
<b style="color:#15803d">{counts.get('shortlist', 0)} shortlisted</b> ·
<b style="color:#b45309">{counts.get('watch', 0)} watch</b> ·
<b style="color:#b91c1c">{counts.get('avoid', 0)} avoid</b></p>
{fail_html}
<table><tr><th>Token / pool</th><th>Verdict (risk)</th><th>FDV</th><th>Liquidity</th>
<th>Vol 24h</th><th>24h</th><th>Age</th></tr>
{body}</table>
<p class="foot">Data: CoinGecko API. Risk scores are computed by the Scout rubric —
they are not CoinGecko fields. Not financial advice. Never invest on a memo alone.</p>
</body></html>"""
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    return out_path


if __name__ == "__main__":
    import sys

    with open(sys.argv[1], encoding="utf-8") as fh:
        build_dashboard(json.load(fh), sys.argv[2])
    print(f"wrote {sys.argv[2]}")
