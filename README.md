# 🔭 Solana Long-Tail Scout

**Autonomous AI agent for the CoinGecko Long Tail hackathon — AI Agents track.**

The Scout watches newly created Solana pools, risk-scores each new token on
live CoinGecko data, and publishes a ranked shortlist with a grounded
due-diligence memo per token plus a daily brief. It runs on its own — scan,
score, write, repeat — and every number in every memo traces back to the
CoinGecko endpoint it came from. No invented data, ever.

- **Live demo / dashboard:** https://long-tail-solana-scout-allex122s-projects.vercel.app
  (rebuilt every run; local copy in `data/outputs/dashboard.html`)
- **Track:** AI Agents — CoinGecko Long Tail (Superteam Earn)
- **Build window:** 1–15 Dec 2026 · **Submissions close 15 Dec 2026, 23:59 UTC**
  (16 Dec 05:59 Dhaka) · **Results 22 Dec 2026**

> Built from 10 Dec 2026 for this hackathon. It reuses the fetch discipline
> of [DeepChain](https://github.com/allex122) (real-data-only crypto intel)
> but the Scout itself — discovery, risk rubric, memos, briefs, dashboard —
> is new code written for Long Tail. No DeepChain code is copied in.

## How it works

1. **Discover** — `new_pools` (Solana) pulls the newest pools.
2. **Enrich** — live prices via onchain `token_price`; with an Analyst key,
   token info (mint/freeze authority, GT Score) and top holders.
3. **Score** — a deterministic, transparent risk rubric (0–100):
   liquidity, FDV, pool age, 24h price action, volume-vs-liquidity, and
   (key mode) mint/freeze authority, GT Score, top-10 holder share.
   Verdicts: **SHORTLIST** (<35) · **WATCH** (35–59) · **AVOID** (60+).
4. **Publish** — one grounded memo per SHORTLIST/WATCH token, a daily
   brief, and a static HTML dashboard. All in `data/outputs/`.

## Setup

```bash
git clone https://github.com/allex122/long-tail-solana-scout.git
cd long-tail-solana-scout
cp .env.example .env   # optional — only needed for the Analyst key
# Python 3.11+, standard library only, no dependencies to install.

python -m agent.run --once              # one scan now (loads key from .env)
python -m agent.run --once --limit 10   # scan 10 pools
python -m agent.run --once --keyless     # public API only (use on this VM:
                                        # pro-api.coingecko.com returns 403 here)
python -m agent.run --loop --interval 3600   # scan every hour
python -m unittest discover -s tests -v  # tests (no network)
```

## How CoinGecko API is used

| Need | Endpoint | Key? |
|---|---|---|
| New Solana pools | `GET /onchain/networks/solana/new_pools` | No — public API |
| Trending pools | `GET /onchain/networks/solana/trending_pools` | No |
| Token prices | `GET /onchain/simple/networks/solana/token_price/{addresses}` | No |
| SOL price / 24h | `GET /coins/markets?ids=solana` | No |
| Token info (mint/freeze authority, GT Score, holders) | `GET /onchain/networks/solana/tokens/{address}/info` | Yes — Analyst |
| Top holders | `GET /onchain/networks/solana/tokens/{address}/top_holders` | Yes — Analyst |
| Pool candles | `GET /onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}` | Yes — Analyst |
| Pool screening | `GET /onchain/pools/megafilter` | Yes — Analyst |

CoinGecko data is the core of the product: discovery, pricing, risk
signals and the SOL context all come from it. Without a key the agent runs
in **keyless mode** (fewer signals, memos say so); with the free Analyst key
it runs in **key mode** (full rubric). Keyless endpoints were verified live
from this machine on 2026-12-10; key endpoints return 401 without a key.

Data: CoinGecko API. Attribution follows the
[CoinGecko attribution guide](https://brand.coingecko.com/resources/attribution-guide).

## How Solana is used

- **Onchain data:** all discovery and pricing is Solana onchain data via
  CoinGecko (`network_id = solana`): new pools, token prices, pool
  liquidity/FDV/volume, and (key mode) token mint/freeze authority and
  holder distribution.
- **Solana RPC (planned, not yet verified from this machine):** direct
  mint-authority cross-check via `getAccountInfo` on the public
  mainnet RPC, so the Scout does not trust one source alone. Marked as
  TODO in `agent/solana_rpc.py` until verified live.
- No trades are executed. The Scout is research-only — it scores and
  reports; it never moves funds.

## Environment

```
# .env — copy from .env.example. Never commit a real key.
COINGECKO_API_KEY=   # optional; free Analyst key (hackathon form)
```

## Keyless vs key mode

| | Keyless (no key) | Analyst key |
|---|---|---|
| New pools, prices, SOL context | ✅ | ✅ |
| Mint/freeze authority, GT Score, holders | ❌ (memo says so) | ✅ |
| Megafilter, OHLCV, top holders | ❌ | ✅ |
| Rate limits | ~10–30 calls/min (paced) | 500k calls, 500 RPM |

## Screenshots

Dashboard from the latest enriched run (2026-12-10-1059, Analyst key mode,
SOL $60): 10 new pools scanned, 0 shortlisted, 0 watch, 10 avoid.

![Scout dashboard — run 2026-12-10-1059](docs/screenshots/dashboard-2026-12-10-1059.png)

A grounded memo for a token that passed the screen — Pebble / SOL,
SHORTLIST, risk 20/100, from the keyless run the same day (2026-12-10 11:04 UTC).
Every signal, point and source endpoint is listed.

![Scout memo — Pebble / SOL, SHORTLIST](docs/screenshots/memo-pebble-shortlist.png)

## Submission

- Public repo: this repo.
- Demo video: 2:26, uploaded Unlisted to YouTube (Motivatio360) — add the link here before submission.
- Screenshots: in `docs/screenshots/` (dashboard + a memo).

## Disclaimer

Risk scores are computed by the Scout rubric — they are not CoinGecko
fields. This is research tooling, not financial advice. New Solana pools
can rug; a SHORTLIST verdict is not a buy signal. DYOR.
