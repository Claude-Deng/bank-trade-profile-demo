"""4.8-A.1 tests — market layer, buyer/supplier integrity, peer country semantics.

Every test runs against a temporary copy of ``demo.db`` (``GTI_DB`` compatible);
MY/TH fixtures are inserted into that copy only.
"""
import os
import shutil
import sqlite3
import tempfile
import unittest

from gti import peer_intel

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "demo.db")
SCEN = "gti-4.8"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="gti48a1-")
        cls.path = os.path.join(cls.tmp, "demo.db")
        src = sqlite3.connect(DB)
        dst = sqlite3.connect(cls.path)
        src.backup(dst)
        dst.close()
        src.close()
        cls.c = sqlite3.connect(cls.path)
        cls.c.row_factory = sqlite3.Row
        cls._fixtures()

    @classmethod
    def _fixtures(cls):
        rows = [
            ("MY001", "my-core-01", "MY", "Palm Oil Trading Sdn Bhd", "09"),
            ("MY002", "my-core-02", "MY", "Kuala Lumpur Cocoa Sdn Bhd", "09"),
            ("MY003", "my-core-03", "MY", "Penang Rubber Works Sdn Bhd", "09"),
            ("TH001", "th-core-01", "TH", "Bangkok Rice Export Co Ltd", "10"),
            ("TH002", "th-core-02", "TH", "Chiang Mai Fruit Co Ltd", "10"),
            ("TH003", "th-core-03", "TH", "Phuket Seafood Co Ltd", "10"),
        ]
        for eid, uid, cc, name, hs2 in rows:
            cls.c.execute(
                "INSERT OR IGNORE INTO entities (entity_id, uid, entity_name, country_code,"
                " entity_type, industry, data_status) VALUES (?,?,?,?,?,?,?)",
                (eid, uid, name, cc, "company", "fixture", "synthetic"))
            for i in range(6):
                cls.c.execute(
                    "INSERT INTO trade_records (entity_id, country_code, partner_country,"
                    " hs_code, month, direction, amount_usd, quantity, transit_flag)"
                    " VALUES (?,?,?,?,?,?,?,?,0)",
                    (eid, cc, "SG", hs2 + "0000", "2025-%02d" % (i + 5),
                     "export", 100000 + i * 1000, 1000))
        cls.c.commit()

    @classmethod
    def tearDownClass(cls):
        cls.c.close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def q(self, sql, args=()):
        return self.c.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        r = self.c.execute(sql, args).fetchone()
        return r[0] if r else None


class MarketLayerTest(Base):
    def test_01_matrix_grid_and_months(self):
        months = self.one("SELECT COUNT(DISTINCT period) FROM market_import_stats WHERE scenario_id=?", (SCEN,))
        combos = self.one("SELECT COUNT(*) FROM (SELECT DISTINCT market_country,hs6,period"
                          " FROM market_import_stats WHERE scenario_id=?)", (SCEN,))
        self.assertGreaterEqual(months, 24)
        self.assertEqual(combos, 8 * 26 * months)

    def test_02_quantities_present(self):
        bad = self.one("SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=?"
                       " AND (import_quantity IS NULL OR import_quantity<0"
                       " OR quantity_unit IS NULL OR unit_price_usd IS NULL)", (SCEN,))
        self.assertEqual(bad, 0)

    def test_03_origin_rows_unique_and_positive(self):
        dup = self.one("""SELECT COUNT(*) FROM (SELECT market_country,hs6,period,origin_country,COUNT(*) n
            FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3,4 HAVING n>1)""", (SCEN,))
        neg = self.one("SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=?"
                       " AND import_value_usd<0", (SCEN,))
        self.assertEqual((dup, neg), (0, 0))

    def test_04_demand_without_vn(self):
        zero = self.one("""SELECT COUNT(*) FROM (SELECT market_country,hs6,period
            FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3
            HAVING SUM(CASE WHEN origin_country='VN' THEN import_value_usd ELSE 0 END)=0)""", (SCEN,))
        self.assertGreater(zero, 1000)

    def test_05_twelve_month_comparability(self):
        months = [r[0] for r in self.q(
            "SELECT DISTINCT period FROM market_import_stats WHERE scenario_id=? ORDER BY 1", (SCEN,))]
        self.assertGreaterEqual(len(months), 24)
        self.assertEqual(months[-1][:4], "2025")
        self.assertEqual(months[0], "2024-01")


class BuyerSupplierTest(Base):
    def test_06_supplier_identity(self):
        named = self.q("""SELECT p.supplier_uid, p.supplier_country, e.country_code
            FROM buyer_purchases p JOIN entities e ON e.entity_id=p.supplier_uid
            WHERE p.scenario_id=? AND p.supplier_identity_status='named_supplier'""", (SCEN,))
        self.assertGreater(len(named), 100)
        for uid, sc, ec in named:
            self.assertEqual(sc, ec)

    def test_07_unknown_supplier_is_null(self):
        bad = self.one("""SELECT COUNT(*) FROM buyer_purchases
            WHERE scenario_id=? AND supplier_identity_status='unknown_supplier'
              AND supplier_uid IS NOT NULL""", (SCEN,))
        self.assertEqual(bad, 0)

    def test_08_product_and_buyer_links(self):
        orphan = self.one("""SELECT COUNT(*) FROM buyer_purchases p
            LEFT JOIN buyers b ON b.buyer_id=p.buyer_id
            WHERE p.scenario_id=? AND (b.buyer_id IS NULL OR p.product_id IS NULL)""", (SCEN,))
        self.assertEqual(orphan, 0)

    def test_09_purchase_cap(self):
        over = self.one("""SELECT COUNT(*) FROM (SELECT p.destination_country m, p.hs6 h, p.period t,
            SUM(p.purchase_amount_usd) s,
            (SELECT SUM(import_value_usd) FROM market_import_stats m2 WHERE m2.scenario_id=?
              AND m2.market_country=p.destination_country AND m2.hs6=p.hs6
              AND m2.period=p.period) cap
            FROM buyer_purchases p WHERE p.scenario_id=? GROUP BY 1,2,3)
            WHERE s > cap + 0.01""", (SCEN, SCEN))
        self.assertEqual(over, 0)


class ProductCatalogueTest(Base):
    def test_10_catalogue_attributes(self):
        rows = self.q("SELECT hs6, product_category, material, application, product_type,"
                      " hs_version FROM products")
        self.assertEqual(len(rows), 26)
        for r in rows:
            self.assertTrue(r["product_category"], r["hs6"])
            self.assertTrue(r["material"], r["hs6"])
            self.assertTrue(r["hs_version"], r["hs6"])

    def test_11_company_product_status(self):
        bad = self.one("SELECT COUNT(*) FROM company_products WHERE status IS NULL")
        self.assertEqual(bad, 0)
        observed = self.one("SELECT COUNT(*) FROM company_products WHERE status='observed_export'")
        self.assertGreater(observed, 500)


class PeerCountryTest(Base):
    def _peer_countries(self, uid, **kw):
        out = peer_intel.product_peers(self.c, uid, **kw)
        return out.get("products", []), out

    def test_12_vn_company_uses_vn_peers(self):
        prod, out = self._peer_countries("vn-core-01")
        self.assertEqual(out["window"]["reporting_country"], "VN")
        ids = [p["entity_id"] for p in out["products"][0]["peers"]]
        rows = self.q("SELECT DISTINCT country_code FROM entities WHERE entity_id IN (%s)"
                      % ",".join("?" * len(ids)), ids)
        self.assertEqual({r[0] for r in rows}, {"VN"})

    def test_13_cn_company_uses_cn_peers(self):
        prod, out = self._peer_countries("cn-e0260")
        self.assertEqual(out["window"]["reporting_country"], "CN")
        ids = [p["entity_id"] for p in out["products"][0]["peers"]]
        rows = self.q("SELECT DISTINCT country_code FROM entities WHERE entity_id IN (%s)"
                      % ",".join("?" * len(ids)), ids)
        self.assertEqual({r[0] for r in rows}, {"CN"})

    def test_14_my_company_uses_my_peers(self):
        prod, out = self._peer_countries("my-core-01")
        self.assertEqual(out["window"]["reporting_country"], "MY")
        self.assertTrue(out["products"], "MY fixture must have trade data")
        ids = [p["entity_id"] for p in out["products"][0]["peers"]]
        self.assertTrue(ids)
        rows = self.q("SELECT DISTINCT country_code FROM entities WHERE entity_id IN (%s)"
                      % ",".join("?" * len(ids)), ids)
        self.assertEqual({r[0] for r in rows}, {"MY"})

    def test_15_th_company_uses_th_peers(self):
        prod, out = self._peer_countries("th-core-01")
        self.assertEqual(out["window"]["reporting_country"], "TH")
        ids = [p["entity_id"] for p in out["products"][0]["peers"]]
        rows = self.q("SELECT DISTINCT country_code FROM entities WHERE entity_id IN (%s)"
                      % ",".join("?" * len(ids)), ids)
        self.assertEqual({r[0] for r in rows}, {"TH"})

    def test_16_country_override(self):
        out = peer_intel.product_peers(self.c, "vn-core-01", country="CN")
        self.assertEqual(out["window"]["reporting_country"], "CN")
        self.assertEqual(out["products"], [],
                         "a VN company has no CN-reported exports, so the override yields no rows")

    def test_17_exact_product_unavailable(self):
        out = peer_intel.product_peers(self.c, "vn-core-01")
        self.assertFalse(out["exact_product"]["available"])
        self.assertEqual(out["exact_product"]["status"], "unavailable")
        self.assertIsNone(out["exact_product"]["count"])
        lv = out["products"][0]["levels"]
        self.assertFalse(lv["exact_product_available"])
        self.assertIsNone(lv["exact_product_count"])

    def test_18_window_explicit_and_consistent(self):
        for months in (6, 12, 18, 24):
            out = peer_intel.product_peers(self.c, "vn-core-01", months=months)
            win = out["window"]
            self.assertTrue(win["available"])
            self.assertEqual(win["months"], months)
            self.assertLessEqual(win["start_month"], win["end_month"])
        with self.assertRaises(ValueError):
            peer_intel.window(self.c, 9, "VN")

    def test_19_whitespace_dimensions(self):
        ws = peer_intel.whitespace(self.c, "vn-core-01")
        self.assertIn("window", ws)
        codes = {m["evidence"] for m in ws["markets"]}
        self.assertTrue(codes & {"A", "B"})
        for m in ws["markets"]:
            self.assertEqual(m["reporting_country"], "VN")
            self.assertGreaterEqual(m["demand_usd"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
