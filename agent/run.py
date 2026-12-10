#!/usr/bin/env python3
"""Scout agent loop: scan -> enrich -> score -> rank -> memo + brief.

Usage:
  python -m agent.run --once            one scan now
  python -m agent.run --once --limit 10 scan 10 pools
  python -m agent.run --loop --interval 3600   scan every hour

Outputs (data/outputs/):
  scout_run_<stamp>.json   full ranked run (audit trail)
  brief_<stamp>.md         daily brief
  memo_<mint>.md           one memo per SHORTLIST + WATCH token
  dashboard.json           latest run, consumed by app/dashboard.py
  dashboard.html           static dashboard (rebuilt each run)

Env: COINGECKO_API_KEY (optional; free Analyst key from the hackathon
form). Without it the agent runs keyless — see README for the difference.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.coingecko import CoinGecko, CoinGeckoError  # noqa: E402
from agent.memo import brief_markdown, memo_markdown  # noqa: E402
from agent.scout import _parse_pool, rank_pools, score_pool  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "data", "outputs")


def run_once(client, limit=25):
    """One full scan. Returns (ranked, sol, failures)."""
    failures = []
    pools = []
    try:
        pools = client.new_pools(page=1)
    except CoinGeckoError as e:
        failures.append(f"new_pools failed: {e}")
    parsed = [_parse_pool(p) for p in pools[:limit]]

    sol = {}
    try:
        sol = client.sol_market()
    except CoinGeckoError as e:
        failures.append(f"SOL market failed: {e}")

    ranked = []
    for p in parsed:
        info = None
        holders = None
        if client.has_key and p.get("base_mint"):
            try:
                info = client.token_info(p["base_mint"])
            except CoinGeckoError as e:
                failures.append(f"token_info {p['base_mint'][:8]} failed: {e}")
            try:
                holders = client.top_holders(p["base_mint"])
            except CoinGeckoError:
                pass  # holder data is a bonus signal, not fatal
        score, verdict, signals = score_pool(p, info, holders)
        ranked.append({**p, "risk_score": score, "verdict": verdict,
                       "signals": signals,
                       "key_signals": bool(info)})
    order = {"SHORTLIST": 0, "WATCH": 1, "AVOID": 2}
    ranked.sort(key=lambda r: (order[r["verdict"]], r["risk_score"]))
    return ranked, sol, failures


def write_outputs(ranked, sol, failures, client):
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    key_mode = client.has_key

    run = {
        "stamp": stamp,
        "mode": "analyst-key" if key_mode else "keyless",
        "api_calls": client.calls,
        "failures": failures,
        "sol": {"price": sol.get("current_price"),
                "chg24": sol.get("price_change_percentage_24h")},
        "results": [
            {k: v for k, v in r.items()} for r in ranked
        ],
    }
    with open(os.path.join(OUT_DIR, f"scout_run_{stamp}.json"), "w") as fh:
        json.dump(run, fh, indent=2, default=str)

    brief = brief_markdown(ranked, sol, key_mode, stamp)
    with open(os.path.join(OUT_DIR, f"brief_{stamp}.md"), "w") as fh:
        fh.write(brief)

    memos = 0
    for r in ranked:
        if r["verdict"] in ("SHORTLIST", "WATCH"):
            mint = (r.get("base_mint") or "unknown")[:12]
            with open(os.path.join(OUT_DIR, f"memo_{mint}.md"), "w") as fh:
                fh.write(memo_markdown(r, sol, key_mode))
            memos += 1

    dash = {
        "stamp": stamp,
        "mode": run["mode"],
        "sol": run["sol"],
        "counts": {
            "scanned": len(ranked),
            "shortlist": sum(1 for r in ranked if r["verdict"] == "SHORTLIST"),
            "watch": sum(1 for r in ranked if r["verdict"] == "WATCH"),
            "avoid": sum(1 for r in ranked if r["verdict"] == "AVOID"),
        },
        "tokens": [
            {
                "name": r.get("name"),
                "pool_address": r.get("pool_address"),
                "base_mint": r.get("base_mint"),
                "verdict": r["verdict"],
                "risk_score": r["risk_score"],
                "fdv_usd": r.get("fdv_usd"),
                "reserve_usd": r.get("reserve_usd"),
                "volume_24h": r.get("volume_24h"),
                "chg_24h": r.get("chg_24h"),
                "age_h": r.get("age_h"),
                "created_at": r.get("created_at"),
            }
            for r in ranked
        ],
        "failures": failures,
    }
    with open(os.path.join(OUT_DIR, "dashboard.json"), "w") as fh:
        json.dump(dash, fh, indent=2, default=str)

    # Static dashboard HTML.
    sys.path.insert(0, os.path.join(BASE_DIR, "app"))
    try:
        from dashboard import build_dashboard

        build_dashboard(dash, os.path.join(OUT_DIR, "dashboard.html"))
    except Exception as e:
        failures.append(f"dashboard build failed: {e}")

    return stamp, memos


def _load_dotenv():
    """Load COINGECKO_API_KEY from the project .env (stdlib only).

    The agent reads the key from the process env; without this, a key
    saved in .env is silently ignored and every run stays keyless.
    Existing env vars win over .env values.
    """
    dotenv = os.path.join(BASE_DIR, ".env")
    try:
        with open(dotenv) as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip("\"'")
                if key and value and key not in os.environ:
                    os.environ[key] = value
    except FileNotFoundError:
        pass


def main():
    ap = argparse.ArgumentParser(description="Solana Long-Tail Scout agent")
    ap.add_argument("--once", action="store_true", help="run one scan now")
    ap.add_argument("--loop", action="store_true", help="scan repeatedly")
    ap.add_argument("--interval", type=int, default=3600, help="loop seconds")
    ap.add_argument("--limit", type=int, default=25, help="pools per scan")
    ap.add_argument("--keyless", action="store_true",
                    help="ignore .env key, use the public API "
                         "(needed where pro-api.coingecko.com is blocked)")
    args = ap.parse_args()

    if not args.keyless:
        _load_dotenv()
    client = CoinGecko()
    print(f"Scout starting — mode: {'Analyst key' if client.has_key else 'keyless'}")

    def one():
        ranked, sol, failures = run_once(client, args.limit)
        stamp, memos = write_outputs(ranked, sol, failures, client)
        counts = {v: sum(1 for r in ranked if r["verdict"] == v)
                  for v in ("SHORTLIST", "WATCH", "AVOID")}
        print(f"[{stamp}] scanned {len(ranked)} pools: {counts} | "
              f"memos: {memos} | API calls: {client.calls}")
        for f in failures:
            print(f"  FAIL: {f}")
        return ranked

    if args.loop:
        while True:
            one()
            print(f"sleeping {args.interval}s ...")
            time.sleep(args.interval)
    else:
        one()
    return 0


if __name__ == "__main__":
    sys.exit(main())
