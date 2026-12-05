"""4.8-A.1 — complete the market intelligence data layer.

* extends the market matrix to 24 months (so 12-vs-12 growth is comparable)
  and adds quantity / unit price;
* links every buyer purchase to a real supplier entity in the origin country
  (or marks it ``unknown_supplier``) and to a product id;
* enriches the product catalogue with commercial attributes;
* records the observed role of every company-product link.
"""
import hashlib
import importlib.util
import os
import sqlite3

_path = os.path.join(os.path.dirname(__file__), "0018_market_matrix.py")
_spec = importlib.util.spec_from_file_location("_m18", _path)
m18 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m18)

VERSION = "0019_market_layer"
SCENARIO = m18.SCENARIO
PROVENANCE = m18.PROVENANCE
MONTHS = 24

CATEGORY = {
    "85": ("Electrical & electronics", "Copper, plastics, aluminium", "Power distribution"),
    "94": ("Furniture", "Solid wood, MDF", "Residential and office interiors"),
    "09": ("Coffee", "Green robusta/arabica", "Roasting and instant processing"),
    "03": ("Seafood", "Frozen shrimp, fish", "Food service and retail"),
    "61": ("Apparel", "Cotton, polyester knit", "Everyday wear"),
    "62": ("Apparel", "Cotton, denim", "Workwear and fashion"),
    "64": ("Footwear", "Leather, rubber", "Casual and safety shoes"),
}
MATERIAL = {"85": "Copper / plastics", "94": "Wood", "09": "Green coffee",
            "03": "Frozen seafood", "61": "Cotton knit", "62": "Cotton woven",
            "64": "Leather / rubber"}


def _h(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def _has_col(conn, table, col):
    return col in {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _add(conn, table, col, decl):
    if not _has_col(conn, table, col):
        conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, decl))


def _months24(conn):
    row = conn.execute(
        "SELECT MAX(month) FROM trade_records WHERE country_code='VN' AND LENGTH(hs_code)=6"
    ).fetchone()
    if not row or not row[0]:
        return []
    y, m = int(row[0][:4]), int(row[0][5:7])
    out = []
    for i in range(MONTHS - 1, -1, -1):
        t = y * 12 + m - 1 - i
        out.append("%04d-%02d" % (t // 12, t % 12 + 1))
    return out


def _unit_price(conn):
    rows = conn.execute(
        """SELECT hs_code, SUM(amount_usd) / NULLIF(SUM(quantity),0)
           FROM trade_records
           WHERE quantity IS NOT NULL AND quantity > 0 AND amount_usd > 0
             AND LENGTH(hs_code) = 6
           GROUP BY hs_code"""
    ).fetchall()
    return {r[0]: max(float(r[1] or 3.0), 0.05) for r in rows}


def _quantities(conn):
    price = _unit_price(conn)
    rows = conn.execute(
        "SELECT rowid, hs6, import_value_usd FROM market_import_stats WHERE scenario_id=?",
        (SCENARIO,)).fetchall()
    for rowid, hs6, usd in rows:
        p = price.get(hs6) or 3.0
        conn.execute(
            "UPDATE market_import_stats SET import_quantity=?, quantity_unit='kg',"
            " unit_price_usd=? WHERE rowid=?",
            (round(float(usd) / p, 3), round(p, 4), rowid))


def _suppliers(conn):
    """Attach a named supplier whose country matches the origin of the purchase."""
    origins = {}
    for hs6, period, mk, org in conn.execute(
        """SELECT hs6, period, market_country, origin_country
           FROM market_import_stats WHERE scenario_id=? AND origin_country<>'VN'""",
        (SCENARIO,)):
        origins.setdefault((hs6, period, mk), set()).add(org)
    pool = {}
    for eid, cc, name in conn.execute(
        "SELECT entity_id, country_code, display_name_en FROM entities"
        " WHERE entity_type='company' AND country_code IS NOT NULL"):
        pool.setdefault(cc.upper(), []).append((eid, name))
    rows = conn.execute(
        "SELECT purchase_id, buyer_id, hs6, destination_country, period, purchase_amount_usd"
        " FROM buyer_purchases WHERE scenario_id=?", (SCENARIO,)).fetchall()
    named = unknown = 0
    for pid, buyer, hs6, mk, period, amt in rows:
        cands = sorted((origins.get((hs6, period, mk), set()) - {mk}) & set(pool))
        if not cands:
            conn.execute(
                "UPDATE buyer_purchases SET supplier_identity_status='unknown_supplier',"
                " supplier_uid=NULL, supplier_country=NULL WHERE purchase_id=?", (pid,))
            unknown += 1
            continue
        org = cands[_h(pid, "org") % len(cands)]
        ents = pool.get(org.upper()) or []
        if not ents:
            conn.execute(
                "UPDATE buyer_purchases SET supplier_identity_status='unknown_supplier',"
                " supplier_uid=NULL, supplier_country=? WHERE purchase_id=?", (org, pid))
            unknown += 1
            continue
        eid, _name = ents[_h(pid, "ent") % len(ents)]
        conn.execute(
            "UPDATE buyer_purchases SET supplier_identity_status='named_supplier',"
            " supplier_uid=?, supplier_country=? WHERE purchase_id=?", (eid, org, pid))
        named += 1
    return {"named": named, "unknown": unknown}


def _products(conn):
    rows = conn.execute("SELECT hs6, hs_chapter, industry FROM products").fetchall()
    for hs6, chapter, industry in rows:
        cat, material, application = CATEGORY.get(
            chapter, ("Industrial goods", "Mixed", "B2B trade"))
        conn.execute(
            "UPDATE products SET product_category=?, industry_code=?, hs_version=?,"
            " material=?, application=?, product_type=? WHERE hs6=?",
            (cat, industry or "general", "AHTN2022", MATERIAL.get(chapter, material),
             application, "manufactured" if chapter not in ("03", "09") else "primary",
             hs6))
        conn.execute(
            "UPDATE buyer_purchases SET product_id=(SELECT product_id FROM products WHERE hs6=?)"
            " WHERE scenario_id=? AND hs6=? AND product_id IS NULL",
            (hs6, SCENARIO, hs6))


def _dangling_company_products(conn):
    conn.execute(
        "UPDATE company_products SET status='capability_inferred',"
        " provenance='synthetic_curated' WHERE status IS NULL")


def _company_products(conn):
    for eid, pid, hs6 in conn.execute(
        """SELECT cp.entity_id, cp.product_id, p.hs6
           FROM company_products cp JOIN products p ON p.product_id=cp.product_id"""
    ).fetchall():
        exp = conn.execute(
            "SELECT SUM(amount_usd) FROM trade_records WHERE entity_id=? AND hs_code=?"
            " AND amount_usd>0 AND COALESCE(transit_flag,0)=0"
            " AND lower(direction) IN ('e','export')", (eid, hs6)).fetchone()[0]
        imp = conn.execute(
            "SELECT SUM(amount_usd) FROM trade_records WHERE entity_id=? AND hs_code=?"
            " AND amount_usd>0 AND COALESCE(transit_flag,0)=0"
            " AND lower(direction) IN ('i','import')", (eid, hs6)).fetchone()[0]
        role = "exports" if (exp or 0) > 0 else ("imports" if (imp or 0) > 0 else "capability")
        status = "observed_export" if (exp or 0) > 0 else (
            "observed_import" if (imp or 0) > 0 else "capability_inferred")
        conn.execute(
            "UPDATE company_products SET role=?, status=?, provenance=? WHERE entity_id=?"
            " AND product_id=?",
            (role, status, "synthetic_inferred" if status != "capability_inferred" else "synthetic_curated",
             eid, pid))


def up(conn):
    for col, decl in (("import_quantity", "REAL"), ("quantity_unit", "TEXT"),
                      ("unit_price_usd", "REAL")):
        _add(conn, "market_import_stats", col, decl)
    for col, decl in (("supplier_identity_status", "TEXT"), ("product_id", "TEXT"),
                      ("origin_country", "TEXT")):
        _add(conn, "buyer_purchases", col, decl)
    for col, decl in (("product_category", "TEXT"), ("industry_code", "TEXT"),
                      ("hs_version", "TEXT"), ("material", "TEXT"),
                      ("application", "TEXT"), ("product_type", "TEXT")):
        _add(conn, "products", col, decl)
    _add(conn, "company_products", "status", "TEXT")

    months = _months24(conn)
    if months:
        m18._rebuild_market(conn, months)
        m18._rebuild_buyers(conn)
    _quantities(conn)
    _products(conn)
    suppliers = _suppliers(conn)
    _company_products(conn)
    _dangling_company_products(conn)
    return {"months": len(months), "rows": conn.execute(
        "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=?", (SCENARIO,)).fetchone()[0],
        "suppliers": suppliers}


def down(conn):
    conn.execute("DELETE FROM market_import_stats WHERE scenario_id=?", (SCENARIO,))
    conn.execute("DELETE FROM buyer_purchases WHERE scenario_id=?", (SCENARIO,))
