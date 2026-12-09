#!/usr/bin/env python3
"""Memo + brief writers. Every number cites the endpoint it came from.

No invented data: if a value is missing, the memo says so.
Scores are computed by the Scout rubric — not CoinGecko fields.
Not financial advice.
"""

from datetime import datetime, timezone

ATTRIBUTION = "Data: CoinGecko API (api.coingecko.com)."


def _fmt_usd(v):
    if v is None:
        return "unknown"
    if v < 0.01:
        return f"${v:.6f}"
    if v < 1:
        return f"${v:.4f}"
    return f"${v:,.2f}"


def _fmt_pct(v):
    return "unknown" if v is None else f"{v:+.1f}%"


def memo_markdown(rec, sol=None, key_mode=False):
    """One grounded due-diligence memo for a scored pool record."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = []
    lines.append(f"# Scout memo — {rec.get('name') or 'unknown token'}")
    lines.append("")
    lines.append(f"**Verdict: {rec['verdict']}** · Risk score **{rec['risk_score']}/100** "
                 f"(higher = riskier; our rubric, not a CoinGecko field)")
    lines.append("")
    lines.append(f"- Pool: `{rec.get('pool_address')}` ([GeckoTerminal]"
                 f"(https://www.geckoterminal.com/solana/pools/{rec.get('pool_address')}))")
    lines.append(f"- Base mint: `{rec.get('base_mint')}`")
    lines.append(f"- Pool created: {rec.get('created_at') or 'unknown'} "
                 f"({rec.get('age_h'):.1f}h ago)" if rec.get("age_h") is not None
                 else "- Pool created: unknown")
    lines.append(f"- Price: {_fmt_usd(rec.get('price_usd'))} · "
                 f"FDV: {_fmt_usd(rec.get('fdv_usd'))} · "
                 f"Liquidity: {_fmt_usd(rec.get('reserve_usd'))}")
    lines.append(f"- 24h: price {_fmt_pct(rec.get('chg_24h'))} · "
                 f"volume {_fmt_usd(rec.get('volume_24h'))}")
    if sol:
        lines.append(f"- SOL context: {_fmt_usd(sol.get('current_price'))} "
                     f"({_fmt_pct(sol.get('price_change_percentage_24h'))} 24h)")
    lines.append("")
    lines.append("## Risk signals (audit trail)")
    lines.append("")
    lines.append("| Signal | Value | Points | Source |")
    lines.append("|---|---|---|---|")
    for label, value, pts, src in rec["signals"]:
        lines.append(f"| {label} | {value} | +{pts} | {src} |")
    lines.append("")
    if not key_mode:
        lines.append("> Keyless mode: mint/freeze authority, GT Score and holder "
                     "concentration need the free Analyst API key — see README. "
                     "Those signals were NOT checked for this memo.")
        lines.append("")
    lines.append("## What this means")
    lines.append("")
    if rec["verdict"] == "SHORTLIST":
        lines.append("Passed the risk screen on the signals above. Still DYOR: a "
                     "low risk score is not a buy signal, and new pools can rug.")
    elif rec["verdict"] == "WATCH":
        lines.append("Mixed signals. Worth monitoring — re-check liquidity, "
                     "volume and holder data before any decision.")
    else:
        lines.append("Fails the risk screen on the signals above. The Scout "
                     "recommends skipping this pool.")
    lines.append("")
    lines.append(f"_Generated {now}. {ATTRIBUTION} "
                 "Risk scores are computed by the Scout rubric. Not financial advice._")
    return "\n".join(lines)


def brief_markdown(ranked, sol=None, key_mode=False, run_stamp=""):
    """Daily brief: ranked shortlist + counts."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    short = [r for r in ranked if r["verdict"] == "SHORTLIST"]
    watch = [r for r in ranked if r["verdict"] == "WATCH"]
    avoid = [r for r in ranked if r["verdict"] == "AVOID"]
    lines = []
    lines.append(f"# Solana Long-Tail Scout — brief {run_stamp or now}")
    lines.append("")
    if sol:
        lines.append(f"SOL: {_fmt_usd(sol.get('current_price'))} "
                     f"({_fmt_pct(sol.get('price_change_percentage_24h'))} 24h). ")
    lines.append(f"Scanned {len(ranked)} new Solana pools: "
                 f"{len(short)} shortlisted, {len(watch)} watch, {len(avoid)} avoid. "
                 f"Mode: {'Analyst key' if key_mode else 'keyless (public API)'}")
    lines.append("")
    lines.append("## Shortlist")
    lines.append("")
    if short:
        lines.append("| Token / pool | Risk | FDV | Liquidity | 24h | Age |")
        lines.append("|---|---|---|---|---|---|")
        for r in short:
            lines.append(
                f"| {r.get('name')} | {r['risk_score']} | {_fmt_usd(r.get('fdv_usd'))} | "
                f"{_fmt_usd(r.get('reserve_usd'))} | {_fmt_pct(r.get('chg_24h'))} | "
                f"{r.get('age_h'):.1f}h |" if r.get("age_h") is not None else
                f"| {r.get('name')} | {r['risk_score']} | {_fmt_usd(r.get('fdv_usd'))} | "
                f"{_fmt_usd(r.get('reserve_usd'))} | {_fmt_pct(r.get('chg_24h'))} | ? |"
            )
    else:
        lines.append("No pool passed the risk screen this run.")
    lines.append("")
    lines.append("## Watch")
    lines.append("")
    for r in watch[:10]:
        lines.append(f"- {r.get('name')} — risk {r['risk_score']}, "
                     f"FDV {_fmt_usd(r.get('fdv_usd'))}, "
                     f"liquidity {_fmt_usd(r.get('reserve_usd'))}")
    if not watch:
        lines.append("None.")
    lines.append("")
    lines.append(f"_Generated {now}. {ATTRIBUTION} "
                 "Risk scores are computed by the Scout rubric. Not financial advice._")
    return "\n".join(lines)
