"""Supplier intelligence on one denominator (4.8-B.1, Phase 4).

Named supplier value and total import value must share entity, country, window,
currency, direction and transit filter.  Unidentified import is reported as its
own bucket and never redistributed to named suppliers.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

VALID_IMPORT = "lower(COALESCE(t.direction,'')) IN ('i','import')"


def _one(conn, sql, params=()):
    row = conn.execute(sql, params).fetchone()
    return row[0] if row else None


def _rows(conn, sql, params=()):
    cur = conn.execute(sql, params)
    return [dict(r) for r in cur.fetchall()]


def total_import(conn, entity_id: str, start: str, end: str) -> float:
    v = _one(
        conn,
        "SELECT SUM(amount_usd) FROM trade_records t WHERE entity_id=? AND month BETWEEN ? AND ? "
        "AND amount_usd>0 AND COALESCE(transit_flag,0)=0 AND " + VALID_IMPORT,
        (entity_id, start, end),
    )
    return round(float(v or 0), 2)


def named_suppliers(conn, entity_id: str, start: str, end: str) -> List[Dict[str, Any]]:
    rows = _rows(
        conn,
        "SELECT t.partner_entity_uid AS supplier_uid, e.entity_name AS supplier_name, "
        "COALESCE(e.country_code, t.partner_country) AS country, SUM(t.amount_usd) AS import_usd, "
        "COUNT(*) AS records, MIN(t.month) AS first_month, MAX(t.month) AS last_month, "
        "MAX(t.hs_code_status) AS hs_status "
        "FROM trade_records t LEFT JOIN entities e ON e.uid = t.partner_entity_uid "
        "WHERE t.entity_id=? AND t.month BETWEEN ? AND ? AND t.amount_usd>0 "
        "AND COALESCE(t.transit_flag,0)=0 AND " + VALID_IMPORT +
        " AND t.partner_entity_uid IS NOT NULL AND t.partner_entity_uid<>'' "
        "GROUP BY t.partner_entity_uid",
        (entity_id, start, end),
    )
    for r in rows:
        r["import_usd"] = round(float(r.get("import_usd") or 0), 2)
        r["provenance"] = "synthetic_curated"
        r["identity_status"] = "identified"
    return sorted(rows, key=lambda x: -x["import_usd"])


def concentration(conn, entity_id: str, start: str, end: str) -> Dict[str, Any]:
    total = total_import(conn, entity_id, start, end)
    named = named_suppliers(conn, entity_id, start, end)
    identified = round(sum(s["import_usd"] for s in named), 2)
    unidentified = round(max(total - identified, 0.0), 2)
    if total <= 0:
        return {
            "status": "no_import_records",
            "total_import_usd": 0.0,
            "identified_import_usd": 0.0,
            "unidentified_import_usd": 0.0,
            "supplier_count": 0,
            "identified_supplier_count": 0,
            "coverage_ratio": None,
            "identified_supplier_share_pct": None,
            "unidentified_supplier_share_pct": None,
            "top_supplier_share_pct": None,
            "hhi": None,
            "band": None,
            "sample_based": True,
            "suppliers": named,
        }
    shares = [(s["import_usd"] / total) * 100 for s in named]
    if unidentified > 0:
        shares.append(unidentified / total * 100)
    hhi = round(sum(x * x for x in shares), 1)
    return {
        "status": "ok",
        "total_import_usd": total,
        "identified_import_usd": identified,
        "unidentified_import_usd": unidentified,
        "supplier_count": len(named) + (1 if unidentified > 0 else 0),
        "identified_supplier_count": len(named),
        "coverage_ratio": round(identified / total, 3),
        "identified_supplier_share_pct": round(identified / total * 100, 1),
        "unidentified_supplier_share_pct": round(unidentified / total * 100, 1),
        "top_supplier_share_pct": round(max(shares), 1) if shares else None,
        "hhi": hhi,
        "band": "high" if hhi >= 2500 else ("medium" if hhi >= 1500 else "low"),
        "sample_based": True,
        "suppliers": named,
    }


def alternatives(conn, entity_id: str, country: str, hs6s, start: str, end: str, exclude_uids, limit: int = 5):
    """Counterparties that supplied the same HS6 to peers in the window."""
    if not hs6s:
        return []
    ph = ",".join("?" * len(hs6s))
    rows = _rows(
        conn,
        "SELECT t.partner_entity_uid AS supplier_uid, e.entity_name AS supplier_name, "
        "COALESCE(e.country_code, t.partner_country) AS country, SUM(t.amount_usd) AS import_usd, "
        "COUNT(DISTINCT t.entity_id) AS peer_count, MAX(t.hs_code_status) AS hs_status "
        "FROM trade_records t JOIN entities e ON e.uid = t.partner_entity_uid "
        "WHERE t.country_code=? AND t.entity_id<>? AND t.month BETWEEN ? AND ? "
        "AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0 AND " + VALID_IMPORT +
        " AND t.partner_entity_uid IS NOT NULL AND substr(t.hs_code,1,6) IN (%s) "
        "GROUP BY t.partner_entity_uid ORDER BY import_usd DESC LIMIT ?" % ph,
        tuple([country, entity_id, start, end] + list(hs6s) + [limit]),
    )
    out = []
    for r in rows:
        if r["supplier_uid"] in exclude_uids:
            continue
        r["import_usd"] = round(float(r.get("import_usd") or 0), 2)
        r["peer_count"] = int(r.get("peer_count") or 0)
        r["provenance"] = "synthetic_curated"
        r["identity_status"] = "identified"
        out.append(r)
    return out
