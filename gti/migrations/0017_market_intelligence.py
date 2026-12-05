"""4.4 — synthetic market-intelligence layer.

Creates four tables that turn the existing company/trade data into a market view:

* ``products``            — product catalogue keyed by HS6, mapped to industries.
* ``company_products``    — which company sells which product.
* ``market_import_stats`` — destination × HS6 × month × origin-country imports.
* ``buyer_purchases``     — buyer-level purchases that are a *sample* of the above.

The generator is deterministic (hash-based, no RNG state) and idempotent: every
row it owns carries ``scenario_id='gti-4.4'`` and is replaced on re-run.
Values are derived from the customs records so the layers agree with each other:

* the Vietnam-origin row of a market/HS/month equals the customs export value of
  that HS to that market in that month;
* total imports = Vietnam value / Vietnam share (share is a scenario parameter);
* buyer purchases never exceed the market value for the same HS and month.
"""

import hashlib
import sqlite3

VERSION = "0017_market_intelligence"
SCENARIO = "gti-4.4"
WINDOW = 18
MARKETS = ("US", "DE", "JP", "KR", "AU", "NL", "CN", "GB")
COMPETITORS = ("CN", "IN", "TH", "ID", "MY", "JP", "KR", "DE", "TW", "US")
PROVENANCE = "synthetic_generated"

DDL = [
    """CREATE TABLE IF NOT EXISTS products (
        product_id TEXT PRIMARY KEY,
        hs6 TEXT NOT NULL,
        hs_chapter TEXT NOT NULL,
        product_name TEXT,
        product_name_en TEXT,
        industry TEXT,
        provenance TEXT NOT NULL,
        scenario_id TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS company_products (
        entity_id TEXT NOT NULL,
        product_id TEXT NOT NULL,
        role TEXT NOT NULL,
        provenance TEXT NOT NULL,
        scenario_id TEXT NOT NULL,
        PRIMARY KEY (entity_id, product_id, role)
    )""",
    """CREATE TABLE IF NOT EXISTS market_import_stats (
        market_country TEXT NOT NULL,
        hs6 TEXT NOT NULL,
        period TEXT NOT NULL,
        origin_country TEXT NOT NULL,
        import_value_usd REAL NOT NULL,
        import_quantity REAL,
        quantity_unit TEXT,
        importer_count INTEGER,
        supplier_country_count INTEGER,
        provenance TEXT NOT NULL,
        scenario_id TEXT NOT NULL,
        PRIMARY KEY (market_country, hs6, period, origin_country)
    )""",
    """CREATE TABLE IF NOT EXISTS buyer_purchases (
        purchase_id TEXT PRIMARY KEY,
        buyer_id TEXT NOT NULL,
        supplier_uid TEXT,
        supplier_country TEXT,
        hs6 TEXT NOT NULL,
        destination_country TEXT,
        period TEXT NOT NULL,
        purchase_amount_usd REAL NOT NULL,
        purchase_quantity REAL,
        quantity_unit TEXT,
        transaction_count INTEGER,
        provenance TEXT NOT NULL,
        scenario_id TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS ix_mis_market_hs ON market_import_stats(market_country, hs6, period)",
    "CREATE INDEX IF NOT EXISTS ix_bp_buyer ON buyer_purchases(buyer_id, hs6)",
    "CREATE INDEX IF NOT EXISTS ix_cp_product ON company_products(product_id)",
]

PRODUCT_NAMES = {
    "09": ("Coffee, tea & spices", "Cà phê, chè và gia vị"),
    "30": ("Pharmaceuticals", "Dược phẩm"),
    "39": ("Plastics", "Chất dẻo"),
    "40": ("Rubber", "Cao su"),
    "61": ("Knitted apparel", "Hàng dệt kim"),
    "62": ("Woven apparel", "Hàng may mặc"),
    "64": ("Footwear", "Giày dép"),
    "73": ("Iron & steel articles", "Sắt thép"),
    "76": ("Aluminium", "Nhôm"),
    "84": ("Machinery", "Máy móc"),
    "85": ("Electrical machinery", "Thiết bị điện"),
    "87": ("Vehicles & parts", "Xe và phụ tùng"),
    "94": ("Furniture", "Nội thất"),
    "95": ("Toys & sports", "Đồ chơi, thể thao"),
}


def _h(*parts):
    return int(hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12], 16)


def _months(conn):
    rows = conn.execute(
        "SELECT DISTINCT month FROM trade_records WHERE country_code='VN' AND month IS NOT NULL "
        "ORDER BY month DESC LIMIT ?", (WINDOW,)).fetchall()
    return sorted(r[0] for r in rows)


def _hs6(conn):
    return [r[0] for r in conn.execute(
        "SELECT hs_code FROM trade_records WHERE country_code='VN' AND LENGTH(hs_code)=6 "
        "GROUP BY hs_code ORDER BY SUM(amount_usd) DESC LIMIT 26")]


def _products(conn):
    conn.execute("DELETE FROM products WHERE scenario_id=?", (SCENARIO,))
    conn.execute("DELETE FROM company_products WHERE scenario_id=?", (SCENARIO,))
    rows = conn.execute(
        """SELECT t.hs_code, t.hs_chapter, MAX(e.industry) AS industry, SUM(t.amount_usd) v
           FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
           WHERE t.country_code='VN' AND LENGTH(t.hs_code)=6
             AND t.amount_usd > 0 AND t.transit_flag = 0
           GROUP BY t.hs_code, t.hs_chapter ORDER BY v DESC LIMIT 26""").fetchall()
    products = []
    for r in rows:
        en, vi = PRODUCT_NAMES.get(r["hs_chapter"], ("Product " + r["hs_code"], "产品 " + r["hs_code"]))
        pid = "P" + r["hs_code"]
        conn.execute(
            "INSERT OR REPLACE INTO products (product_id, hs6, hs_chapter, product_name, product_name_en,"
            " industry, provenance, scenario_id) VALUES (?,?,?,?,?,?,?,?)",
            (pid, r["hs_code"], r["hs_chapter"], vi, en, r["industry"], PROVENANCE, SCENARIO))
        products.append((pid, r["hs_code"], r["hs_chapter"]))
    # company -> product mapping, from that company's own strongest HS6 codes
    for ent in conn.execute(
            "SELECT entity_id FROM entities WHERE country_code='VN' AND entity_type='company'"):
        top = conn.execute(
            """SELECT hs_code, SUM(amount_usd) v FROM trade_records
               WHERE entity_id=? AND LENGTH(hs_code)=6 AND amount_usd>0 AND transit_flag=0
               GROUP BY hs_code ORDER BY v DESC LIMIT 4""", (ent["entity_id"],)).fetchall()
        for r in top:
            conn.execute(
                "INSERT OR REPLACE INTO company_products VALUES (?,?,?,?,?)",
                (ent["entity_id"], "P" + r["hs_code"], "seller", PROVENANCE, SCENARIO))
    return {"products": len(products)}


def _market_stats(conn, months):
    conn.execute("DELETE FROM market_import_stats WHERE scenario_id=?", (SCENARIO,))
    if not months:
        return {"rows": 0}
    made = 0
    for market in MARKETS:
        rows = conn.execute(
            """SELECT hs_code, month, SUM(amount_usd) v FROM trade_records
               WHERE country_code='VN' AND partner_country=? AND month>=? AND LENGTH(hs_code)=6
                 AND amount_usd>0 AND transit_flag=0 AND lower(direction) IN ('e','export')
               GROUP BY hs_code, month""", (market, months[0])).fetchall()
        by_hs = {}
        for r in rows:
            by_hs.setdefault(r["hs_code"], {})[r["month"]] = float(r["v"])
        for hs6, per_month in by_hs.items():
            share = 0.18 + (0.20 * (_h(market, hs6, "share") % 1000) / 1000.0)
            pool = [c for c in COMPETITORS if c not in (market, "VN")]
            others = [pool[_h(market, hs6, i) % len(pool)] for i in range(3 + _h(market, hs6, "n") % 2)]
            others = list(dict.fromkeys([c for c in others if c not in (market,)]))[:4]
            weights = [1 + _h(market, hs6, c) % 100 for c in others]
            wsum = sum(weights) or 1
            for month, vn in per_month.items():
                total = vn / share
                rest = total - vn
                conn.execute(
                    "INSERT OR REPLACE INTO market_import_stats VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (market, hs6, month, "VN", round(vn, 2), None, "kg",
                     2 + _h(market, hs6, month) % 9, 1 + len(others), PROVENANCE, SCENARIO))
                for c, w in zip(others, weights):
                    conn.execute(
                        "INSERT OR REPLACE INTO market_import_stats VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (market, hs6, month, c, round(rest * w / wsum, 2), None, "kg",
                         3 + _h(c, hs6, month) % 11, 1 + len(others), PROVENANCE, SCENARIO))
                made += 1 + len(others)
    return {"stat_rows": made, "markets": len(MARKETS)}


def _buyer_purchases(conn, months):
    conn.execute("DELETE FROM buyer_purchases WHERE scenario_id=?", (SCENARIO,))
    made = 0
    buyers = conn.execute("SELECT buyer_id, country_code FROM buyers").fetchall()
    products = [r[0] for r in conn.execute("SELECT hs6 FROM products")] or ["847130"]
    for b in buyers:
        dest = b["country_code"] or "US"
        n_hs = 1 + _h(b["buyer_id"], "n") % 3
        picks = [products[_h(b["buyer_id"], i) % len(products)] for i in range(n_hs)]
        for hs6 in dict.fromkeys(picks):
            for month in months[-(6 + _h(b["buyer_id"], hs6) % 10):]:
                if _h(b["buyer_id"], hs6, month) % 3 == 0:
                    continue
                market = conn.execute(
                    "SELECT SUM(import_value_usd) FROM market_import_stats "
                    "WHERE market_country=? AND hs6=? AND period=?",
                    (dest, hs6, month)).fetchone()[0]
                if not market:
                    continue
                share = 0.004 + (_h(b["buyer_id"], hs6, month) % 90) / 10000.0
                origin = ("VN", "VN", "CN", "IN", "TH", "JP")[_h(b["buyer_id"], hs6) % 6]
                conn.execute(
                    "INSERT OR REPLACE INTO buyer_purchases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    ("BP" + hashlib.sha1(f"{b['buyer_id']}|{hs6}|{month}".encode()).hexdigest()[:12],
                     b["buyer_id"], None, origin, hs6, dest, month,
                     round(float(market) * share, 2), None, "kg",
                     1 + _h(b["buyer_id"], month) % 3, PROVENANCE, SCENARIO))
                made += 1
    return {"buyer_rows": made, "buyers": len(buyers)}


def up(conn):
    for stmt in DDL:
        conn.execute(stmt)
    months = _months(conn)
    stats = {"products": _products(conn), "market": _market_stats(conn, months),
             "buyers": _buyer_purchases(conn, months)}
    stats["months"] = [months[0], months[-1]] if months else []
    return stats


def down(conn):
    for t in ("buyer_purchases", "market_import_stats", "company_products", "products"):
        conn.execute("DROP TABLE IF EXISTS " + t)
