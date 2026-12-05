"""4.5 — product-level peer intelligence.
Everything here is computed from ``trade_records`` (company exports) and the
4.4 market tables. The rules are intentionally explicit:

* matching levels: exact product (same HS6 and the company sells it), HS6, HS4,
  HS2 and industry;
* a company is never its own peer;
* every statistic uses one window (default 18 months) and one validity filter
  (positive USD, non-transit, export direction).
"""

import sqlite3


def _ensure_row(conn):
    try:
        if conn.row_factory is not sqlite3.Row:
            conn.row_factory = sqlite3.Row
    except Exception:
        pass
    return conn


VALID = "t.amount_usd > 0 AND COALESCE(t.transit_flag, 0) = 0"
EXPORT = "lower(t.direction) IN ('e','export')"
LEVELS = ("hs6", "hs4", "hs2", "industry")
EXACT_PRODUCT_AVAILABLE = False  # needs a verified catalogue match, not HS6


def _window_start(conn, months, country="VN"):
    _ensure_row(conn)
    row = conn.execute(
        "SELECT MAX(month) FROM trade_records WHERE country_code = ? "
        "AND LENGTH(hs_code) = 6",
        (country,),
    ).fetchone()
    latest = row[0] if row else None
    if not latest:
        return None
    y, m = int(latest[:4]), int(latest[5:7])
    total = y * 12 + m - 1 - (months - 1)
    return "%04d-%02d" % (total // 12, total % 12 + 1)


def _company(conn, uid):
    _ensure_row(conn)
    return conn.execute(
        "SELECT uid, entity_id, entity_name, industry, country_code, display_name_en "
        "FROM entities WHERE (uid = ? OR entity_id = ?) AND entity_type = 'company' LIMIT 1",
        (uid, uid)).fetchone()


def _own_products(conn, entity_id, start, country="VN"):
    _ensure_row(conn)
    return conn.execute(
        """SELECT t.hs_code AS hs6, SUM(t.amount_usd) AS usd, COUNT(DISTINCT t.partner_country) AS markets
           FROM trade_records t
           WHERE t.entity_id = ? AND t.country_code = ? AND t.month >= ?
             AND LENGTH(t.hs_code) = 6 AND """ + VALID + " AND " + EXPORT + """
           GROUP BY t.hs_code ORDER BY usd DESC""", (entity_id, country, start)).fetchall()


def _peer_rows(conn, entity_id, start, level, hs, country="VN"):
    _ensure_row(conn)
    """Companies (other than self) exporting the same product slice."""
    if level == "exact_product":
        return []
    if level == "hs6":
        where, params = "t.hs_code = ?", [hs]
    elif level == "hs4":
        where, params = "substr(t.hs_code,1,4) = ?", [hs[:4]]
    elif level == "hs2":
        where, params = "substr(t.hs_code,1,2) = ?", [hs[:2]]
    else:
        where, params = "e.industry = (SELECT industry FROM entities WHERE entity_id = ?)", [entity_id]
    sql = """SELECT t.entity_id, e.entity_name, e.display_name_en, e.industry,
                    SUM(t.amount_usd) AS usd, COUNT(DISTINCT t.month) AS months,
                    COUNT(DISTINCT t.partner_country) AS markets
             FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
             WHERE e.entity_type = 'company' AND e.country_code = ?
               AND t.month >= ? AND LENGTH(t.hs_code) = 6
               AND t.amount_usd > 0 AND COALESCE(t.transit_flag,0) = 0
               AND lower(t.direction) IN ('e','export')
               AND t.entity_id <> ? AND """ + where + """
             GROUP BY t.entity_id ORDER BY usd DESC"""
    return conn.execute(sql, [country, start, entity_id] + params).fetchall()


def product_peers(conn, uid, months=18, country=None):
    _ensure_row(conn)
    c = _company(conn, uid)
    if c is None:
        return {}
    country = (country or c["country_code"] or "VN").upper()
    start = _window_start(conn, months, country)
    own = _own_products(conn, c["entity_id"], start, country)
    products = []
    for p in own:
        hs6 = p["hs6"]
        peers6 = _peer_rows(conn, c["entity_id"], start, "hs6", hs6, country)
        peers4 = _peer_rows(conn, c["entity_id"], start, "hs4", hs6, country)
        peers2 = _peer_rows(conn, c["entity_id"], start, "hs2", hs6, country)
        peers_i = _peer_rows(conn, c["entity_id"], start, "industry", hs6, country)
        products.append({
            "hs6": hs6,
            "own_usd": round(float(p["usd"]), 2),
            "own_markets": int(p["markets"]),
            "levels": {
                "exact_product": 0,
                "hs6": len(peers6),
                "hs4": len(peers4),
                "hs2": len(peers2),
                "industry": len(peers_i),
            },
            "peer_usd": round(sum(float(r["usd"]) for r in peers6), 2),
            "peers": [{"entity_id": r["entity_id"], "name": r["display_name_en"] or r["entity_name"],
                       "industry": r["industry"], "usd": round(float(r["usd"]), 2),
                       "markets": int(r["markets"]), "match_level": "hs6",
                       "match_reason": "same HS6 code (synthetic classification)",
                       "confidence": 0.62, "provenance": "synthetic_inferred"} for r in peers6[:12]],
            "top_markets": _peer_markets(conn, [r["entity_id"] for r in peers6], start),
        })
    return {"entity": {"uid": c["uid"], "entity_id": c["entity_id"],
                       "name": c["display_name_en"] or c["entity_name"], "industry": c["industry"]},
            "window_months": months, "window_start": start,
            "products": products, "note": "HS6 peers rely on synthetic classification."}


def _peer_markets(conn, peer_ids, start, limit=6):
    _ensure_row(conn)
    if not peer_ids:
        return []
    q = ",".join("?" * len(peer_ids))
    rows = conn.execute(
        """SELECT partner_country AS market, COUNT(DISTINCT entity_id) AS peers,
                  SUM(amount_usd) AS usd
           FROM trade_records
           WHERE country_code='VN' AND entity_id IN (%s) AND month >= ?
             AND amount_usd > 0 AND COALESCE(transit_flag,0) = 0
             AND lower(direction) IN ('e','export')
           GROUP BY partner_country ORDER BY usd DESC LIMIT ?""" % q,
        peer_ids + [start, limit]).fetchall()
    return [{"market": r["market"], "peers": int(r["peers"]), "peer_usd": round(float(r["usd"]), 2)}
            for r in rows]


def _hs_peers(conn, entity_id, start, limit=400):
    _ensure_row(conn)
    """Entities exporting any HS6 the company itself exports."""
    return conn.execute(
        """SELECT DISTINCT t.entity_id FROM trade_records t
           WHERE t.country_code = 'VN' AND t.entity_id <> ?
             AND t.month >= ? AND LENGTH(t.hs_code) = 6
             AND t.amount_usd > 0 AND COALESCE(t.transit_flag,0) = 0
             AND lower(t.direction) IN ('e','export')
             AND t.hs_code IN (SELECT hs_code FROM trade_records
                               WHERE entity_id = ? AND country_code='VN' AND month >= ?
                                 AND amount_usd > 0 AND COALESCE(transit_flag,0)=0
                                 AND lower(direction) IN ('e','export')
                                 AND LENGTH(hs_code) = 6)
           LIMIT ?""",
        (entity_id, start, entity_id, start, limit)).fetchall()


def peer_markets(conn, uid, months=18, country=None):
    _ensure_row(conn)
    c = _company(conn, uid)
    if c is None:
        return {}
    start = _window_start(conn, months)
    own = {r[0] for r in conn.execute(
        """SELECT DISTINCT partner_country FROM trade_records
           WHERE entity_id=? AND month>=? AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND lower(direction) IN ('e','export')""", (c["entity_id"], start))}
    peer_ids = [r["entity_id"] for r in _hs_peers(conn, c["entity_id"], start)]
    if not peer_ids:
        return {"entity": c["uid"], "markets": [], "window_months": months, "window_start": start}
    q = ",".join("?" * len(peer_ids))
    rows = conn.execute(
        """SELECT partner_country AS market, COUNT(DISTINCT entity_id) AS peers,
                  SUM(amount_usd) AS usd
           FROM trade_records WHERE country_code='VN' AND entity_id IN (%s)
             AND month >= ? AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND lower(direction) IN ('e','export')
           GROUP BY partner_country ORDER BY usd DESC""" % q,
        peer_ids + [start]).fetchall()
    out = []
    for r in rows:
        stats = conn.execute(
            """SELECT SUM(import_value_usd) AS v, COUNT(DISTINCT period) AS months
               FROM market_import_stats WHERE market_country=? AND origin_country='VN'""",
            (r["market"],)).fetchone()
        out.append({
            "market": r["market"], "status": "existing" if r["market"] in own else "peer_entered",
            "peer_count": int(r["peers"]), "peer_usd": round(float(r["usd"]), 2),
            "market_import_vn_usd": round(float(stats["v"] or 0), 2) if stats else 0.0,
            "market_months": int(stats["months"] or 0) if stats else 0,
        })
    return {"entity": c["uid"], "window_months": months, "window_start": start, "markets": out}


def whitespace(conn, uid, months=18):
    _ensure_row(conn)
    """Classify markets the company has not entered (A/B/C/D evidence levels)."""
    pm = peer_markets(conn, uid, months)
    if not pm:
        return {}
    seen = {m["market"] for m in pm["markets"]}
    start = pm.get("window_start") or _window_start(conn, months)
    row_eid = conn.execute("SELECT entity_id FROM entities WHERE uid=?", (uid,)).fetchone()
    eid = row_eid[0] if row_eid else uid
    totals = dict(conn.execute(
        """SELECT s.market_country, SUM(s.import_value_usd) v
           FROM market_import_stats s
           JOIN company_products cp ON cp.product_id = (
                 SELECT product_id FROM products WHERE hs6 = s.hs6)
           WHERE cp.entity_id = ? AND s.period >= ?
           GROUP BY 1""",
        (eid, start),
    ).fetchall())
    vn = dict(conn.execute(
        """SELECT s.market_country, SUM(s.import_value_usd) v
           FROM market_import_stats s
           JOIN company_products cp ON cp.product_id = (
                 SELECT product_id FROM products WHERE hs6 = s.hs6)
           WHERE cp.entity_id = ? AND s.origin_country = 'VN' AND s.period >= ?
           GROUP BY 1""",
        (eid, start),
    ).fetchall())
    extra = [{"market": mk, "status": "none", "peer_count": 0, "peer_usd": 0.0,
              "market_import_vn_usd": float(vn.get(mk) or 0)} for mk in totals if mk not in seen]
    rows = []
    for m in list(pm["markets"]) + extra:
        if m["status"] == "existing":
            continue
        demand_usd = float(totals.get(m["market"], 0) or 0)
        demand = demand_usd > 0
        peers = m["peer_count"] >= 3 and m["peer_usd"] > 0
        if peers and demand:
            code, text = "A", "peers plus origin demand"
        elif demand:
            code, text = "B", "origin demand, peers thin"
        elif peers:
            code, text = "C", "peers, no origin demand data"
        else:
            code, text = "D", "weak evidence"
        rows.append({"market": m["market"], "evidence": code, "evidence_text": text,
                     "peer_count": m["peer_count"], "peer_usd": m["peer_usd"],
                     "demand_usd": demand_usd,
                     "demand_vn_usd": float(m.get("market_import_vn_usd") or 0)})
    order = {"A": 0, "B": 1, "C": 2, "D": 3}
    rows.sort(key=lambda r: (order[r["evidence"]], -r["peer_usd"]))
    return {"entity": pm["entity"], "window_months": months, "markets": rows,
            "note": "A/B/C/D refer to evidence, not to opportunity size."}
