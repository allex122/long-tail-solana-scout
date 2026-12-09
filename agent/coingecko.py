#!/usr/bin/env python3
"""CoinGecko API client for the Long-Tail Scout.

Two modes, chosen automatically:
  - Keyless (public API, https://api.coingecko.com/api/v3): works with no
    key. Verified live 2026-12-10 from this VM: new_pools, trending_pools,
    onchain token_price, coins/markets, ping. Rate-limited (~10-30/min).
  - Analyst key (Pro API, https://pro-api.coingecko.com/api/v3, header
    x-cg-pro-api-key): unlocks token info (mint/freeze authority, GT
    score), megafilter, top holders, OHLCV, news/insights. Key comes from
    the COINGECKO_API_KEY env var only — never committed, never logged.

Real data only: a failed source is reported, never faked.
"""

import json
import os
import time
import urllib.error
import urllib.request

PUBLIC_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"
UA = {"User-Agent": "long-tail-solana-scout/1.0 (+read-only, hackathon)"}

# Endpoints verified keyless on the public API (2026-12-10, live):
KEYLESS = {"new_pools", "trending_pools", "token_price", "coins_markets", "ping"}
# Endpoints that return 401 without a key (verified live 2026-12-10):
KEY_REQUIRED = {"token_info", "token", "ohlcv", "pools", "megafilter", "top_holders"}


class CoinGeckoError(Exception):
    pass


class CoinGecko:
    def __init__(self, api_key=None, timeout=25):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY") or None
        self.timeout = timeout
        self.base = PRO_BASE if self.api_key else PUBLIC_BASE
        self.calls = 0

    @property
    def has_key(self):
        return bool(self.api_key)

    def _get(self, path, params=None, retries=2):
        url = self.base + path
        if params:
            from urllib.parse import urlencode

            url += "?" + urlencode(params)
        headers = dict(UA)
        if self.api_key:
            headers["x-cg-pro-api-key"] = self.api_key
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(url, headers=headers, method="GET")
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    self.calls += 1
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < retries:
                    time.sleep(20 * (attempt + 1))
                    continue
                if e.code == 401:
                    raise CoinGeckoError(
                        f"401 for {path}: this endpoint needs an API key "
                        "(claim the free Analyst key, see README)."
                    )
                raise CoinGeckoError(f"HTTP {e.code} for {path}: {e}")
            except Exception as e:
                if attempt < retries:
                    time.sleep(3)
                    continue
                raise CoinGeckoError(f"{path} failed: {e}")
        raise CoinGeckoError(f"{path} failed after retries")

    def _pace(self):
        # Keyless public API is rate-limited; stay polite.
        if not self.api_key:
            time.sleep(1.5)

    # ---- Keyless endpoints (verified) ----
    def new_pools(self, page=1):
        """Newest Solana pools. Returns list of pool dicts (GeckoTerminal shape)."""
        self._pace()
        # NOTE: do NOT pass include=... — that param makes the public API
        # return 401 (verified live 2026-12-10). Relationships (base/quote
        # token ids) are present in the plain response anyway.
        data = self._get("/onchain/networks/solana/new_pools", {"page": page})
        return data.get("data", [])

    def trending_pools(self):
        self._pace()
        data = self._get("/onchain/networks/solana/trending_pools")
        return data.get("data", [])

    def token_prices(self, addresses):
        """Simple token prices by mint address. addresses: list of str."""
        self._pace()
        joined = ",".join(addresses)
        data = self._get(f"/onchain/simple/networks/solana/token_price/{joined}")
        attrs = (data.get("data") or {}).get("attributes") or {}
        return attrs.get("token_prices", {})

    def sol_market(self):
        """SOL price + 24h change (coins/markets, keyless)."""
        self._pace()
        data = self._get(
            "/coins/markets",
            {"vs_currency": "usd", "ids": "solana", "price_change_percentage": "24h"},
        )
        return data[0] if data else {}

    # ---- Key-required endpoints (need Analyst key) ----
    def token_info(self, address):
        """Name, GT score, mint/freeze authority, holder data. Needs key."""
        self._pace()
        data = self._get(f"/onchain/networks/solana/tokens/{address}/info")
        return (data.get("data") or {}).get("attributes", {})

    def token_market(self, address):
        """Token market data + top pools. Needs key."""
        self._pace()
        data = self._get(
            f"/onchain/networks/solana/tokens/{address}",
            {"include": "top_pools"},
        )
        return data.get("data", {})

    def pool_ohlcv(self, pool_address, timeframe="day", aggregate=1, limit=7):
        """Pool candles. Needs key."""
        self._pace()
        data = self._get(
            f"/onchain/networks/solana/pools/{pool_address}/ohlcv/{timeframe}",
            {"aggregate": aggregate, "limit": limit},
        )
        return (data.get("data") or {}).get("attributes", {}).get("ohlcv_list", [])

    def megafilter(self, **filters):
        """Screen pools by liquidity/volume/age/checks. Analyst+ only."""
        self._pace()
        data = self._get("/onchain/pools/megafilter", filters)
        return data.get("data", [])

    def top_holders(self, address):
        """Top holders of a token. Analyst+ only."""
        self._pace()
        data = self._get(f"/onchain/networks/solana/tokens/{address}/top_holders")
        return (data.get("data") or {}).get("attributes", {})
