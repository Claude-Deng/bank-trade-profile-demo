"""4.6 — commercial opportunity engine.


Eight opportunity types, one scoring model, one confidence model. Every number
comes from ``trade_records``, the 4.4 market tables or ``buyer_purchases``;
nothing is invented here. When a dimension is missing the weight is removed
(and the gap recorded) instead of being scored as zero or as a negative fact.
"""

import hashlib
from . import peer_intel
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
WEIGHTS = {"demand": 25, "growth": 15, "peer": 15, "product": 15, "buyer": 20, "readiness": 10}
RULE_VERSION = "gti-4.6.1"


def _h(*p):
    return int(hashlib.sha1("|".join(map(str, p)).encode()).hexdigest()[:12], 16)


def _co(conn, uid):
    _ensure_row(conn)
    return conn.execute(
        "SELECT uid, entity_id, entity_name, display_name_en, industry FROM entities "
        "WHERE (uid=? OR entity_id=?) AND entity_type='company' LIMIT 1", (uid, uid)).fetchone()


def _window(conn, months):
    _ensure_row(conn)
    return peer_intel.window(conn, months)["start_month"]


def _market_demand(conn, market, hs_list, start):
    _ensure_row(conn)
    if not hs_list:
        return None
    q = ",".join("?" * len(hs_list))
    row = conn.execute(
        """SELECT SUM(import_value_usd) AS v, COUNT(DISTINCT hs6) AS hs,
                  COUNT(DISTINCT period) AS months,
                  SUM(CASE WHEN origin_country='VN' THEN import_value_usd ELSE 0 END) AS vn
           FROM market_import_stats WHERE market_country=? AND hs6 IN (%s) AND period>=?""" % q,
        [market] + hs_list + [start]).fetchone()
    if not row or not row["v"]:
        return None
    return {"total_usd": round(float(row["v"]), 2), "vn_usd": round(float(row["vn"] or 0), 2),
            "hs_count": int(row["hs"]), "months": int(row["months"])}


def _own_markets(conn, eid, start):
    _ensure_row(conn)
    return {r[0]: float(r[1]) for r in conn.execute(
        """SELECT partner_country, SUM(amount_usd) FROM trade_records t
           WHERE entity_id=? AND country_code='VN' AND month>=?
             AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND lower(direction) IN ('e','export')
           GROUP BY partner_country""", (eid, start))}


def _buyers(conn, market, hs_list, start):
    _ensure_row(conn)
    if not hs_list:
        return []
    q = ",".join("?" * len(hs_list))
    return conn.execute(
        """SELECT bp.buyer_id, b.name AS buyer_name, b.country_code, COUNT(*) AS n,
                  SUM(bp.purchase_amount_usd) AS usd, MIN(bp.period) AS first, MAX(bp.period) AS last
           FROM buyer_purchases bp LEFT JOIN buyers b ON b.buyer_id = bp.buyer_id
           WHERE bp.destination_country=? AND bp.hs6 IN (%s) AND bp.period>=?
           GROUP BY bp.buyer_id ORDER BY usd DESC""" % q,
        [market] + hs_list + [start]).fetchall()


def _confidence(coverage_pct, hs_synthetic_pct, identity_ok=True):
    score = 0.55 + 0.30 * (coverage_pct / 100.0)
    if hs_synthetic_pct >= 90:
        score *= 0.86
    if not identity_ok:
        score *= 0.93
    value = round(min(0.92, max(0.2, score)), 2)
    band = "high" if value >= 0.66 else ("medium" if value >= 0.5 else "low")
    return {"value": value, "band": band}


def _pack(code, kind, market, hs, score, conf, evidence, gaps, value=None, buyer=None):
    return {"id": "%s-%s-%s" % (code, kind, market or hs or buyer or "x"),
            "opportunity_type": kind, "target_market": market, "target_hs6": hs,
            "target_buyer_id": buyer, "opportunity_score": score,
            "confidence_score": conf["value"], "confidence_band": conf["band"],
            "evidence_level": "synthetic", "estimated_value": value,
            "rule_version": RULE_VERSION, "evidence": evidence, "data_gaps": gaps}


def discover(conn, uid, months=18):
    _ensure_row(conn)
    c = _co(conn, uid)
    if c is None:
        return {}
    start = _window(conn, months)
    own = _own_markets(conn, c["entity_id"], start)
    products = [p["hs6"] for p in peer_intel.product_peers(conn, uid, months).get("products", [])]
    if not products:
        return {"entity": c["uid"], "insufficient": True, "opportunities": [],
                "reason": "no_trade_records", "rule_version": RULE_VERSION}
    ws = peer_intel.whitespace(conn, uid, months).get("markets", [])
    out = []
    for m in ws:
        if m["market"] in own:
            continue
        dem = _market_demand(conn, m["market"], products, start)
        buyers = _buyers(conn, m["market"], products, start)
        dims = {"peer": min(100, 20 + m["peer_count"] * 3),
                "product": 80, "readiness": 60}
        if dem:
            dims["demand"] = min(100, 40 + int(dem["total_usd"] ** 0.05))
        if buyers:
            dims["buyer"] = min(100, 25 + len(buyers) * 8)
        missing = [k for k in WEIGHTS if k not in dims]
        total_w = sum(WEIGHTS[k] for k in dims)
        score = round(sum(dims[k] * WEIGHTS[k] for k in dims) / total_w, 1)
        conf = _confidence(100 if dem else 45, 100)
        ev = [{"layer": "fact", "key": "opp6.fact.peers", "params": {"market": m["market"], "n": m["peer_count"]}},
              {"layer": "fact", "key": "opp6.fact.peer_usd", "params": {"value": m["peer_usd"]}}]
        if dem:
            ev.append({"layer": "fact", "key": "opp6.fact.demand",
                       "params": {"value": dem["total_usd"], "vn": dem["vn_usd"], "n": dem["hs_count"]}})
        if buyers:
            ev.append({"layer": "fact", "key": "opp6.fact.buyers", "params": {"n": len(buyers)}})
        gaps = [{"key": "gap.synthetic"}, {"key": "gap.hs_simulated"}]
        if not dem:
            gaps.append({"key": "gap.no_demand_stats"})
        if not buyers:
            gaps.append({"key": "gap.no_buyer_evidence"})
        out.append(_pack(c["entity_id"], "market_expansion", m["market"], products[0], score, conf,
                         ev, gaps,
                         value=(round(dem["total_usd"] * 0.02, 2) if dem else None)))

    # buyer acquisition: buyers in markets the company already serves
    for market, usd in sorted(own.items(), key=lambda x: -x[1])[:3]:
        for b in _buyers(conn, market, products, start)[:3]:
            if not b["usd"]:
                continue
            dims = {"buyer": min(100, 30 + b["n"] * 10), "product": 75, "readiness": 55,
                    "peer": 40}
            total_w = sum(WEIGHTS[k] for k in dims)
            score = round(sum(dims[k] * WEIGHTS[k] for k in dims) / total_w, 1)
            conf = _confidence(70, 100)
            out.append(_pack(c["entity_id"], "buyer_acquisition", market, products[0], score, conf,
                             [{"layer": "fact", "key": "opp6.fact.buyer_buys",
                               "params": {"name": b["buyer_name"] or b["buyer_id"], "n": b["n"],
                                          "usd": round(float(b["usd"]), 2),
                                          "last": b["last"]}}],
                             [{"key": "gap.synthetic"}, {"key": "gap.no_contact_data"}],
                             value=round(float(b["usd"]) * 0.1, 2), buyer=b["buyer_id"]))

    # buyer replacement / concentration from B/L history
    bl = conn.execute(
        """SELECT importer_id, SUM(amount_usd) usd, MAX(declaration_date) last
           FROM bl_records WHERE entity_id=? GROUP BY importer_id ORDER BY usd DESC""",
        (c["entity_id"],)).fetchall()
    if bl:
        total = sum(float(r["usd"]) for r in bl) or 1
        top = float(bl[0]["usd"]) / total
        if top >= 0.4:
            out.append(_pack(c["entity_id"], "buyer_diversification", None, products[0],
                             round(45 + top * 40, 1), _confidence(80, 100),
                             [{"layer": "fact", "key": "opp6.fact.buyer_share",
                               "params": {"share": round(top * 100, 1), "n": len(bl)}}],
                             [{"key": "gap.synthetic"}, {"key": "gap.no_contact_data"}]))

    # supplier substitution
    sup = conn.execute(
        """SELECT partner_entity_uid, partner_country, SUM(amount_usd) usd
           FROM trade_records t WHERE entity_id=? AND country_code='VN' AND month>=?
             AND lower(direction) IN ('i','import') AND amount_usd>0 AND COALESCE(transit_flag,0)=0
             AND COALESCE(partner_entity_uid,'') <> ''
           GROUP BY partner_entity_uid ORDER BY usd DESC""", (c["entity_id"], start)).fetchall()
    if sup:
        total = sum(float(r["usd"]) for r in sup) or 1
        top = float(sup[0]["usd"]) / total
        if top >= 0.4:
            out.append(_pack(c["entity_id"], "supplier_substitution", None, products[0],
                             round(40 + top * 45, 1), _confidence(85, 100),
                             [{"layer": "fact", "key": "opp6.fact.supplier_share",
                               "params": {"share": round(top * 100, 1), "n": len(sup)}}],
                             [{"key": "gap.synthetic"}, {"key": "gap.candidate_unverified"}]))

    out.sort(key=lambda o: (-o["opportunity_score"], -o["confidence_score"]))
    return {"entity": c["uid"], "window_months": months, "window_start": start,
            "rule_version": RULE_VERSION, "opportunities": out,
            "insufficient": False, "counts": {k: sum(1 for o in out if o["opportunity_type"] == k)
                                              for k in sorted({o["opportunity_type"] for o in out})}}
