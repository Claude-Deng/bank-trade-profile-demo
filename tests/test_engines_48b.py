"""4.8-B unified intelligence engine — behavioural tests.

These run against a private copy of the demo database (WAL included) so the
numbers are real and stable, and they assert *computed* values rather than the
presence of keys.
"""

import os
import shutil
import sqlite3
import tempfile
import unittest

from gti import relations
from gti.engines import engine, scoring

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "demo.db")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.path = os.path.join(cls.tmp, "d.db")
        src = sqlite3.connect(DB)
        dst = sqlite3.connect(cls.path)
        src.backup(dst)
        dst.close()
        src.close()
        cls.c = sqlite3.connect(cls.path)
        cls.c.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls):
        cls.c.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)


class EngineTest(Base):
    def test_01_schema(self):
        d = engine.build(self.c, "vn-core-01")
        self.assertEqual(d["schema"], engine.SCHEMA_VERSION)
        self.assertEqual(d["engine"], "gti-4.8b.1")

    def test_02_unknown_uid(self):
        self.assertIsNone(engine.build(self.c, "nope"))

    def test_03_window(self):
        d = engine.build(self.c, "vn-core-01", months=18)
        self.assertEqual(d["window"]["months"], 18)
        self.assertTrue(d["window"]["start_month"] < d["window"]["end_month"])

    def test_04_profile_matches_relations(self):
        rel = relations.for_entity(self.c, "vn-core-01")
        d = engine.build(self.c, "vn-core-01")
        self.assertAlmostEqual(d["lifetime"]["export_usd"], round(rel["coverage"]["export_usd"], 2), places=2)
        self.assertAlmostEqual(d["lifetime"]["import_usd"], round(rel["coverage"]["import_usd"], 2), places=2)
        self.assertLessEqual(d["profile"]["export_usd"], d["lifetime"]["export_usd"] + 0.01)

    def test_05_market_export_sum(self):
        d = engine.build(self.c, "vn-core-01")
        total = sum(m["company_export_usd"] for m in d["markets"])
        self.assertAlmostEqual(total, d["profile"]["export_usd"], delta=1.0)

    def test_06_market_shares_sum(self):
        d = engine.build(self.c, "vn-core-01")
        shares = sum(m["share_pct"] for m in d["markets"] if m["company_export_usd"] > 0)
        self.assertAlmostEqual(shares, 100.0, delta=1.0)

    def test_07_markets_sorted(self):
        d = engine.build(self.c, "vn-core-01")
        vals = [m["company_export_usd"] for m in d["markets"] if m["company_export_usd"] > 0]
        self.assertEqual(vals, sorted(vals, reverse=True))

    def test_08_peer_levels_exclude_self(self):
        d = engine.build(self.c, "vn-core-01")
        peer_rows = [m["peer"] for m in d["markets"]]
        ids = {r.get("entity_id") for r in peer_rows if r.get("top_peer_id")}
        self.assertNotIn("CORE01", ids)

    def test_09_opportunity_range(self):
        d = engine.build(self.c, "vn-core-01")
        for o in d["opportunities"]:
            self.assertGreaterEqual(o["score"], 0.0)
            self.assertLessEqual(o["score"], 100.0)
            self.assertGreaterEqual(o["confidence"], 0.0)
            self.assertLessEqual(o["confidence"], 1.0)
            self.assertEqual(o["band"], scoring.band(o["confidence"]))

    def test_10_opportunity_unique(self):
        d = engine.build(self.c, "vn-core-01")
        keys = [(o["type"], o["market"], o["hs6"]) for o in d["opportunities"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_11_confidence_bands(self):
        self.assertEqual(scoring.band(0.9), "high")
        self.assertEqual(scoring.band(0.55), "medium")
        self.assertEqual(scoring.band(0.2), "low")

    def test_12_no_data_company(self):
        d = engine.build(self.c, "vn-core-08")
        self.assertEqual(d["profile"]["export_usd"], 0)
        self.assertEqual(d["opportunities"], [])
        self.assertEqual(d["profile"]["records"], 0)

    def test_13_china_company(self):
        d = engine.build(self.c, "cn-e0260")
        self.assertEqual(d["company"]["country_code"], "CN")
        self.assertGreater(d["counts"]["markets"], 5)

    def test_14_determinism(self):
        a = engine.build(self.c, "vn-core-01")
        b = engine.build(self.c, "vn-core-01")
        self.assertEqual(a["opportunities"], b["opportunities"])
        self.assertEqual(a["profile"], b["profile"])

    def test_15_counts_consistent(self):
        d = engine.build(self.c, "vn-core-01")
        self.assertEqual(d["counts"]["markets"], len(d["markets"]))
        self.assertEqual(d["counts"]["opportunities"], len(d["opportunities"]))

    def test_16_advisor_tasks(self):
        d = engine.build(self.c, "vn-core-01")
        tasks = d["advisor"]["tasks"]
        self.assertEqual(set(tasks), {"executive_brief", "market_brief", "opportunity_brief",
                                      "risk_brief", "company_profile"})
        for t in tasks.values():
            self.assertEqual(set(t["sections"]), {"facts", "findings", "hypotheses",
                                                  "recommendations", "gaps"})
            self.assertTrue(t["sections"]["facts"])
        self.assertFalse(d["advisor"]["llm_used"])

    def test_17_advisor_uses_same_numbers(self):
        d = engine.build(self.c, "vn-core-01")
        facts = d["advisor"]["tasks"]["executive_brief"]["sections"]["facts"]
        fact = " ".join(facts)
        self.assertIn(format(d["profile"]["export_usd"], ",.0f"), fact)

    def test_18_provenance_present(self):
        d = engine.build(self.c, "vn-core-01")
        self.assertEqual(d["provenance"]["demand"], "synthetic_generated")
        self.assertIn(d["provenance"]["hs"], ("synthetic_inferred", "transformed", "unknown"))

    def test_19_market_demand_from_matrix(self):
        d = engine.build(self.c, "vn-core-01")
        with_demand = [m for m in d["markets"] if m["demand_usd"]]
        self.assertTrue(with_demand)
        for m in with_demand:
            self.assertGreater(m["demand_usd"], 0)
            self.assertLessEqual(m["origin_usd"] or 0, m["demand_usd"] + 1.0)

    def test_20_peer_market_presence(self):
        d = engine.build(self.c, "vn-core-01")
        markets = {m["market"]: m for m in d["markets"]}
        self.assertTrue(any((m.get("peer") or {}).get("peer_count", 0) > 0 for m in markets.values()))


if __name__ == "__main__":
    unittest.main()
