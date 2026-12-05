"""Market metrics with explicit scopes (4.8-B.1, Phase 2).

Three numbers that were previously conflated:

* ``company_market_share`` — company exports / comparable market imports, only
  when product, market, window and value basis are comparable.
* ``country_origin_share`` — reporting-country exports / market imports; a
  country-level supply metric, never a company share.
* ``peer_presence`` — counts and value of same-product peers, with the
  denominator reported separately instead of being called "penetration".
"""

from __future__ import annotations

from typing import Any, Dict, Optional

SCENARIO = "gti-4.8"
VALID_EXPORT = "lower(COALESCE(t.direction,'')) IN ('e','export')"
VALID_IMPORT = "lower(COALESCE(t.direction,'')) IN ('i','import')"


def _one(conn, sql, params=()):
    row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def company_products(conn, entity_id: str):
    rows = conn.execute(
        "SELECT DISTINCT p.hs6, p.hs_chapter FROM company_products cp "
        "JOIN products p ON p.product_id = cp.product_id WHERE cp.entity_id=?",
        (entity_id,),
    ).fetchall()
    return [{"hs6": r["hs6"], "hs4": r["hs6"][:4], "hs2": r["hs6"][:2], "chapter": r["hs_chapter"]} for r in rows]


def company_export_to(conn, entity_id: str, market: str, start: str, end: str) -> float:
    v = _one(
        conn,
        "SELECT SUM(amount_usd) FROM trade_records t WHERE entity_id=? AND partner_country=? "
        "AND month BETWEEN ? AND ? AND amount_usd>0 AND COALESCE(transit_flag,0)=0 AND " + VALID_EXPORT,
        (entity_id, market, start, end),
    )
    return round(float(v or 0), 2)


def market_import(conn, market: str, start: str, end: str, hs6s=None, origin: Optional[str] = None) -> float:
    sql = ("SELECT SUM(import_value_usd) FROM market_import_stats WHERE scenario_id=? AND market_country=? "
           "AND period BETWEEN ? AND ?")
    params = [SCENARIO, market, start, end]
    if hs6s:
        sql += " AND hs6 IN (%s)" % ",".join("?" * len(hs6s))
        params.extend(list(hs6s))
    if origin:
        sql += " AND origin_country=?"
        params.append(origin)
    v = _one(conn, sql, tuple(params))
    return round(float(v or 0), 2)


def market_total_import(conn, market: str, start: str, end: str) -> float:
    return market_import(conn, market, start, end, hs6s=None)


def country_origin(conn, market: str, origin: str, start: str, end: str, hs6s=None) -> float:
    return market_import(conn, market, start, end, hs6s=hs6s, origin=origin)


def country_origin_share(conn, market: str, origin: str, start: str, end: str, hs6s=None) -> Dict[str, Any]:
    denom = market_import(conn, market, start, end, hs6s=hs6s)
    num = country_origin(conn, market, origin, start, end, hs6s=hs6s)
    if denom <= 0:
        return {"metric": "country_origin_share", "scope": "country", "reporting_country": origin,
                "value": None, "status": "not_computable", "reason": "no_market_import_in_window"}
    return {
        "metric": "country_origin_share",
        "scope": "country",
        "reporting_country": origin,
        "value": round(num / denom * 100, 2),
        "numerator_usd": num,
        "denominator_usd": denom,
        "status": "ok",
    }


def company_market_share(conn, entity_id: str, market: str, start: str, end: str, hs6s) -> Dict[str, Any]:
    """Only comparable when the company exports those HS6 in that market and the
    market imports the same HS6 in the same window."""
    if not hs6s:
        return {"value": None, "status": "not_computable",
                "reason": "no_declared_products_for_company"}
    company = _one(
        conn,
        "SELECT SUM(amount_usd) FROM trade_records t WHERE entity_id=? AND partner_country=? "
        "AND month BETWEEN ? AND ? AND amount_usd>0 AND COALESCE(transit_flag,0)=0 AND " + VALID_EXPORT
        + " AND substr(hs_code,1,6) IN (%s)" % ",".join("?" * len(hs6s)),
        tuple([entity_id, market, start, end] + list(hs6s)),
    )
    company_usd = round(float(company or 0), 2)
    denom = market_import(conn, market, start, end, hs6s=hs6s)
    if company_usd <= 0:
        return {"value": None, "status": "not_computable",
                "reason": "no_company_level_export_evidence", "denominator_usd": denom}
    if denom <= 0:
        return {"value": None, "status": "not_computable",
                "reason": "no_comparable_market_import", "numerator_usd": company_usd}
    return {
        "value": round(company_usd / denom * 100, 3),
        "status": "ok",
        "numerator_usd": company_usd,
        "denominator_usd": denom,
        "basis": "company_export_hs6 / market_import_same_hs6_same_window",
    }


def peer_stats(conn, entity_id: str, country: str, hs6s, market: str, start: str, end: str) -> Dict[str, Any]:
    if not hs6s:
        return {"peer_count": 0, "peer_export_usd": 0.0, "status": "no_products"}
    placeholders = ",".join("?" * len(hs6s))
    peers = _one(
        conn,
        "SELECT COUNT(DISTINCT t.entity_id) FROM trade_records t "
        "JOIN entities e ON e.entity_id=t.entity_id AND e.entity_type='company' "
        "WHERE t.country_code=? AND t.entity_id<>? AND t.partner_country=? AND t.month BETWEEN ? AND ? "
        "AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0 AND " + VALID_EXPORT
        + " AND substr(t.hs_code,1,6) IN (%s)" % placeholders,
        tuple([country, entity_id, market, start, end] + list(hs6s)),
    )
    peer_usd = _one(
        conn,
        "SELECT SUM(t.amount_usd) FROM trade_records t "
        "JOIN entities e ON e.entity_id=t.entity_id AND e.entity_type='company' "
        "WHERE t.country_code=? AND t.entity_id<>? AND t.partner_country=? AND t.month BETWEEN ? AND ? "
        "AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0 AND " + VALID_EXPORT
        + " AND substr(t.hs_code,1,6) IN (%s)" % placeholders,
        tuple([country, entity_id, market, start, end] + list(hs6s)),
    )
    denom = market_import(conn, market, start, end, hs6s=hs6s)
    penetration = round(float(peer_usd or 0) / denom * 100, 2) if denom > 0 and peer_usd else None
    coverage = None
    total_peers = _one(
        conn,
        "SELECT COUNT(DISTINCT t.entity_id) FROM trade_records t "
        "JOIN entities e ON e.entity_id=t.entity_id AND e.entity_type='company' "
        "WHERE t.country_code=? AND t.entity_id<>? AND t.month BETWEEN ? AND ? "
        "AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0 AND " + VALID_EXPORT,
        (country, entity_id, start, end),
    )
    if total_peers and int(total_peers) > 0:
        coverage = round(int(peers or 0) / float(total_peers) * 100, 1)
    return {
        "peer_count": int(peers or 0),
        "peer_export_usd": round(float(peer_usd or 0), 2),
        "market_import_usd": denom,
        "peer_market_penetration": penetration,
        "peer_product_coverage_pct": coverage,
        "status": "ok" if int(peers or 0) > 0 else "no_peers_in_market",
    }


def market_growth(conn, market: str, hs6s, end: str, months: int = 12) -> Dict[str, Any]:
    from gti.engines.windows import shift
    cur_start = shift(end, -(months - 1))
    prev_end = shift(cur_start, -1)
    prev_start = shift(prev_end, -(months - 1))
    cur = market_import(conn, market, cur_start, end, hs6s=hs6s)
    prev = market_import(conn, market, prev_start, prev_end, hs6s=hs6s)
    if prev <= 0:
        return {"growth_pct": None, "status": "insufficient_history",
                "current_usd": cur, "previous_usd": prev}
    return {
        "growth_pct": round((cur - prev) / prev * 100, 2),
        "status": "ok",
        "current_usd": cur,
        "previous_usd": prev,
        "current_window": [cur_start, end],
        "previous_window": [prev_start, prev_end],
    }
