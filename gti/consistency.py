"""Cross-source consistency checks (A1).

Two numbers that describe the same thing must agree. When they cannot agree
(the sources are genuinely different), say so explicitly instead of showing
one number and hiding the other.
"""
from __future__ import annotations


def _row(conn, sql, args=()):
    return conn.execute(sql, args).fetchone()


def _val(row, idx=0):
    if row is None:
        return None
    try:
        return row[idx]
    except Exception:  # sqlite3.Row / tuple
        return list(row)[idx]


def _window(conn, months=18):
    row = _row(conn, "SELECT MAX(period) FROM market_import_stats")
    latest = _val(row, 0)
    if not latest:
        return None
    y, m = int(latest[:4]), int(latest[5:7])
    total = y * 12 + (m - 1) - (months - 1)
    start = "%04d-%02d" % (total // 12, total % 12 + 1)
    return start, latest


def market_totals(conn, entity_id, market, months=18):
    """Model's Vietnam-origin total vs the declared customs total for one market."""
    win = _window(conn, months)
    start = win[0] if win else "0000-00"
    model_vn = _val(_row(conn, """
        SELECT COALESCE(SUM(import_value_usd), 0)
          FROM market_import_stats
         WHERE market_country=? AND origin_country='VN' AND period >= ?
    """, (market, start))) or 0
    customs = _val(_row(conn, """
        SELECT COALESCE(SUM(customs_vn_usd), 0)
          FROM market_import_stats
         WHERE market_country=? AND origin_country='VN' AND period >= ?
    """, (market, start))) or 0
    company = _val(_row(conn, """
        SELECT COALESCE(SUM(amount_usd), 0)
          FROM trade_records
         WHERE entity_id=? AND partner_country=?
           AND amount_usd > 0 AND COALESCE(transit_flag, 0) = 0
           AND lower(direction) IN ('e','export')
    """, (entity_id, market))) or 0
    capped = max(0.0, float(customs) - float(model_vn))
    return {
        "market_origin_usd": round(float(model_vn), 2),
        "declared_customs_usd": round(float(customs), 2),
        "capped_usd": round(capped, 2),
        "company_export_usd": round(float(company), 2),
    }


def buyer_evidence(conn, entity_id, market, months=18):
    """Customers vs market-purchase sample for the same market."""
    buyers = _val(_row(conn, """
        SELECT COUNT(DISTINCT bp.buyer_id)
          FROM buyer_purchases bp
         WHERE bp.supplier_uid=(SELECT uid FROM entities WHERE entity_id=?)
           AND bp.market_country=?
    """, (entity_id, market))) or 0
    sample = _val(_row(conn, """
        SELECT COUNT(DISTINCT bp.buyer_id)
          FROM buyer_purchases bp
         WHERE bp.market_country=?
    """, (market,))) or 0
    return {"observed_customers": int(buyers), "market_sample_buyers": int(sample)}


def provenance(conn, entity_id):
    row = _row(conn, """
        SELECT COUNT(*),
               COALESCE(SUM(CASE WHEN hs_code_status='synthetic_inferred' THEN 1 ELSE 0 END), 0),
               COALESCE(SUM(CASE WHEN hs_code_status='unknown' THEN 1 ELSE 0 END), 0)
          FROM trade_records WHERE entity_id=?
    """, (entity_id,))
    total = int(_val(row, 0) or 0)
    synth = int(_val(row, 1) or 0)
    unknown = int(_val(row, 2) or 0)
    return {
        "trade_rows": total,
        "hs_synthetic_rows": synth,
        "hs_unknown_rows": unknown,
        "hs_synthetic_share_pct": round(100.0 * synth / total, 2) if total else None,
    }


def check(conn, entity_id, markets=None):
    """Return a compact, machine-readable consistency report."""
    checks = []
    prov = provenance(conn, entity_id)
    if prov["trade_rows"] and prov["hs_synthetic_share_pct"] == 100.0:
        checks.append({
            "code": "hs_all_synthetic",
            "severity": "info",
            "status": "declared",
            "message": "all HS codes for this entity are inferred, not declared",
        })

    markets = markets or []
    for m in markets[:8]:
        code = m if isinstance(m, str) else (m.get("market") or m.get("code"))
        t = market_totals(conn, entity_id, code)
        md, declared = t["market_origin_usd"], t["declared_customs_usd"]
        if declared > 0:
            capped_pct = round(100.0 * t["capped_usd"] / declared, 1)
            checks.append({
                "code": "market_origin_vs_declared",
                "scope": code,
                "severity": "info" if capped_pct < 55.0 else "warning",
                "status": "model_within_cap" if capped_pct < 55.0 else "capped",
                "market_origin_usd": md,
                "declared_customs_usd": declared,
                "capped_pct": capped_pct,
                "company_export_usd": t["company_export_usd"],
            })
    return {"status": "ok", "checks": checks}
