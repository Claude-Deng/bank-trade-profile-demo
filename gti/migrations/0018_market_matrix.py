"""4.8-A — full market demand matrix, buyer integrity, product catalogue.

Rebuilds ``market_import_stats`` and ``buyer_purchases`` so that demand exists for
every (market, HS6, month) combination, not only where Vietnam already exports.
All rows are synthetic and carry scenario ``gti-4.8``.

Rules
-----
* months: the same 18-month window as 4.4 (latest VN export month going back).
* for a combination where VN exports exist, the VN-origin row keeps the real
  customs amount and the total is ``vn / share`` (share 0.18-0.38);
* where VN does not export, the total is modelled from the market's own monthly
  import mass and the product weight, with a deterministic trend + seasonality;
* origin rows always sum to the total, VN-origin is never negative;
* buyer purchases are sampled only for buyers located in the destination market,
  bounded by the market/hs/month import total.
"""
import calendar
import hashlib
import sqlite3

VERSION = "0018_market_matrix"
SCENARIO = "gti-4.8"
WINDOW = 18
PROVENANCE = "synthetic_generated"

MARKETS = ("US", "DE", "JP", "CN", "KR", "AU", "NL", "IN")
COMPETITORS = ("CN", "DE", "US", "JP", "KR", "TW", "IN", "TH", "MY", "ID")
TRENDS = (-0.12, -0.06, 0.0, 0.05, 0.12, 0.22)

CATALOGUE = {
    "854442": ("AC/DC Power Supply Modules", "Insulated conductors with connectors"),
    "850440": ("Industrial Power Conversion Units", "Static converters, power supplies"),
    "940360": ("Solid Wood Dining Tables", "Wooden furniture for dining rooms"),
    "940330": ("Commercial Office Furniture", "Wooden office furniture"),
    "090111": ("Green Coffee Beans", "Coffee, not roasted, not decaffeinated"),
    "090121": ("Roasted Coffee Beans", "Coffee, roasted, not decaffeinated"),
    "030617": ("Frozen Shrimp", "Frozen shrimps and prawns"),
    "030471": ("Frozen Fish Fillets", "Frozen fish fillets"),
    "610910": ("Cotton Knit T-Shirts", "T-shirts, singlets, cotton, knitted"),
    "620342": ("Men's Cotton Trousers", "Men's trousers, cotton"),
    "640399": ("Leather Footwear", "Footwear with leather uppers"),
    "940169": ("Wooden Seats", "Seats with wooden frames"),
}


def _h(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def _months(conn):
    row = conn.execute(
        "SELECT MAX(month) FROM trade_records WHERE country_code='VN' AND LENGTH(hs_code)=6"
    ).fetchone()
    latest = row[0] if row else None
    if not latest:
        return []
    y, m = int(latest[:4]), int(latest[5:7])
    out = []
    for i in range(WINDOW - 1, -1, -1):
        t = y * 12 + m - 1 - i
        out.append("%04d-%02d" % (t // 12, t % 12 + 1))
    return out


def _products(conn):
    rows = conn.execute("SELECT hs6, industry FROM products ORDER BY hs6").fetchall()
    return [(r[0], r[1]) for r in rows]


def _catalogue(conn):
    rows = conn.execute("SELECT hs6, industry, product_name_en FROM products").fetchall()
    for hs6, industry, name_en in rows:
        if hs6 in CATALOGUE:
            name, desc = CATALOGUE[hs6]
        else:
            name = name_en or ("HS %s products" % hs6)
            desc = "Synthetic HS6 product in %s, generated for demo analysis" % (industry or "trade")
        conn.execute(
            "UPDATE products SET product_name_en=?, product_description=? WHERE hs6=?",
            (name, desc, hs6),
        )


def _market_mass(conn, months):
    """Monthly import mass per market from the existing rows (fallback: average)."""
    mass = {}
    for mk in MARKETS:
        rows = conn.execute(
            "SELECT period, SUM(import_value_usd) v FROM market_import_stats "
            "WHERE market_country=? GROUP BY period",
            (mk,),
        ).fetchall()
        per = {r[0]: float(r[1] or 0) for r in rows}
        vals = [v for v in per.values() if v > 0]
        avg = sum(vals) / len(vals) if vals else 0.0
        mass[mk] = {m: (per.get(m) or avg) for m in months}
    known = [v for mk in MARKETS for v in mass[mk].values() if v > 0]
    fallback = sum(known) / len(known) if known else 0.0
    for mk in MARKETS:
        for m in months:
            if not mass[mk].get(m):
                mass[mk][m] = fallback
    return mass


def _product_weight(conn, products):
    rows = conn.execute(
        "SELECT hs6, SUM(import_value_usd) v FROM market_import_stats GROUP BY hs6"
    ).fetchall()
    per = {r[0]: float(r[1] or 0) for r in rows}
    total = sum(per.values()) or 1.0
    return {hs: max(per.get(hs, 0.0) / total, 0.0005) for hs, _ in products}


def _trend_factor(market, hs6, idx, total_months):
    trend = TRENDS[_h(market, hs6, "trend") % len(TRENDS)]
    year = idx / 12.0
    seasonal = 1.0 + 0.06 * ((idx * 2 + _h(market, hs6, "phase") % 12) % 12 - 6) / 6.0
    noise = 1.0 + ((_h(market, hs6, idx, "n") % 1000) / 1000.0 - 0.5) * 0.10
    return (1.0 + trend) ** year * seasonal * noise


def _origins(market, hs6, month, total, vn):
    """Split the total between VN (fixed) and competitors; rows sum exactly."""
    pool = [c for c in COMPETITORS if c not in (market, "VN")]
    picks = []
    for i in range(4):
        c = pool[_h(market, hs6, month, "c", i) % len(pool)]
        if c not in picks:
            picks.append(c)
    rest = max(total - vn, 0.0)
    weights = [1.0 + (_h(market, hs6, month, "w", c) % 100) / 100.0 for c in picks]
    wsum = sum(weights) or 1.0
    rows = [(market, hs6, month, "VN", round(max(vn, 0.0), 2), PROVENANCE)]
    vals = [round(rest * w / wsum, 2) for w in weights]
    diff = round(rest - sum(vals), 2)
    vals[-1] = max(round(vals[-1] + diff, 2), 0.0)
    if sum(vals) > rest:
        vals[-1] = max(round(rest - sum(vals[:-1]), 2), 0.0)
    for c, val in zip(picks, vals):
        rows.append((market, hs6, month, c, val, PROVENANCE))
    return rows


def _rebuild_market(conn, months):
    products = _products(conn)
    mass = _market_mass(conn, months)
    weight = _product_weight(conn, products)
    vn = {}
    for r in conn.execute(
        "SELECT partner_country, hs_code, month, SUM(amount_usd) v FROM trade_records "
        "WHERE country_code='VN' AND LENGTH(hs_code)=6 AND amount_usd>0 "
        "AND COALESCE(transit_flag,0)=0 AND lower(direction) IN ('e','export') "
        "GROUP BY partner_country, hs_code, month"
    ):
        vn[(r[0], r[1], r[2])] = float(r[3] or 0)

    conn.execute("DELETE FROM market_import_stats WHERE scenario_id IN ('gti-4.4', ?)", (SCENARIO,))
    rows = []
    for mk in MARKETS:
        for hs6, _ind in products:
            for idx, month in enumerate(months):
                actual = vn.get((mk, hs6, month), 0.0)
                modelled = mass[mk][month] * weight[hs6] * _trend_factor(mk, hs6, idx, len(months))
                if actual > 0:
                    share = 0.18 + (0.20 * (_h(mk, hs6, "share") % 1000) / 1000.0)
                    total = actual / share
                else:
                    total = modelled
                total = max(total, actual, 0.0)
                if total <= 0:
                    continue
                rows.extend(_origins(mk, hs6, month, total, actual))
    conn.executemany(
        "INSERT INTO market_import_stats (market_country, hs6, period, origin_country,"
        " import_value_usd, provenance, scenario_id) VALUES (?,?,?,?,?,?,?)",
        [r + (SCENARIO,) for r in rows],
    )
    return rows


def _buyers_in_market(conn, market):
    return [r[0] for r in conn.execute(
        "SELECT buyer_id FROM buyers WHERE country_code=? ORDER BY buyer_id", (market,)
    )]


def _rebuild_buyers(conn):
    conn.execute("DELETE FROM buyer_purchases WHERE scenario_id IN ('gti-4.4', ?)", (SCENARIO,))
    totals = {}
    for r in conn.execute(
        "SELECT market_country, hs6, period, SUM(import_value_usd) v FROM market_import_stats "
        "WHERE scenario_id=? GROUP BY 1,2,3", (SCENARIO,)
    ):
        totals[(r[0], r[1], r[2])] = float(r[3] or 0)
    rows = []
    made = 0
    for (mk, hs6, month), total in sorted(totals.items()):
        pool = _buyers_in_market(conn, mk)
        if not pool or total <= 0:
            continue
        n = 2 + _h(mk, hs6, month, "nb") % 3
        picks = [pool[_h(mk, hs6, month, "b", i) % len(pool)] for i in range(n)]
        picks = list(dict.fromkeys(picks))[:3]
        budget = total * (0.06 + (_h(mk, hs6, month, "pct") % 90) / 1000.0)
        share = [1.0 + (_h(mk, hs6, month, "s", b) % 80) / 100.0 for b in picks]
        wsum = sum(share) or 1.0
        acc = 0.0
        for i, b in enumerate(picks):
            amt = round(budget - acc, 2) if i == len(picks) - 1 else round(budget * share[i] / wsum, 2)
            acc += amt
            if amt <= 0:
                continue
            made += 1
            rows.append((
                "PB%s-%s-%s-%02d" % (hs6[:4], month.replace("-", ""), mk, i),
                b, None, None, hs6, mk, month, amt,
                round(amt / (3.0 + _h(b, hs6) % 20), 2), "kg", 1 + _h(b, hs6, month) % 4,
                PROVENANCE, SCENARIO,
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO buyer_purchases (purchase_id, buyer_id, supplier_uid,"
        " supplier_country, hs6, destination_country, period, purchase_amount_usd,"
        " purchase_quantity, quantity_unit, transaction_count, provenance, scenario_id)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return made


def up(conn):
    cols = {r[1] for r in conn.execute("PRAGMA table_info(products)")}
    if "product_description" not in cols:
        conn.execute("ALTER TABLE products ADD COLUMN product_description TEXT")
    _catalogue(conn)
    months = _months(conn)
    if not months:
        return {"markets": 0, "buyers": 0}
    rows = _rebuild_market(conn, months)
    buyers = _rebuild_buyers(conn)
    return {"markets": len(rows), "buyers": buyers}


def down(conn):
    conn.execute("DELETE FROM market_import_stats WHERE scenario_id=?", (SCENARIO,))
    conn.execute("DELETE FROM buyer_purchases WHERE scenario_id=?", (SCENARIO,))
