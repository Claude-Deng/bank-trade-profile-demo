"""4.8-B.1 behaviour tests: windows, scope, evidence, scoring, advisor."""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gti.engines import advisor, buyers, engine, metrics, scoring, suppliers, windows
import gti.engines.rules as rules

SRC = Path(__file__).resolve().parents[1] / "demo.db"


def fresh_db() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="gti48b1-"))
    dst = tmp / "demo.db"
    src = sqlite3.connect(SRC)
    out = sqlite3.connect(dst)
    src.backup(out)
    out.close()
    src.close()
    return dst


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = fresh_db()
        cls.conn = sqlite3.connect(cls.db)
        cls.conn.row_factory = sqlite3.Row

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        shutil.rmtree(cls.db.parent, ignore_errors=True)

    def one(self, sql, params=()):
        row = self.conn.execute(sql, params).fetchone()
        return row[0] if row else None


class WindowTest(Base):
    def test_01_supported_windows(self):
        for months in windows.SUPPORTED_MONTHS:
            w = windows.resolve(self.conn, "CORE01", "VN", months)
            self.assertEqual(w.months, months)

    def test_02_window_anchored_on_company(self):
        w = windows.resolve(self.conn, "CORE01", "VN", 18)
        latest = self.one("SELECT MAX(month) FROM trade_records WHERE entity_id='CORE01'")
        self.assertEqual(w.company_latest_month, latest)
        self.assertEqual(w.end_month, latest)
        self.assertLess(w.start_month, w.end_month)

    def test_03_sources_declare_availability(self):
        w = windows.resolve(self.conn, "CORE01", "VN", 18)
        keys = {"company_trade", "peer_trade", "market_demand", "buyer_purchases"}
        self.assertEqual(set(w.sources), keys)
        for key, src in w.sources.items():
            self.assertIn("available", src)
            self.assertIn("status", src)

    def test_04_illegal_months_rejected(self):
        with self.assertRaises(ValueError):
            windows.resolve(self.conn, "CORE01", "VN", 9)

    def test_05_window_shifts_by_months(self):
        self.assertEqual(windows.shift("2025-01", -1), "2024-12")
        self.assertEqual(windows.shift("2025-01", -12), "2024-01")
        self.assertEqual(windows.shift("2025-01", 0), "2025-01")
        self.assertEqual(windows.shift("2025-12", 1), "2026-01")


class ShareScopeTest(Base):
    def test_06_company_share_needs_company_evidence(self):
        r = metrics.company_market_share(self.conn, "CORE01", "AU", "2024-07", "2025-12", ["854442"])
        self.assertIn("status", r)
        if r.get("status") == "not_computable":
            self.assertIsNone(r.get("value"))

    def test_07_country_origin_share_is_country_level(self):
        r = metrics.country_origin_share(self.conn, "US", "VN", "2024-07", "2025-12", ["854442"])
        self.assertEqual(r.get("scope"), "country")
        self.assertGreater(r["value"], 0)
        self.assertLessEqual(r["value"], 100)

    def test_08_peer_stats_carry_market_denominator(self):
        p = metrics.peer_stats(self.conn, "CORE01", "VN", ["854442"], "US", "2024-07", "2025-12")
        self.assertGreaterEqual(p["peer_count"], 1)
        self.assertIsNotNone(p["market_import_usd"])
        self.assertIsNotNone(p["peer_product_coverage_pct"])


class BuyerTest(Base):
    def test_09_observed_vs_candidate_are_distinct(self):
        observed = buyers.company_buyers(self.conn, "CORE01", "2024-07", "2025-12")
        self.assertTrue(observed)
        for b in observed:
            self.assertEqual(b["relationship_status"], "observed_company_buyer")

    def test_10_candidates_are_market_samples(self):
        observed = buyers.company_buyers(self.conn, "CORE01", "2024-07", "2025-12")
        cands = buyers.market_candidates(
            self.conn, "CORE01", ["854442"], ["US"], "2024-07", "2025-12",
            {b["buyer_id"] for b in observed},
        )
        for c in cands:
            self.assertEqual(c["relationship_status"], "market_buyer_candidate")
            self.assertEqual(c["company_relationship"], "not_established")

    def test_11_named_purchases_have_supplier(self):
        stray = self.one(
            "SELECT COUNT(*) FROM buyer_purchases "
            "WHERE supplier_identity_status='named_supplier' AND supplier_uid IS NULL"
        )
        self.assertEqual(stray, 0)

    def test_12_concentration_flags_sample(self):
        c = buyers.concentration(self.conn, "CORE01", "2024-07", "2025-12", 1000.0)
        self.assertTrue(c["sample_based"])
        self.assertIn(c["band"], {"low", "medium", "high", "not_computable"})


class SupplierTest(Base):
    def test_13_coverage_separates_named_and_unknown(self):
        s = suppliers.concentration(self.conn, "CORE07", "2024-07", "2025-12")
        self.assertGreater(s["total_import_usd"], 0)
        self.assertAlmostEqual(
            s["identified_import_usd"] + s["unidentified_import_usd"], s["total_import_usd"], places=2
        )
        self.assertAlmostEqual(
            s["coverage_ratio"], s["identified_import_usd"] / s["total_import_usd"], places=3
        )

    def test_14_unknown_amount_not_pushed_into_named_share(self):
        s = suppliers.concentration(self.conn, "CORE07", "2024-07", "2025-12")
        named = sum(float(x.get("import_usd") or 0) for x in s["suppliers"])
        self.assertLessEqual(named, s["total_import_usd"] + 0.01)
        self.assertLessEqual(s["identified_supplier_share_pct"], 100.0)


class ScoringTest(Base):
    def test_15_none_is_not_zero(self):
        score, cov, used, missing = scoring.combine({"demand": None, "growth": 60, "buyer": None})
        self.assertIsNone(used.get("demand"))
        self.assertIn("demand", missing)
        self.assertLess(cov, 1.0)
        self.assertGreater(score, 0)

    def test_16_coverage_drops_with_missing_dimensions(self):
        _, full, _, _ = scoring.combine({"demand": 80, "growth": 80, "peer": 80, "buyer": 80})
        _, partial, _, _ = scoring.combine({"demand": 80})
        self.assertGreater(full, partial)

    def test_17_confidence_components_in_range(self):
        conf, parts = scoring.confidence(0.9, 9, "synthetic_inferred", 18, evidence_directness=0.8,
                                         temporal_coverage=0.7, cross_source=0.6)
        self.assertGreaterEqual(conf, 0)
        self.assertLessEqual(conf, 1)
        self.assertIsInstance(parts, dict)
        self.assertTrue(any(isinstance(v, (int, float)) for v in parts.values()))

    def test_18_unknown_provenance_lowers_confidence(self):
        a, _ = scoring.confidence(1.0, 9, "source_verified", 18, evidence_directness=1,
                                  temporal_coverage=1, cross_source=1)
        b, _ = scoring.confidence(1.0, 9, "unknown", 18, evidence_directness=1,
                                  temporal_coverage=1, cross_source=1)
        self.assertGreater(a, b)


class RuleTest(Base):
    def test_19_all_thirteen_rules_defined(self):
        self.assertEqual(len(rules.SPECS), 13)
        for name, spec in rules.SPECS.items():
            self.assertTrue(spec["required"], name)
            self.assertTrue(spec["rationale"], name)

    def test_20_rules_declare_evidence(self):
        facts = {
            "markets": [{
                "market": "US", "company_export_usd": 100.0, "demand_usd": 1e8,
                "growth": {"growth_pct": 30},
                "peer": {"peer_count": 10, "peer_export_usd": 1e6, "peer_product_coverage_pct": 80},
                "product_overlap_ratio": 1.0, "existing_buyer_count": 0, "potential_buyer_count": 5,
                "country_origin_share": 10.0, "company_market_share": {"value": 0.1},
                "origins": {"origin_count": 4, "top_origin_share_pct": 60.0},
                "_dim_demand": 70, "_dim_growth": 70, "_dim_peer": 60, "_dim_product": 90,
                "_dim_buyer": 40, "_dim_readiness": 70, "_dim_competition": 50,
            }],
            "profile": {"export_usd": 1000.0},
            "buyers": {"existing": [], "potential": [], "concentration": {"band": "high"}},
            "suppliers": {"concentration": {"band": "high", "coverage_ratio": 0.4,
                                            "top_supplier_share_pct": 70, "total_import_usd": 10}},
            "gaps": [],
            "_dim_readiness": 70,
            "_product_strength": None,
            "_gap_hs6": None,
        }
        out = rules.evaluate(facts)
        self.assertTrue(out)
        for item in out:
            self.assertIn("type", item)
            self.assertIn("dims", item)


class AdvisorTest(Base):
    def test_21_tasks_differ(self):
        rep = engine.build(self.conn, "CORE01")
        tasks = rep["advisor"]["tasks"]
        self.assertIn("executive_brief", tasks)
        self.assertIn("company_profile", tasks)
        eb = tasks["executive_brief"]["sections"]
        cp = tasks["company_profile"]["sections"]
        self.assertTrue(eb)
        self.assertTrue(cp)
        self.assertNotEqual(eb.get("facts"), cp.get("facts"))

    def test_22_router_maps_questions(self):
        self.assertEqual(advisor.route("who are the main buyers?"), "opportunity_brief")
        self.assertEqual(advisor.route("supplier risk"), "risk_brief")
        self.assertEqual(advisor.route("hello"), "executive_brief")


class EngineTest(Base):
    def test_23_engine_builds_all_sections(self):
        rep = engine.build(self.conn, "CORE01")
        for key in ("context", "window", "profile", "markets", "buyers", "suppliers",
                    "opportunities", "gaps", "provenance", "advisor"):
            self.assertIn(key, rep)
        self.assertTrue(rep["schema_version"])
        self.assertTrue(rep["engine_version"])

    def test_24_no_trade_company_is_explicit(self):
        rep = engine.build(self.conn, "vn-core-08")
        self.assertEqual(rep["counts"]["markets"], 0)
        self.assertEqual(rep["counts"]["opportunities"], 0)
        self.assertIn("buyer_evidence", rep["gaps"])

    def test_25_opportunities_have_audit_fields(self):
        rep = engine.build(self.conn, "CORE01")
        self.assertTrue(rep["opportunities"])
        for o in rep["opportunities"]:
            for key in ("score", "score_coverage", "dimensions", "missing_dimensions",
                        "confidence", "confidence_components", "band"):
                self.assertIn(key, o)

    def test_26_country_changes_peers(self):
        vn = engine.build(self.conn, "CORE01")
        cn = engine.build(self.conn, "cn-e0260")
        self.assertEqual(vn["context"]["reporting_country"], "VN")
        self.assertEqual(cn["context"]["reporting_country"], "CN")
        self.assertEqual(vn["window"]["reporting_country"], "VN")

    def test_27_unknown_uid_returns_none(self):
        self.assertIsNone(engine.build(self.conn, "nope-0000"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
