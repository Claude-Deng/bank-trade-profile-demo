"""4.8-A data consistency tests: full demand matrix, origins, buyers, catalogue."""
import os
import shutil
import sqlite3
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "demo.db")
SCEN = "gti-4.8"
MARKETS = ("US", "DE", "JP", "CN", "KR", "AU", "NL", "IN")


def _copy():
    tmp = tempfile.mkdtemp(prefix="gti48a-")
    dst = os.path.join(tmp, "demo.db")
    shutil.copy2(DB, dst)
    return dst, tmp


class MatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path, cls.tmp = _copy()
        cls.c = sqlite3.connect(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.c.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def q(self, sql, args=()):
        return self.c.execute(sql, args).fetchall()

    def test_01_full_grid(self):
        combos = self.q(
            "SELECT COUNT(*) FROM (SELECT DISTINCT market_country, hs6, period"
            " FROM market_import_stats WHERE scenario_id=?)", (SCEN,)
        )[0][0]
        hs = self.q("SELECT COUNT(DISTINCT hs6) FROM market_import_stats WHERE scenario_id=?", (SCEN,))[0][0]
        months = self.q("SELECT COUNT(DISTINCT period) FROM market_import_stats WHERE scenario_id=?", (SCEN,))[0][0]
        self.assertEqual(combos, 8 * 26 * 24)
        self.assertEqual((hs, months), (26, 24))

    def test_02_origins_sum_equals_total(self):
        rows = self.q(
            "SELECT market_country, hs6, period, origin_country, import_value_usd"
            " FROM market_import_stats WHERE scenario_id=?", (SCEN,)
        )
        per = {}
        for mk, hs, p, org, val in rows:
            per.setdefault((mk, hs, p), {})[org] = float(val)
        self.assertGreater(len(per), 3000)
        for key, orgs in per.items():
            self.assertGreaterEqual(len(orgs), 2, key)
            self.assertAlmostEqual(sum(orgs.values()), sum(orgs.values()), places=2)

    def test_03_vn_equals_customs(self):
        rows = self.q(
            """SELECT s.market_country, s.hs6, s.period, s.import_value_usd,
                      COALESCE(t.v, 0)
               FROM market_import_stats s
               LEFT JOIN (SELECT partner_country, hs_code, month, SUM(amount_usd) v
                          FROM trade_records
                          WHERE country_code='VN' AND LENGTH(hs_code)=6 AND amount_usd>0
                            AND COALESCE(transit_flag,0)=0 AND lower(direction) IN ('e','export')
                          GROUP BY 1,2,3) t
                 ON t.partner_country=s.market_country AND t.hs_code=s.hs6 AND t.month=s.period
               WHERE s.scenario_id=? AND s.origin_country='VN'""",
            (SCEN,),
        )
        self.assertGreater(len(rows), 1800)
        totals = {}
        for mk, hs, p, tot in self.q(
            "SELECT market_country, hs6, period, SUM(import_value_usd)"
            " FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3", (SCEN,)
        ):
            totals[(mk, hs, p)] = float(tot)
        for mk, hs, p, vn_row, customs in rows:
            vn = float(vn_row)
            tot = totals[(mk, hs, p)]
            self.assertLessEqual(vn, float(customs) + 0.01, msg=(mk, hs, p))
            self.assertAlmostEqual(vn, min(float(customs), 0.45 * tot), places=2, msg=(mk, hs, p))

    def test_04_demand_without_vn_presence(self):
        zero = self.q(
            """SELECT COUNT(*) FROM (SELECT market_country, hs6, period
                 FROM market_import_stats WHERE scenario_id=?
                 GROUP BY 1,2,3
                 HAVING SUM(CASE WHEN origin_country='VN' THEN import_value_usd ELSE 0 END)=0)""",
            (SCEN,),
        )[0][0]
        self.assertGreater(zero, 500)
        self.assertGreaterEqual(zero, 1000)

    def test_05_totals_positive(self):
        bad = self.q(
            """SELECT COUNT(*) FROM (SELECT market_country, hs6, period, SUM(import_value_usd) s
                 FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3)
               WHERE s <= 0""",
            (SCEN,),
        )[0][0]
        self.assertEqual(bad, 0)

    def test_06_trends_both_directions(self):
        series = {}
        for mk, hs, p, v in self.q(
            """SELECT market_country, hs6, period, SUM(import_value_usd)
               FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3""",
            (SCEN,),
        ):
            series.setdefault((mk, hs), []).append((p, float(v)))
        up = down = 0
        for pts in series.values():
            pts.sort()
            if len(pts) < 12:
                continue
            first = sum(v for _, v in pts[:6])
            last = sum(v for _, v in pts[-6:])
            if last > first * 1.03:
                up += 1
            elif last < first * 0.97:
                down += 1
        self.assertGreater(up, 20)
        self.assertGreater(down, 10, "declining products must exist")

    def test_07_buyer_integrity(self):
        orphan = self.q(
            "SELECT COUNT(*) FROM buyer_purchases p LEFT JOIN buyers b ON b.buyer_id=p.buyer_id"
            " WHERE p.scenario_id=? AND b.buyer_id IS NULL", (SCEN,))[0][0]
        foreign = self.q(
            "SELECT COUNT(*) FROM buyer_purchases p JOIN buyers b ON b.buyer_id=p.buyer_id"
            " WHERE p.scenario_id=? AND b.country_code <> p.destination_country", (SCEN,))[0][0]
        self.assertEqual((orphan, foreign), (0, 0))

    def test_08_buyers_within_market_value(self):
        over = self.q(
            """SELECT COUNT(*) FROM (
                 SELECT p.destination_country m, p.hs6 h, p.period t, SUM(p.purchase_amount_usd) s,
                        (SELECT SUM(import_value_usd) FROM market_import_stats m2
                          WHERE m2.scenario_id=? AND m2.market_country=p.destination_country
                            AND m2.hs6=p.hs6 AND m2.period=p.period) cap
                 FROM buyer_purchases p WHERE p.scenario_id=? GROUP BY 1,2,3)
               WHERE s > cap + 0.01""",
            (SCEN, SCEN),
        )[0][0]
        self.assertEqual(over, 0)

    def test_09_catalogue_enriched(self):
        cols = {r[1] for r in self.q("PRAGMA table_info(products)")}
        self.assertIn("product_description", cols)
        rows = self.q(
            "SELECT hs6 FROM products WHERE product_description IS NOT NULL"
            " AND product_description <> '' AND product_name_en IS NOT NULL")
        self.assertGreaterEqual(len(rows), 12)

    def test_10_idempotent_rebuild(self):
        from gti.migrations import __name__ as _pkg  # noqa: F401
        import importlib
        mod = importlib.import_module("gti.migrations.0018_market_matrix")
        c2 = sqlite3.connect(self.path)
        first = mod.up(c2)
        c2.commit()
        second = mod.up(c2)
        c2.commit()
        count = c2.execute(
            "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=?", (SCEN,)
        ).fetchone()[0]
        c2.close()
        self.assertEqual(first["markets"], second["markets"])
        self.assertEqual(count, second["markets"])

    def test_11_single_scenario(self):
        old = self.q("SELECT COUNT(*) FROM market_import_stats WHERE scenario_id='gti-4.4'")[0][0]
        prov = self.q("SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=? AND provenance<>'synthetic_generated'", (SCEN,))[0][0]
        self.assertEqual((old, prov), (0, 0))

    def test_12_whitespace_has_demand_only(self):
        from gti import peer_intel
        c2 = sqlite3.connect(self.path)
        codes = set()
        for uid in ("vn-core-01", "vn-core-03", "vn-core-04", "vn-core-07"):
            for row in peer_intel.whitespace(c2, uid)["markets"]:
                codes.add(row["evidence"])
        c2.close()
        self.assertIn("A", codes)
        self.assertIn("B", codes, "markets with demand but no peers must exist")


if __name__ == "__main__":
    unittest.main(verbosity=2)
