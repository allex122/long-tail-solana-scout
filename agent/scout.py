#!/usr/bin/env python3
"""Scout: discover new Solana pools, enrich, risk-score, rank.

The rubric is deterministic and transparent: every point is explained in
the memo next to the value and the CoinGecko endpoint it came from.
Scores are computed by us — they are NOT CoinGecko fields.

Risk score 0-100 (higher = riskier). Verdicts:
  0-34  SHORTLIST — passed the risk screen, worth a closer look
  35-59 WATCH     — mixed signals, monitor
  60+   AVOID     — fails the risk screen

Keyless signals come from new_pools / trending_pools attributes.
Key signals (Analyst key only) come from token_info / top_holders.
"""

from datetime import datetime, timezone

WSOL = "So11111111111111111111111111111111111111112"


def _f(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _parse_pool(pool):
    """Flatten one GeckoTerminal pool dict into the fields we score."""
    a = pool.get("attributes", {}) or {}
    rel = pool.get("relationships", {}) or {}
    base = ((rel.get("base_token") or {}).get("data") or {}).get("id", "")
    quote = ((rel.get("quote_token") or {}).get("data") or {}).get("id", "")
    created = a.get("pool_created_at")
    age_h = None
    if created:
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            age_h = (datetime.now(timezone.utc) - dt).total_seconds() / 3600
        except ValueError:
            pass
    return {
        "pool_id": pool.get("id", ""),
        "pool_address": a.get("address", ""),
        "name": a.get("name", ""),
        "base_token_id": base,  # e.g. "solana_<mint>"
        "quote_token_id": quote,
        "base_mint": base.replace("solana_", "") if base.startswith("solana_") else base,
        "created_at": created,
        "age_h": age_h,
        "fdv_usd": _f(a.get("fdv_usd")),
        "market_cap_usd": _f(a.get("market_cap_usd")),
        "reserve_usd": _f(a.get("reserve_in_usd")),
        "volume_24h": _f((a.get("volume_usd") or {}).get("h24")),
        "price_usd": _f(a.get("base_token_price_usd")),
        "chg_5m": _f((a.get("price_change_percentage") or {}).get("m5")),
        "chg_1h": _f((a.get("price_change_percentage") or {}).get("h1")),
        "chg_6h": _f((a.get("price_change_percentage") or {}).get("h6")),
        "chg_24h": _f((a.get("price_change_percentage") or {}).get("h24")),
        "txns_24h": None,
        "buys_24h": None,
        "sells_24h": None,
    }
    txns = a.get("transactions") or {}
    h24 = txns.get("h24") or {}
    if h24:
        try:
            out["buys_24h"] = int(h24.get("buys") or 0)
            out["sells_24h"] = int(h24.get("sells") or 0)
            out["txns_24h"] = out["buys_24h"] + out["sells_24h"]
        except (TypeError, ValueError):
            pass
    return out


def score_pool(p, token_info=None, top_holders=None):
    """Score one parsed pool. Returns (score, verdict, signals).

    signals: list of (label, value_str, points, source) — the audit trail.
    """
    signals = []
    score = 0

    def add(label, value, points, source):
        nonlocal score
        score += points
        signals.append((label, value, points, source))

    liq = p.get("reserve_usd")
    if liq is None:
        add("Liquidity", "unknown", 20, "new_pools: reserve_in_usd")
    elif liq < 1_000:
        add("Liquidity", f"${liq:,.0f}", 45, "new_pools: reserve_in_usd")
    elif liq < 10_000:
        add("Liquidity", f"${liq:,.0f}", 25, "new_pools: reserve_in_usd")
    elif liq < 50_000:
        add("Liquidity", f"${liq:,.0f}", 10, "new_pools: reserve_in_usd")
    else:
        add("Liquidity", f"${liq:,.0f}", 0, "new_pools: reserve_in_usd")

    fdv = p.get("fdv_usd")
    if fdv is None:
        add("FDV", "unknown", 5, "new_pools: fdv_usd")
    elif fdv < 500:
        add("FDV", f"${fdv:,.0f}", 10, "new_pools: fdv_usd")
    elif fdv < 10_000:
        add("FDV", f"${fdv:,.0f}", 5, "new_pools: fdv_usd")
    elif fdv > 1_000_000:
        add("FDV", f"${fdv:,.0f}", 5, "new_pools: fdv_usd")
    else:
        add("FDV", f"${fdv:,.0f}", 0, "new_pools: fdv_usd")

    age = p.get("age_h")
    if age is None:
        add("Pool age", "unknown", 5, "new_pools: pool_created_at")
    elif age < 1:
        add("Pool age", f"{age:.1f}h", 10, "new_pools: pool_created_at")
    elif age < 24:
        add("Pool age", f"{age:.1f}h", 5, "new_pools: pool_created_at")
    else:
        add("Pool age", f"{age:.1f}h", 0, "new_pools: pool_created_at")

    chg = p.get("chg_24h")
    if chg is None:
        add("24h price change", "unknown", 5, "new_pools: price_change_percentage.h24")
    elif chg > 500:
        add("24h price change", f"{chg:+.0f}%", 10, "new_pools: price_change_percentage.h24")
    elif chg < -80:
        add("24h price change", f"{chg:+.0f}%", 10, "new_pools: price_change_percentage.h24")
    else:
        add("24h price change", f"{chg:+.1f}%", 0, "new_pools: price_change_percentage.h24")

    vol = p.get("volume_24h")
    if vol is None:
        add("24h volume", "unknown", 5, "new_pools: volume_usd.h24")
    elif vol < 10:
        add("24h volume", f"${vol:,.2f} — no real trading yet", 10,
            "new_pools: volume_usd.h24")
    elif vol < 100:
        add("24h volume", f"${vol:,.2f}", 5, "new_pools: volume_usd.h24")
    else:
        add("24h volume", f"${vol:,.0f}", 0, "new_pools: volume_usd.h24")
    if vol is not None and liq:
        if vol < liq * 0.1:
            add("24h volume vs liquidity", f"${vol:,.0f} vs ${liq:,.0f}", 10,
                "new_pools: volume_usd.h24 vs reserve_in_usd")
        else:
            add("24h volume vs liquidity", f"${vol:,.0f} vs ${liq:,.0f}", 0,
                "new_pools: volume_usd.h24 vs reserve_in_usd")

    buys = p.get("buys_24h")
    sells = p.get("sells_24h")
    if buys is not None and sells is not None:
        if buys == 0 and sells > 0:
            add("24h trades", f"{buys} buys / {sells} sells — sells only", 10,
                "new_pools: transactions.h24")
        elif buys + sells == 0:
            add("24h trades", "0 trades in 24h", 5,
                "new_pools: transactions.h24")
        else:
            add("24h trades", f"{buys} buys / {sells} sells", 0,
                "new_pools: transactions.h24")

    # ---- Analyst-key signals (skipped when no key / no data) ----
    if token_info:
        mint_auth = token_info.get("mint_authority")
        if mint_auth:
            add("Mint authority", "LIVE — dev can mint more", 25,
                "token_info: mint_authority")
        else:
            add("Mint authority", "revoked / none", 0,
                "token_info: mint_authority")
        freeze_auth = token_info.get("freeze_authority")
        if freeze_auth:
            add("Freeze authority", "LIVE — holder funds can be frozen", 15,
                "token_info: freeze_authority")
        else:
            add("Freeze authority", "revoked / none", 0,
                "token_info: freeze_authority")
        gt = _f(token_info.get("gt_score"))
        if gt is not None:
            add("GT Score", f"{gt:.0f}/100", 10 if gt < 20 else 0,
                "token_info: gt_score")
        holders = token_info.get("holders_count") or token_info.get("holder_count")
        if holders is not None:
            add("Holders", f"{holders}", 5 if int(holders) < 10 else 0,
                "token_info: holders_count")
    if top_holders:
        holders = top_holders.get("holders") or top_holders.get("top_holders") or []
        if holders:
            try:
                top10 = sum(float(h.get("percentage", 0) or 0) for h in holders[:10])
                add("Top-10 holder share", f"{top10:.1f}%", 15 if top10 > 50 else 0,
                    "top_holders")
            except (TypeError, ValueError):
                pass

    score = max(0, min(100, score))
    verdict = "AVOID" if score >= 60 else ("WATCH" if score >= 35 else "SHORTLIST")
    return score, verdict, signals


def rank_pools(parsed_pools):
    """Score + sort: lowest risk first; SHORTLIST first."""
    scored = []
    for p in parsed_pools:
        score, verdict, signals = score_pool(p)
        scored.append({**p, "risk_score": score, "verdict": verdict, "signals": signals})
    order = {"SHORTLIST": 0, "WATCH": 1, "AVOID": 2}
    scored.sort(key=lambda r: (order[r["verdict"]], r["risk_score"]))
    return scored
