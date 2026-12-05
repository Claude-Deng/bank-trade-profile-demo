"""4.8-A.1 — peer intelligence with explicit country / product / window semantics.

Three dimensions are kept strictly separate:

* ``reporting_country`` — the country that reports the company's exports
  (``trade_records.country_code``, default: the company's own country);
* ``destination`` — the partner market of an export (``partner_country``);
* ``origin_country`` — the origin of an import in ``market_import_stats``.

Every public function returns the window it used (``window.start_month`` /
``window.end_month``) so callers never guess.
"""

import sqlite3

VALID = "t.amount_usd > 0 AND COALESCE(t.transit_flag, 0) = 0"
EXPORT = "lower(t.direction) IN ('e','export')"
IMPORT = "lower(t.direction) IN ('i','import')"
LEVELS = ("hs6", "hs4", "hs2", "industry")
EXACT_PRODUCT_AVAILABLE = False
EXACT_PRODUCT_STATUS = "unavailable"
SUPPORTED_WINDOWS = (6, 12, 18, 24)


def _ensure_row(conn):
    try:
        if conn.row_factory is not sqlite3.Row:
            conn.row_factory = sqlite3.Row
    except Exception:
        pass
    return conn


def _shift(month, delta):
    y, m = int(month[:4]), int(month[5:7])
    t = y * 12 + m - 1 + delta
    return "%04d-%02d" % (t // 12, t % 12 + 1)


def window(conn, months=18, reporting_country="VN"):
    """One explicit window for every peer statistic of one reporting country."""
    _ensure_row(conn)
    if months not in SUPPORTED_WINDOWS:
        raise ValueError("months must be one of %s" % (SUPPORTED_WINDOWS,))
    row = conn.execute(
        "SELECT MAX(month) FROM trade_records WHERE country_code=? AND LENGTH(hs_code)=6"
        " AND amount_usd>0 AND COALESCE(transit_flag,0)=0",
        (reporting_country,)).fetchone()
    end = row[0] if row else None
    if not end:
        return {"reporting_country": reporting_country, "months": months,
                "start_month": None, "end_month": None, "available": False}
    return {"reporting_country": reporting_country, "months": months,
            "start_month": _shift(end, -(months - 1)), "end_month": end,
            "available": True}


def _company(conn, uid):
    _ensure_row(conn)
    return conn.execute(
        "SELECT uid, entity_id, entity_name, industry, country_code, display_name_en"
        " FROM entities WHERE (uid=? OR entity_id=?) AND entity_type='company' LIMIT 1",
        (uid, uid)).fetchone()


def _own_products(conn, entity_id, win):
    return conn.execute(
        """SELECT t.hs_code AS hs6, SUM(t.amount_usd) AS usd,
                  COUNT(DISTINCT t.partner_country) AS markets
           FROM trade_records t
           WHERE t.entity_id=? AND t.country_code=? AND t.month BETWEEN ? AND ?
             AND LENGTH(t.hs_code)=6 AND """ + VALID + " AND " + EXPORT + """
           GROUP BY t.hs_code ORDER BY usd DESC""",
        (entity_id, win["reporting_country"], win["start_month"], win["end_month"])).fetchall()


def _peer_rows(conn, entity_id, win, level, hs6):
    if level == "exact_product":
        return []
    if level == "hs6":
        where, params = "t.hs_code=?", [hs6]
    elif level == "hs4":
        where, params = "substr(t.hs_code,1,4)=?", [hs6[:4]]
    elif level == "hs2":
        where, params = "substr(t.hs_code,1,2)=?", [hs6[:2]]
    else:
        where, params = ("e.industry=(SELECT industry FROM entities WHERE entity_id=?)",
                         [entity_id])
    sql = """SELECT t.entity_id, e.entity_name, e.display_name_en, e.industry,
                    SUM(t.amount_usd) AS usd, COUNT(DISTINCT t.month) AS months,
                    COUNT(DISTINCT t.partner_country) AS markets
             FROM trade_records t JOIN entities e ON e.entity_id=t.entity_id
             WHERE e.entity_type='company' AND e.country_code=?
               AND t.country_code=? AND t.month BETWEEN ? AND ?
               AND LENGTH(t.hs_code)=6 AND t.amount_usd>0
               AND COALESCE(t.transit_flag,0)=0
               AND lower(t.direction) IN ('e','export')
               AND t.entity_id<>? AND """ + where + """
             GROUP BY t.entity_id ORDER BY usd DESC"""
    args = [win["reporting_country"], win["reporting_country"],
            win["start_month"], win["end_month"], entity_id] + params
    return conn.execute(sql, args).fetchall()


def _peer_markets(conn, peer_ids, win, limit=6):
    if not peer_ids:
        return []
    q = ",".join("?" * len(peer_ids))
    rows = conn.execute(
        """SELECT partner_country AS market, COUNT(DISTINCT entity_id) AS peers,
                  SUM(amount_usd) AS usd
           FROM trade_records
           WHERE country_code=? AND entity_id IN (%s) AND month BETWEEN ? AND ?
             AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND lower(direction) IN ('e','export')
           GROUP BY partner_country ORDER BY usd DESC LIMIT ?""" % q,
        [win["reporting_country"]] + peer_ids + [win["start_month"], win["end_month"], limit]
    ).fetchall()
    return [{"market": r["market"], "peers": int(r["peers"]),
             "peer_usd": round(float(r["usd"]), 2)} for r in rows]


def _hs_peers(conn, entity_id, win, limit=400):
    """Entities of the same reporting country exporting any HS6 the company exports."""
    return conn.execute(
        """SELECT DISTINCT t.entity_id FROM trade_records t
           WHERE t.country_code=? AND t.entity_id<>?
             AND t.month BETWEEN ? AND ? AND LENGTH(t.hs_code)=6
             AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0
             AND lower(t.direction) IN ('e','export')
             AND t.hs_code IN (SELECT hs_code FROM trade_records
                               WHERE entity_id=? AND country_code=? AND month BETWEEN ? AND ?
                                 AND amount_usd>0 AND COALESCE(transit_flag,0)=0
                                 AND lower(direction) IN ('e','export')
                                 AND LENGTH(hs_code)=6)
           LIMIT ?""",
        [win["reporting_country"], entity_id, win["start_month"], win["end_month"],
         entity_id, win["reporting_country"], win["start_month"], win["end_month"], limit]
    ).fetchall()


def product_peers(conn, uid, months=18, country=None):
    _ensure_row(conn)
    c = _company(conn, uid)
    if c is None:
        return {}
    country = (country or c["country_code"] or "VN").upper()
    win = window(conn, months, country)
    if not win["available"]:
        return {"entity": {"uid": c["uid"], "entity_id": c["entity_id"]},
                "window": win, "products": [], "insufficient_data": True}
    own = _own_products(conn, c["entity_id"], win)
    products = []
    for p in own:
        hs6 = p["hs6"]
        p6 = _peer_rows(conn, c["entity_id"], win, "hs6", hs6)
        p4 = _peer_rows(conn, c["entity_id"], win, "hs4", hs6)
        p2 = _peer_rows(conn, c["entity_id"], win, "hs2", hs6)
        pi = _peer_rows(conn, c["entity_id"], win, "industry", hs6)
        products.append({
            "hs6": hs6,
            "own_usd": round(float(p["usd"]), 2),
            "own_markets": int(p["markets"]),
            "levels": {
                "exact_product_available": EXACT_PRODUCT_AVAILABLE,
                "exact_product_status": EXACT_PRODUCT_STATUS,
                "exact_product_count": None,
                "hs6": len(p6), "hs4": len(p4), "hs2": len(p2), "industry": len(pi),
            },
            "peer_usd": round(sum(float(r["usd"]) for r in p6), 2),
            "peers": [{"entity_id": r["entity_id"],
                       "name": r["display_name_en"] or r["entity_name"],
                       "industry": r["industry"], "usd": round(float(r["usd"]), 2),
                       "markets": int(r["markets"]), "match_level": "hs6",
                       "match_reason": "same HS6 code (synthetic classification)",
                       "confidence": 0.62, "provenance": "synthetic_inferred"}
                      for r in p6[:12]],
            "top_markets": _peer_markets(conn, [r["entity_id"] for r in p6], win),
        })
    return {"entity": {"uid": c["uid"], "entity_id": c["entity_id"],
                       "name": c["display_name_en"] or c["entity_name"],
                       "industry": c["industry"], "country_code": country},
            "window": win, "products": products,
            "exact_product": {"available": EXACT_PRODUCT_AVAILABLE,
                              "status": EXACT_PRODUCT_STATUS, "count": None},
            "note": "HS6 peers rely on synthetic classification."}


def _demand(conn, entity_id, win, limit_markets=8):
    """Market totals and reporting-origin values for the company's own products."""
    co = win["reporting_country"]
    totals = dict(conn.execute(
        """SELECT s.market_country, SUM(s.import_value_usd)
           FROM market_import_stats s
           JOIN company_products cp ON cp.product_id=(
                 SELECT product_id FROM products WHERE hs6=s.hs6)
           WHERE cp.entity_id=? AND s.period BETWEEN ? AND ?
           GROUP BY 1""",
        (entity_id, win["start_month"], win["end_month"])).fetchall())
    origin = dict(conn.execute(
        """SELECT s.market_country, SUM(s.import_value_usd)
           FROM market_import_stats s
           JOIN company_products cp ON cp.product_id=(
                 SELECT product_id FROM products WHERE hs6=s.hs6)
           WHERE cp.entity_id=? AND s.origin_country=? AND s.period BETWEEN ? AND ?
           GROUP BY 1""",
        (entity_id, co, win["start_month"], win["end_month"])).fetchall())
    return totals, origin


def peer_markets(conn, uid, months=18, country=None):
    _ensure_row(conn)
    c = _company(conn, uid)
    if c is None:
        return {}
    country = (country or c["country_code"] or "VN").upper()
    win = window(conn, months, country)
    if not win["available"]:
        return {"entity": c["uid"], "window": win, "markets": [], "insufficient_data": True}
    own = {r[0] for r in conn.execute(
        """SELECT DISTINCT partner_country FROM trade_records
           WHERE entity_id=? AND country_code=? AND month BETWEEN ? AND ?
             AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND lower(direction) IN ('e','export')""",
        (c["entity_id"], country, win["start_month"], win["end_month"]))}
    peers = [r["entity_id"] for r in _hs_peers(conn, c["entity_id"], win)]
    totals, origin = _demand(conn, c["entity_id"], win)
    peer_stats = {}
    if peers:
        q = ",".join("?" * len(peers))
        for r in conn.execute(
            """SELECT partner_country AS market, COUNT(DISTINCT entity_id) AS peers,
                      SUM(amount_usd) AS usd
               FROM trade_records WHERE country_code=? AND entity_id IN (%s)
                 AND month BETWEEN ? AND ? AND amount_usd>0
                 AND COALESCE(transit_flag,0)=0 AND lower(direction) IN ('e','export')
               GROUP BY partner_country""" % q,
            [country] + peers + [win["start_month"], win["end_month"]]):
            peer_stats[r["market"]] = (int(r["peers"]), round(float(r["usd"]), 2))
    markets = set(totals) | set(peer_stats) | own
    out = []
    for mk in markets:
        pc, pu = peer_stats.get(mk, (0, 0.0))
        out.append({
            "market": mk,
            "status": "existing" if mk in own else "peer_entered" if pc else "none",
            "peer_count": pc, "peer_usd": pu,
            "market_import_usd": round(float(totals.get(mk) or 0), 2),
            "market_origin_usd": round(float(origin.get(mk) or 0), 2),
            "market_import_vn_usd": round(float(origin.get(mk) or 0), 2),
            "reporting_country": country,
        })
    out.sort(key=lambda m: -(m["peer_usd"] + m["market_import_usd"]))
    return {"entity": c["uid"], "window": win, "markets": out}


def whitespace(conn, uid, months=18, country=None):
    """Markets the company has not entered, graded A/B/C/D by evidence."""
    _ensure_row(conn)
    pm = peer_markets(conn, uid, months, country)
    if not pm or pm.get("insufficient_data"):
        return pm or {}
    rows = []
    for m in pm["markets"]:
        if m["status"] == "existing":
            continue
        demand = m["market_import_usd"] > 0
        peers = m["peer_count"] >= 3 and m["peer_usd"] > 0
        if peers and demand:
            code, text = "A", "peers plus market demand"
        elif demand:
            code, text = "B", "market demand, peers thin"
        elif peers:
            code, text = "C", "peers, no market demand"
        else:
            code, text = "D", "weak evidence"
        rows.append({"market": m["market"], "evidence": code, "evidence_text": text,
                     "peer_count": m["peer_count"], "peer_usd": m["peer_usd"],
                     "demand_usd": m["market_import_usd"],
                     "demand_origin_usd": m["market_origin_usd"],
                     "market_import_vn_usd": m["market_origin_usd"],
                     "reporting_country": m["reporting_country"]})
    order = {"A": 0, "B": 1, "C": 2, "D": 3}
    rows.sort(key=lambda r: (order[r["evidence"]], -r["demand_usd"]))
    return {"entity": pm["entity"], "window": pm["window"],
            "window_months": pm["window"]["months"],
            "window_start": pm["window"]["start_month"], "markets": rows,
            "note": "A/B/C/D refer to evidence, not to opportunity size."}
