"""Buyer intelligence with explicit relationship status (4.8-B.1, Phase 3).

Two different objects, never mixed:

* ``observed_company_buyer`` — a purchase record whose supplier is this company.
* ``market_buyer_candidate`` — appears in the market/product purchase sample but
  has no evidence of trading with this company yet.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

SCENARIO = "gti-4.8"


def _rows(conn, sql, params=()):
    cur = conn.execute(sql, params)
    return [dict(r) for r in cur.fetchall()]


def company_buyers(conn, entity_id: str, start: str, end: str) -> List[Dict[str, Any]]:
    """Purchases where the supplier is this company (direct evidence)."""
    rows = _rows(
        conn,
        "SELECT b.buyer_id, COALESCE(bu.name, b.buyer_id) AS buyer_name, b.destination_country AS market, "
        "b.hs6, SUM(b.purchase_amount_usd) AS purchase_usd, MAX(b.period) AS last_month, "
        "MIN(b.period) AS first_month, COUNT(*) AS evidence_count, MAX(b.provenance) AS provenance "
        "FROM buyer_purchases b LEFT JOIN buyers bu ON bu.buyer_id=b.buyer_id "
        "WHERE b.scenario_id=? AND b.supplier_uid=? AND b.period BETWEEN ? AND ? "
        "GROUP BY b.buyer_id, b.destination_country, b.hs6",
        (SCENARIO, entity_id, start, end),
    )
    for r in rows:
        r["relationship_status"] = "observed_company_buyer"
        r["company_relationship"] = "established"
        r["purchase_usd"] = round(float(r.get("purchase_usd") or 0), 2)
        r["evidence_count"] = int(r.get("evidence_count") or 0)
        r["provenance"] = r.get("provenance") or "synthetic_curated"
    return sorted(rows, key=lambda x: -x["purchase_usd"])


def market_candidates(conn, entity_id: str, hs6s, markets, start: str, end: str, exclude_ids) -> List[Dict[str, Any]]:
    if not hs6s or not markets:
        return []
    ph = ",".join("?" * len(hs6s))
    mk = ",".join("?" * len(markets))
    params = [SCENARIO, start, end] + list(hs6s) + list(markets) + list(hs6s) + list(markets)
    rows = _rows(
        conn,
        "SELECT b.buyer_id, COALESCE(bu.name, b.buyer_id) AS buyer_name, b.destination_country AS market, "
        "b.hs6, SUM(b.purchase_amount_usd) AS purchase_usd, MAX(b.period) AS last_month, "
        "COUNT(*) AS evidence_count, MAX(b.provenance) AS provenance, "
        "MAX(b.supplier_identity_status) AS supplier_identity_status "
        "FROM buyer_purchases b LEFT JOIN buyers bu ON bu.buyer_id=b.buyer_id "
        "WHERE b.scenario_id=? AND b.period BETWEEN ? AND ? AND b.hs6 IN (%s) AND b.destination_country IN (%s) "
        "AND b.buyer_id NOT IN (SELECT b2.buyer_id FROM buyer_purchases b2 WHERE b2.scenario_id=? "
        "AND b2.supplier_uid=? AND b2.hs6 IN (%s) AND b2.destination_country IN (%s)) "
        "GROUP BY b.buyer_id, b.destination_country, b.hs6" % (ph, mk, ph, mk),
        tuple([SCENARIO, start, end] + list(hs6s) + list(markets) + [SCENARIO, entity_id] + list(hs6s) + list(markets)),
    )
    out = []
    for r in rows:
        if r["buyer_id"] in exclude_ids:
            continue
        r["relationship_status"] = "market_buyer_candidate"
        r["company_relationship"] = "not_established"
        r["purchase_usd"] = round(float(r.get("purchase_usd") or 0), 2)
        r["evidence_count"] = int(r.get("evidence_count") or 0)
        r["provenance"] = "synthetic_generated"
        out.append(r)
    return sorted(out, key=lambda x: -x["purchase_usd"])


def match_level(company_hs6: Optional[str], purchase_hs6: Optional[str]) -> Dict[str, Any]:
    """Explicit match ladder; nothing is reported as exact without HS6 equality."""
    if not company_hs6 or not purchase_hs6:
        return {"match_level": "unknown", "match_reason": "missing_hs6", "confidence": 0.2}
    if company_hs6 == purchase_hs6:
        return {"match_level": "hs6", "match_reason": "same HS6 product", "confidence": 0.62}
    if company_hs6[:4] == purchase_hs6[:4]:
        return {"match_level": "hs4", "match_reason": "same HS4 heading", "confidence": 0.48}
    if company_hs6[:2] == purchase_hs6[:2]:
        return {"match_level": "hs2", "match_reason": "same HS2 chapter", "confidence": 0.36}
    return {"match_level": "industry", "match_reason": "same broad industry only", "confidence": 0.22}


def concentration(conn, entity_id: str, start: str, end: str, export_usd: float) -> Dict[str, Any]:
    rows = company_buyers(conn, entity_id, start, end)
    if not rows:
        return {
            "status": "no_company_buyers",
            "sample_based": True,
            "buyer_count": 0,
            "hhi": None,
            "top_buyer_share_pct": None,
            "identified_share_pct": 0.0,
            "coverage_note": "no purchase record names this company as supplier",
        }
    total = sum(r["purchase_usd"] for r in rows)
    denom = export_usd if export_usd > 0 else total
    shares = [(r["purchase_usd"] / denom * 100) if denom else 0.0 for r in rows]
    hhi = round(sum(s * s for s in shares), 1)
    return {
        "status": "sample_based_concentration",
        "sample_based": True,
        "buyer_count": len({r["buyer_id"] for r in rows}),
        "sample_usd": round(total, 2),
        "company_export_usd": round(export_usd, 2),
        "identified_share_pct": round(total / denom * 100, 1) if denom else None,
        "top_buyer_share_pct": round(max(shares), 1) if shares else None,
        "hhi": hhi,
        "band": "high" if hhi >= 2500 else ("medium" if hhi >= 1500 else "low"),
        "coverage_note": "sample of purchase records, not a complete customer list",
    }
