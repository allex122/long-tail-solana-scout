#!/usr/bin/env python3
"""Unit tests for the Scout rubric + client parsing (no network).

Run: python -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.scout import _parse_pool, rank_pools, score_pool  # noqa: E402


def pool(**over):
    base = {
        "id": "solana_TESTPOOL",
        "attributes": {
            "address": "TESTPOOL",
            "name": "TEST / SOL",
            "pool_created_at": "2026-12-01T00:00:00Z",
            "fdv_usd": "50000",
            "market_cap_usd": "50000",
            "reserve_in_usd": "60000",
            "volume_usd": {"h24": "30000"},
            "base_token_price_usd": "0.001",
            "price_change_percentage": {"m5": "1", "h1": "2", "h6": "5", "h24": "10"},
        },
        "relationships": {
            "base_token": {"data": {"id": "solana_TESTMINT"}},
            "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112"}},
        },
    }
    base["attributes"].update(over.pop("attributes", {}))
    base.update(over)
    return base


class TestParse(unittest.TestCase):
    def test_parse_pool(self):
        p = _parse_pool(pool())
        self.assertEqual(p["base_mint"], "TESTMINT")
        self.assertEqual(p["fdv_usd"], 50000.0)
        self.assertEqual(p["reserve_usd"], 60000.0)
        self.assertEqual(p["chg_24h"], 10.0)
        self.assertIsNotNone(p["age_h"])
        self.assertGreater(p["age_h"], 0)


class TestRubric(unittest.TestCase):
    def test_healthy_pool_shortlists(self):
        score, verdict, signals = score_pool(_parse_pool(pool()))
        self.assertEqual(verdict, "SHORTLIST")
        self.assertLess(score, 35)

    def test_thin_liquidity_avoids(self):
        p = _parse_pool(pool(attributes={
            "reserve_in_usd": "100", "fdv_usd": "300",
            "volume_usd": {"h24": "5"},
            "price_change_percentage": {"m5": "0", "h1": "0", "h6": "0", "h24": "-85"},
        }))
        score, verdict, _ = score_pool(p)
        self.assertEqual(verdict, "AVOID")

    def test_live_mint_authority_adds_25(self):
        p = _parse_pool(pool())
        _, _, s0 = score_pool(p)
        _, _, s1 = score_pool(p, token_info={"mint_authority": "SomeAddr"})
        pts0 = sum(s[2] for s in s0)
        pts1 = sum(s[2] for s in s1)
        self.assertEqual(pts1 - pts0, 25)

    def test_freeze_authority_adds_15(self):
        p = _parse_pool(pool())
        _, _, s1 = score_pool(p, token_info={"freeze_authority": "SomeAddr"})
        labels = {s[0]: s[2] for s in s1}
        self.assertEqual(labels.get("Freeze authority"), 15)

    def test_parabolic_dump_adds_points(self):
        p = _parse_pool(pool(attributes={
            "price_change_percentage": {"m5": "0", "h1": "0", "h6": "0", "h24": "900"}}))
        score, _, _ = score_pool(p)
        self.assertGreaterEqual(score, 10)

    def test_ranking_order(self):
        good = _parse_pool(pool())
        bad = _parse_pool(pool(attributes={
            "reserve_in_usd": "50", "fdv_usd": "300",
            "volume_usd": {"h24": "5"},
        }))
        ranked = rank_pools([bad, good])
        self.assertEqual(ranked[0]["verdict"], "SHORTLIST")
        self.assertEqual(ranked[1]["verdict"], "AVOID")

    def test_score_clamped(self):
        p = _parse_pool(pool(attributes={"reserve_in_usd": "1", "fdv_usd": "1"}))
        score, _, _ = score_pool(
            p, token_info={"mint_authority": "X", "freeze_authority": "Y"})
        self.assertLessEqual(score, 100)


class TestFixtures(unittest.TestCase):
    def test_real_pool_shape_parses(self):
        """Shape taken from the live new_pools response, 2026-12-10."""
        raw = {
            "id": "solana_5pzomw42CFAbDATAsfLz2QTNksn9ujognSxhWMdRK1nW",
            "type": "pool",
            "attributes": {
                "address": "5pzomw42CFAbDATAsfLz2QTNksn9ujognSxhWMdRK1nW",
                "name": "MCSFT / SOL",
                "pool_created_at": "2026-12-09T20:53:17Z",
                "fdv_usd": "548.9990578",
                "base_token_price_usd": "0.00000009280269294147321074378087753035670262431506149965934607323691",
                "reserve_in_usd": "1200",
                "volume_usd": {"h24": "50"},
                "price_change_percentage": {"m5": "0", "h1": "0", "h6": "0", "h24": "-5"},
            },
            "relationships": {
                "base_token": {"data": {"id": "solana_SomeMint123"}},
                "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112"}},
            },
        }
        p = _parse_pool(raw)
        self.assertEqual(p["name"], "MCSFT / SOL")
        score, verdict, _ = score_pool(p)
        # Tiny FDV + thin liquidity + tiny volume => should not shortlist.
        self.assertNotEqual(verdict, "SHORTLIST")


if __name__ == "__main__":
    unittest.main()
