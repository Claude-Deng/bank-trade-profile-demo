"""Unified relations layer (GTI Demo 4.1).

Every number shown to a user — on the dashboard, the company page, the network
graph or an opportunity card — must be produced here, from the same SQL, with
the same validity rule:

    amount_usd > 0 AND transit_flag = 0

Directions are always compared with ``lower(direction) IN ('e','export')`` so the
Chinese ``E/I`` rows and the Vietnamese ``export/import`` rows behave the same.

Consumers:

    gti/repo.py::network()          -> thin projection of markets_all/named_*
    gti/opportunity.py              -> markets_all / trade_totals / named_*
    /v1/entities/{uid}/relations    -> for_entity()

Keeping the queries here is what makes "same company, same number" testable.
"""
from __future__ import annotations

import sqlite3
from datetime import date

from . import peers as peerlib

MAX_MARKETS = 6
MAX_CHAPTERS = 5
MAX_BUYERS = 6
MAX_SUPPLIERS = 4
MAX_LANES = 4
IDLE_DAYS = 120
NEW_BUYER_MONTHS = 6

EXPORT_SQL = "lower(t.direction) IN ('e','export')"
IMPORT_SQL = "lower(t.direction) IN ('i','import')"
VALID_SQL = "t.amount_usd > 0 AND t.transit_flag = 0"


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    return conn.execute(sql, params).fetchall()


def _share(part: float, total: float) -> float:
    if not total:
        return 0.0
    return round(100.0 * part / total, 1)


def _month_index(m: str) -> int:
    y, mo = m.split("-")
    return int(y) * 12 + int(mo) - 1


def _days_between(a: str, b: str) -> int:
    ya, ma, da = (int(x) for x in a.split("-"))
    yb, mb, db = (int(x) for x in b.split("-"))
    return (date(yb, mb, db) - date(ya, ma, da)).days


def _label(conn, code: str) -> dict:
    row = conn.execute(
        "SELECT label, label_en, label_vi FROM countries WHERE code = ?", (code,)
    ).fetchone()
    if row is None:
        return {"label": code, "label_en": code, "label_vi": code}
    return {
        "label": row["label"] or code,
        "label_en": row["label_en"] or code,
        "label_vi": row["label_vi"] or row["label_en"] or code,
    }


# ---------------------------------------------------------------------------
# primitives — one definition each, all transit-filtered
# ---------------------------------------------------------------------------

def monthly(conn, eid: str):
    """Month-by-month valid trade, the only series the product should chart."""
    rows = conn.execute(
        f"""SELECT month,
                   SUM(CASE WHEN {EXPORT_SQL} THEN amount_usd ELSE 0 END) AS export_usd,
                   SUM(CASE WHEN {IMPORT_SQL} THEN amount_usd ELSE 0 END) AS import_usd,
                   COUNT(*) AS records
            FROM trade_records t
            WHERE t.entity_id = ? AND {VALID_SQL}
            GROUP BY month ORDER BY month""", (eid,)).fetchall()
    return [{"month": r["month"], "export_usd": round(r["export_usd"] or 0, 2),
             "import_usd": round(r["import_usd"] or 0, 2), "records": r["records"]} for r in rows]


def provenance(conn, entity_id):
    """How much of this entity's trade and identity is actually evidenced."""
    ent = conn.execute(
        """SELECT uid, entity_id FROM entities WHERE uid = ? OR entity_id = ? LIMIT 1""",
        (entity_id, entity_id)).fetchone()
    if ent is None:
        return {}

    row = conn.execute(
        """SELECT
             COUNT(*) AS trade_rows,
             SUM(CASE WHEN LENGTH(COALESCE(t.hs_code, '')) = 6 THEN 1 ELSE 0 END) AS six_digit,
             SUM(CASE WHEN LENGTH(COALESCE(t.hs_code, '')) = 4 THEN 1 ELSE 0 END) AS four_digit,
             SUM(CASE WHEN LENGTH(COALESCE(t.hs_code, '')) = 2 THEN 1 ELSE 0 END) AS two_digit,
             SUM(CASE WHEN LENGTH(COALESCE(t.hs_code, '')) NOT IN (2, 4, 6) THEN 1 ELSE 0 END) AS other_digit,
             SUM(CASE WHEN t.hs_code_status = 'source_verified' THEN 1 ELSE 0 END) AS hs_verified,
             SUM(CASE WHEN t.hs_code_status = 'synthetic_inferred' THEN 1 ELSE 0 END) AS hs_synthetic,
             SUM(CASE WHEN t.hs_code_status = 'unknown' OR t.hs_code_status IS NULL THEN 1 ELSE 0 END) AS hs_unknown,
             SUM(CASE WHEN t.hs_code_status = 'transformed' THEN 1 ELSE 0 END) AS hs_transformed,
             SUM(CASE WHEN t.fx_rate_source = 'implied_monthly' THEN 1 ELSE 0 END) AS fx_implied,
             SUM(CASE WHEN t.fx_rate_source = 'excluded_from_derivation' THEN 1 ELSE 0 END) AS fx_excluded,
             SUM(CASE WHEN t.original_hs_code IS NOT NULL AND t.original_hs_code <> '' THEN 1 ELSE 0 END) AS hs_with_original
           FROM trade_records t
           WHERE t.entity_id = ?""", (ent["entity_id"],)).fetchone()

    total = int(row["trade_rows"] or 0)
    six, four, two, other = (int(row[k] or 0) for k in
                             ("six_digit", "four_digit", "two_digit", "other_digit"))
    verified = int(row["hs_verified"] or 0)
    synthetic = int(row["hs_synthetic"] or 0)
    unknown = int(row["hs_unknown"] or 0)
    transformed = int(row["hs_transformed"] or 0)

    lengths = []
    if six:
        lengths.append("6")
    if four:
        lengths.append("4")
    if two:
        lengths.append("2")
    if other:
        lengths.append("other")

    if total == 0:
        key = "no_trade"
    elif len(lengths) > 1:
        key = "mixed"
    elif lengths == ["6"] and verified == total:
        key = "verified"
    elif lengths == ["6"] and synthetic == total:
        key = "simulated"
    elif lengths == ["6"] and unknown == total:
        key = "unverified"
    elif lengths == ["6"]:
        key = "simulated"
    else:
        key = "unverified"

    label = {
        "no_trade": "no trade data",
        "verified": "6-digit (verified)",
        "simulated": "6-digit (simulated)",
        "mixed": "mixed granularity",
        "unverified": "unverified classification",
    }[key]

    ident = conn.execute(
        """SELECT verification_status, COUNT(*) AS n
           FROM entity_identifiers WHERE entity_uid = ?
           GROUP BY verification_status""", (ent["uid"],)).fetchall()
    ident_counts = {r["verification_status"] or "unknown": int(r["n"]) for r in ident}
    ident_total = sum(ident_counts.values())
    verified_ident = int(ident_counts.get("verified", 0))

    share = lambda n: round(100.0 * n / total, 1) if total else 0.0
    return {
        "trade_rows": total,
        "hs_six_digit_rows": six,
        "hs_four_digit_rows": four,
        "hs_two_digit_rows": two,
        "hs_other_length_rows": other,
        "hs_distinct_lengths": lengths,
        "hs_verified_rows": verified,
        "hs_synthetic_rows": synthetic,
        "hs_unknown_rows": unknown,
        "hs_transformed_rows": transformed,
        "hs_with_original_code": int(row["hs_with_original"] or 0),
        "hs_verified_share_pct": share(verified),
        "hs_synthetic_share_pct": share(synthetic),
        "hs_unknown_share_pct": share(unknown),
        "hs_six_digit_share_pct": share(six),
        "hs_original_share_pct": share(int(row["hs_with_original"] or 0)),
        "hs_evidence_coverage_pct": share(verified + transformed),
        # the four rates the report has to keep apart
        "hs_field_coverage_pct": share(six + four + two + other),
        "hs_granularity_coverage_pct": share(six),
        "hs_source_traceable_pct": share(verified + transformed + synthetic),
        "hs_verified_pct_of_coded": round(100.0 * verified / (six + four + two + other), 1)
        if (six + four + two + other) else 0.0,
        "hs_granularity": label,
        "hs_granularity_key": key,
        "fx_implied_rows": int(row["fx_implied"] or 0),
        "fx_excluded_rows": int(row["fx_excluded"] or 0),
        "identity_status_counts": ident_counts,
        "identity_verified_rows": verified_ident,
        "identity_other_rows": max(0, ident_total - verified_ident),
        "identity_coverage_pct": round(100.0 * verified_ident / ident_total, 1) if ident_total else 0.0,
    }


def trade_totals(conn: sqlite3.Connection, eid: str) -> dict:
    """Export/import totals, months and range over valid rows only."""
    row = conn.execute(
        f"""SELECT
              COALESCE(SUM(CASE WHEN {EXPORT_SQL} THEN t.amount_usd ELSE 0 END), 0) AS export_usd,
              COALESCE(SUM(CASE WHEN {IMPORT_SQL} THEN t.amount_usd ELSE 0 END), 0) AS import_usd,
              COUNT(*) AS records,
              COUNT(DISTINCT t.month) AS months,
              MIN(t.month) AS first_month,
              MAX(t.month) AS last_month
            FROM trade_records t
            WHERE t.entity_id = ? AND {VALID_SQL}""",
        (eid,),
    ).fetchone()
    return {
        "export_usd": round(float(row["export_usd"] or 0), 2),
        "import_usd": round(float(row["import_usd"] or 0), 2),
        "total_usd": round(float(row["export_usd"] or 0) + float(row["import_usd"] or 0), 2),
        "records": int(row["records"] or 0),
        "months": int(row["months"] or 0),
        "first_month": row["first_month"],
        "last_month": row["last_month"],
    }


def markets_all(conn: sqlite3.Connection, eid: str, limit: int | None = None) -> list[dict]:
    """Every partner country with valid trade, export and import side by side."""
    sql = f"""SELECT t.partner_country AS code,
                     COALESCE(SUM(CASE WHEN {EXPORT_SQL} THEN t.amount_usd ELSE 0 END), 0) AS export_usd,
                     COALESCE(SUM(CASE WHEN {IMPORT_SQL} THEN t.amount_usd ELSE 0 END), 0) AS import_usd,
                     SUM(t.amount_usd) AS usd,
                     COUNT(*) AS records,
                     MIN(t.month) AS first_month,
                     MAX(t.month) AS last_month
              FROM trade_records t
              WHERE t.entity_id = ? AND {VALID_SQL} AND t.partner_country <> ''
              GROUP BY t.partner_country
              ORDER BY usd DESC"""
    params: tuple = (eid,)
    if limit:
        sql += " LIMIT ?"
        params += (limit,)
    out = []
    for r in _rows(conn, sql, params):
        lab = _label(conn, r["code"])
        exp_v = round(float(r["export_usd"] or 0), 2)
        imp_v = round(float(r["import_usd"] or 0), 2)
        out.append({
            "code": r["code"],
            "label": lab["label"], "label_en": lab["label_en"], "label_vi": lab["label_vi"],
            "usd": round(float(r["usd"] or 0), 2),
            "export_usd": exp_v, "import_usd": imp_v,
            "records": int(r["records"]),
            "first_month": r["first_month"], "last_month": r["last_month"],
            "direction": ("both" if exp_v and imp_v else ("export" if exp_v else "import")),
        })
    return out


def market_chapters(conn: sqlite3.Connection, eid: str, market: str, limit: int = 3) -> list[dict]:
    rows = _rows(
        conn,
        f"""SELECT t.hs_chapter AS chapter, SUM(t.amount_usd) AS usd
            FROM trade_records t
            WHERE t.entity_id = ? AND t.partner_country = ? AND {VALID_SQL}
              AND {EXPORT_SQL} AND t.hs_chapter <> ''
            GROUP BY t.hs_chapter ORDER BY usd DESC LIMIT ?""",
        (eid, market, limit),
    )
    out = []
    for r in rows:
        lab = conn.execute(
            "SELECT label, label_en, label_vi FROM hs_chapters WHERE chapter = ?", (r["chapter"],)
        ).fetchone()
        out.append({
            "chapter": r["chapter"],
            "label": (lab["label"] if lab else r["chapter"]) or r["chapter"],
            "label_en": (lab["label_en"] if lab else r["chapter"]) or r["chapter"],
            "label_vi": (lab["label_vi"] if lab else r["chapter"]) or r["chapter"],
            "export_usd": round(float(r["usd"] or 0), 2),
        })
    return out


def named_buyers(conn: sqlite3.Connection, eid: str, limit: int | None = None) -> list[dict]:
    """Buyers named on bills of lading (the only buyer-level evidence we have)."""
    sql = """SELECT b.buyer_id, b.name, b.city, b.state, b.country, b.country_code,
                    SUM(r.amount_usd) AS usd, COUNT(*) AS bls,
                    MIN(r.declaration_date) AS first_date, MAX(r.declaration_date) AS last_date,
                    COUNT(DISTINCT r.port_discharge) AS lanes
             FROM bl_records r JOIN buyers b ON b.buyer_id = r.importer_id
             WHERE r.entity_id = ? AND r.amount_usd > 0
             GROUP BY b.buyer_id ORDER BY usd DESC"""
    params: tuple = (eid,)
    if limit:
        sql += " LIMIT ?"
        params += (limit,)
    out = []
    for r in _rows(conn, sql, params):
        lab = _label(conn, r["country_code"])
        out.append({
            "buyer_id": r["buyer_id"], "name": r["name"],
            "city": r["city"], "state": r["state"], "country": r["country"],
            "country_code": r["country_code"],
            "country_name": lab["label"], "country_name_en": lab["label_en"],
            "usd": round(float(r["usd"] or 0), 2),
            "amount_usd": round(float(r["usd"] or 0), 2),
            "bls": int(r["bls"]), "shipments": int(r["bls"]),
            "first": (r["first_date"] or "")[:7], "last": (r["last_date"] or "")[:7],
            "last_date": r["last_date"], "first_date": r["first_date"],
            "lanes": int(r["lanes"] or 0),
            "direction": "export", "evidence": "bill_of_lading", "aggregate": False,
        })
    return out


def named_suppliers(conn: sqlite3.Connection, eid: str, limit: int | None = None) -> list[dict]:
    """Named counterparties on the import side (a supplier node needs a name)."""
    sql = f"""SELECT t.partner_entity_uid AS uid, t.partner_country AS code,
                     SUM(t.amount_usd) AS usd, COUNT(*) AS records,
                     MIN(t.month) AS first_month, MAX(t.month) AS last_month
              FROM trade_records t
              WHERE t.entity_id = ? AND {VALID_SQL} AND {IMPORT_SQL}
                AND t.partner_entity_uid IS NOT NULL AND t.partner_entity_uid <> ''
              GROUP BY t.partner_entity_uid
              ORDER BY usd DESC"""
    params: tuple = (eid,)
    if limit:
        sql += " LIMIT ?"
        params += (limit,)
    out = []
    for r in _rows(conn, sql, params):
        ent = conn.execute(
            "SELECT legal_name, english_name, native_name, country_code FROM entities WHERE uid = ?",
            (r["uid"],),
        ).fetchone()
        name = (ent["english_name"] or ent["legal_name"] or ent["native_name"]) if ent else None
        if not name:
            continue
        code = (ent["country_code"] if ent else None) or r["code"]
        lab = _label(conn, code)
        out.append({
            "uid": r["uid"], "name": name, "code": code,
            "country_name": lab["label"], "country_name_en": lab["label_en"],
            "label": name, "label_en": name, "label_vi": name,
            "usd": round(float(r["usd"] or 0), 2),
            "amount_usd": round(float(r["usd"] or 0), 2),
            "records": int(r["records"]),
            "first": r["first_month"], "last": r["last_month"],
            "direction": "import", "evidence": "customs_import", "aggregate": False,
        })
    return out


def supplier_chapters(conn: sqlite3.Connection, eid: str, supplier_uid: str, limit: int = 3) -> list[dict]:
    rows = _rows(
        conn,
        f"""SELECT t.hs_chapter AS chapter, SUM(t.amount_usd) AS usd
            FROM trade_records t
            WHERE t.entity_id = ? AND t.partner_entity_uid = ? AND {VALID_SQL} AND {IMPORT_SQL}
              AND t.hs_chapter <> ''
            GROUP BY t.hs_chapter ORDER BY usd DESC LIMIT ?""",
        (eid, supplier_uid, limit),
    )
    return [{"chapter": r["chapter"], "amount_usd": round(float(r["usd"] or 0), 2)} for r in rows]


def lanes_all(conn: sqlite3.Connection, eid: str, limit: int = MAX_LANES) -> list[dict]:
    rows = _rows(
        conn,
        """SELECT from_port, to_port, market, shipments, amount_usd, first_date, last_date
           FROM v_lane_activity WHERE entity_id = ?
           ORDER BY amount_usd DESC LIMIT ?""",
        (eid, limit),
    )
    return [{
        "from": r["from_port"], "to": r["to_port"], "market": r["market"],
        "shipments": int(r["shipments"]),
        "amount_usd": round(float(r["amount_usd"] or 0), 2),
        "first_date": r["first_date"], "last_date": r["last_date"],
    } for r in rows]


def buyer_evidence(conn: sqlite3.Connection, eid: str) -> dict:
    """Where buyer-level evidence exists and where it is missing.

    Three states, never conflated:
      * bill_of_lading — a buyer is named on a B/L for that market;
      * customs_only   — exports exist but no B/L, so no buyer can be named;
      * none           — no export at all to that market.
    """
    bl = _rows(
        conn,
        """SELECT b.country_code AS market, COUNT(DISTINCT b.buyer_id) AS buyers,
                  SUM(r.amount_usd) AS usd, COUNT(*) AS bls
           FROM bl_records r JOIN buyers b ON b.buyer_id = r.importer_id
           WHERE r.entity_id = ? AND r.amount_usd > 0
           GROUP BY b.country_code""",
        (eid,),
    )
    bl_map = {r["market"]: r for r in bl}
    markets = [m for m in markets_all(conn, eid) if m["export_usd"] > 0]
    per_market = []
    for m in markets:
        hit = bl_map.get(m["code"])
        if hit:
            state = "bill_of_lading"
            buyers = int(hit["buyers"] or 0)
            bl_usd = round(float(hit["usd"] or 0), 2)
        else:
            state = "customs_only"
            buyers, bl_usd = 0, 0.0
        per_market.append({
            "market": m["code"],
            "export_usd": m["export_usd"],
            "state": state,
            "buyers": buyers,
            "bl_usd": bl_usd,
            "coverage_pct": _share(bl_usd, m["export_usd"]),
        })
    with_bl = [m for m in per_market if m["state"] == "bill_of_lading"]
    return {
        "markets": per_market,
        "markets_total": len(per_market),
        "markets_with_bl": len(with_bl),
        "coverage_pct": _share(len(with_bl), len(per_market)),
        "no_export": len(per_market) == 0,
    }


def peer_view(conn: sqlite3.Connection, ent, eid: str, own_markets: set[str]) -> dict:
    """Peer block: true total, returned sample and per-market stats (one basis)."""
    country = ent["country_code"]
    industry = ent["industry"]
    total = peerlib.peer_count(conn, country, industry, eid)
    rows = peerlib.market_stats(conn, country, industry, eid, limit=8)
    return {
        "count": total,                 # kept for the existing UI
        "total_count": total,           # true number of peers, never truncated
        "returned_count": len(rows),    # sample size shown
        "window_months": peerlib.DEFAULT_WINDOW,
        "industries": list(peerlib.industry_keys(industry)),
        "markets": [
            {
                "code": r["market"],
                "entities": int(r["entities"]),
                "export_usd": round(float(r["usd"] or 0), 2),
                "has_self": r["market"] in own_markets,
            }
            for r in rows
        ],
    }


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------

def _chapter_block(conn, eid, dir_sql, total, key, limit=MAX_CHAPTERS):
    """Chapter mix for one trade direction, shares over that direction only."""
    rows = _rows(
        conn,
        f"""SELECT t.hs_chapter AS chapter, SUM(t.amount_usd) AS usd,
                   COUNT(DISTINCT t.partner_country) AS markets,
                   SUM(CASE WHEN t.hs_code_status = 'synthetic_inferred' THEN 1 ELSE 0 END) AS synthetic_rows,
                   COUNT(*) AS rows_total
            FROM trade_records t
            WHERE t.entity_id = ? AND {VALID_SQL} AND {dir_sql} AND t.hs_chapter <> ''
            GROUP BY t.hs_chapter ORDER BY usd DESC LIMIT ?""",
        (eid, limit),
    )
    out = []
    for r in rows:
        lab = conn.execute(
            "SELECT label, label_en, label_vi FROM hs_chapters WHERE chapter = ?", (r["chapter"],)
        ).fetchone()
        top = _rows(
            conn,
            f"""SELECT t.partner_country AS market, SUM(t.amount_usd) AS usd
                FROM trade_records t
                WHERE t.entity_id = ? AND t.hs_chapter = ? AND {VALID_SQL} AND {dir_sql}
                GROUP BY t.partner_country ORDER BY usd DESC LIMIT 3""",
            (eid, r["chapter"]),
        )
        out.append({
            "chapter": r["chapter"],
            "label": (lab["label"] if lab else r["chapter"]) or r["chapter"],
            "label_en": (lab["label_en"] if lab else r["chapter"]) or r["chapter"],
            "label_vi": (lab["label_vi"] if lab else r["chapter"]) or r["chapter"],
            key: round(float(r["usd"] or 0), 2),
            "usd": round(float(r["usd"] or 0), 2),
            "share_pct": _share(float(r["usd"] or 0), total),
            "markets": int(r["markets"]),
            "synthetic_hs_rows": int(r["synthetic_rows"] or 0),
            "hs_rows": int(r["rows_total"] or 0),
            "top_markets": [{"code": t["market"], "usd": round(float(t["usd"] or 0), 2)} for t in top],
        })
    return out


def for_entity(conn: sqlite3.Connection, uid: str) -> dict:
    ent = conn.execute("SELECT * FROM entities WHERE uid = ?", (uid,)).fetchone()
    if ent is None:
        raise LookupError(uid)
    eid = ent["entity_id"]

    totals = trade_totals(conn, eid)
    export_total = totals["export_usd"]
    imp_total = totals["import_usd"]

    every_market = markets_all(conn, eid)
    all_markets = [m for m in every_market if m["export_usd"] > 0]
    # every market is returned so the partner list reconciles with the export
    # total; callers that only want a short list can slice it themselves.
    top_markets = all_markets

    evidence = buyer_evidence(conn, eid)
    ev_by_market = {m["market"]: m for m in evidence["markets"]}

    markets = []
    for m in top_markets:
        ev = ev_by_market.get(m["code"], {})
        buyers = [b for b in named_buyers(conn, eid) if b["country_code"] == m["code"]][:3]
        markets.append({
            "code": m["code"],
            "label": m["label"], "label_en": m["label_en"], "label_vi": m["label_vi"],
            "export_usd": m["export_usd"],
            "import_usd": m["import_usd"],
            "share_pct": _share(m["export_usd"], export_total),
            "records": m["records"],
            "months": _market_months(conn, eid, m["code"]),
            "first_month": m["first_month"], "last_month": m["last_month"],
            "first": m["first_month"], "last": m["last_month"],
            "buyer_evidence": ev.get("state", "none"),
            "buyer_coverage_pct": ev.get("coverage_pct", 0.0),
            "chapters": market_chapters(conn, eid, m["code"]),
            "buyers": [{
                "buyer_id": b["buyer_id"], "name": b["name"], "country": b["country_code"],
                "amount_usd": b["usd"], "shipments": b["bls"], "last_date": b["last"],
            } for b in buyers],
            "lanes": [
                {"from": l["from"], "to": l["to"], "shipments": l["shipments"], "amount_usd": l["amount_usd"]}
                for l in lanes_all(conn, eid) if l["market"] == m["code"]
            ][:2],
        })

    # sourcing by country, same validity rule as import_total
    src_rows = _rows(
        conn,
        f"""SELECT t.partner_country AS market, SUM(t.amount_usd) AS usd,
                   COUNT(DISTINCT t.partner_entity_uid) AS suppliers, COUNT(*) AS records
            FROM trade_records t
            WHERE t.entity_id = ? AND {VALID_SQL} AND {IMPORT_SQL}
            GROUP BY t.partner_country ORDER BY usd DESC LIMIT 5""",
        (eid,),
    )
    sourcing = [{
        "code": r["market"],
        "usd": round(float(r["usd"] or 0), 2),
        "share_pct": _share(float(r["usd"] or 0), imp_total),
        "suppliers": int(r["suppliers"] or 0),
        "records": int(r["records"]),
    } for r in src_rows]

    # chapters across all export markets
    chapters = _chapter_block(conn, eid, EXPORT_SQL, export_total, "export_usd")
    sourcing_chapters = _chapter_block(conn, eid, IMPORT_SQL, imp_total, "import_usd")
    # buyers: only those with B/L evidence, with their status derived from dates
    as_of = totals["last_month"] or ""
    as_of_idx = _month_index(as_of) if as_of else None
    buyers = named_buyers(conn, eid, limit=MAX_BUYERS)
    for b in buyers:
        first_idx = _month_index(b["first"]) if b["first"] else 0
        status = "active"
        if as_of_idx is not None and first_idx and as_of_idx - first_idx < NEW_BUYER_MONTHS:
            status = "new"
        if as_of and b["last_date"] and _days_between(b["last_date"], as_of + "-28") > IDLE_DAYS:
            status = "idle"
        b["status"] = status
        b["chapters"] = [
            {"chapter": c["chapter"], "amount_usd": round(float(c["amount_usd"] or 0), 2)}
            for c in _rows(
                conn,
                """SELECT chapter, amount_usd FROM v_buyer_chapter
                   WHERE entity_id = ? AND buyer_id = ? ORDER BY amount_usd DESC LIMIT 2""",
                (eid, b["buyer_id"]),
            )
        ]

    # suppliers: named counterparties on the import side
    suppliers = []
    for s in named_suppliers(conn, eid, limit=None)[:MAX_SUPPLIERS]:
        chapters_of = supplier_chapters(conn, eid, s["uid"])
        suppliers.append({
            "uid": s["uid"], "name": s["name"], "country": s["code"],
            "chapter": chapters_of[0]["chapter"] if chapters_of else "",
            "chapters": chapters_of,
            "amount_usd": s["usd"],
            "records": s["records"],
            "share_pct": _share(s["usd"], imp_total),
            "first_month": s["first"], "last_month": s["last"],
        })

    own_markets = {m["code"] for m in all_markets}
    peers = peer_view(conn, ent, eid, own_markets)

    gaps = []
    if not buyers:
        gaps.append({"key": "gap.no_buyers", "params": {}})
    if export_total <= 0:
        gaps.append({"key": "gap.no_trade", "params": {}})
    if evidence["markets_total"] and evidence["markets_with_bl"] < evidence["markets_total"]:
        gaps.append({"key": "gap.buyer_evidence", "params": {
            "with_bl": evidence["markets_with_bl"],
            "total": evidence["markets_total"],
        }})
    if ent["data_status"] == "synthetic":
        gaps.append({"key": "gap.synthetic", "params": {}})

    peer_gaps = [m for m in peers["markets"] if not m["has_self"] and m["entities"] >= 4][:3]

    return {
        "entity": {
            "uid": uid,
            "entity_id": eid,
            "name": ent["entity_name"],
            "english_name": ent["english_name"],
            "country_code": ent["country_code"],
            "industry": ent["industry"],
            "province": ent["province"],
            "data_status": ent["data_status"],
            "identity_status": ent["identity_status"],
        },
        "as_of": as_of,
        "coverage": {
            "months": totals["months"],
            "first_month": totals["first_month"],
            "last_month": totals["last_month"],
            "export_usd": export_total,
            "import_usd": imp_total,
            "total_usd": totals["total_usd"],
            "records": totals["records"],
            "markets": len(every_market),
            "export_markets": len(all_markets),
            "buyer_evidence": {
                "markets_total": evidence["markets_total"],
                "markets_with_bl": evidence["markets_with_bl"],
                "coverage_pct": evidence["coverage_pct"],
            },
        },
        "monthly": monthly(conn, eid),
        "provenance": provenance(conn, eid),
        "markets": markets,
        "sourcing": sourcing,
        "peer_gaps": peer_gaps,
        "chapters": chapters,
        "sourcing_chapters": sourcing_chapters,
        "buyers": buyers,
        "suppliers": suppliers,
        "lanes": lanes_all(conn, eid),
        "peers": peers,
        "gaps": gaps,
        "counts": {
            "markets": len(markets),
            "markets_all": len(all_markets),
            "chapters": len(chapters),
            "buyers": len(buyers),
            "suppliers": len(suppliers),
            "sourcing": len(sourcing),
            "peer_gaps": len(peer_gaps),
            "lanes": len(lanes_all(conn, eid)),
        },
    }


def _market_months(conn: sqlite3.Connection, eid: str, market: str) -> int:
    row = conn.execute(
        f"""SELECT COUNT(DISTINCT t.month) AS n FROM trade_records t
            WHERE t.entity_id = ? AND t.partner_country = ? AND {VALID_SQL} AND {EXPORT_SQL}""",
        (eid, market),
    ).fetchone()
    return int(row["n"] or 0)


def market_chapter_matrix(conn: sqlite3.Connection, country: str, limit: int = 8) -> dict:
    top = _rows(
        conn,
        """SELECT market, SUM(export_usd) AS usd FROM v_market_chapter
           WHERE country_code = ? GROUP BY market ORDER BY usd DESC LIMIT ?""",
        (country.upper(), limit),
    )
    markets = [r["market"] for r in top]
    chapters = [r[0] for r in _rows(
        conn,
        """SELECT chapter FROM v_market_chapter WHERE country_code = ?
           GROUP BY chapter ORDER BY SUM(export_usd) DESC LIMIT 8""",
        (country.upper(),),
    )]
    cells = {}
    for r in _rows(
        conn,
        """SELECT market, chapter, export_usd, entities FROM v_market_chapter
           WHERE country_code = ?""",
        (country.upper(),),
    ):
        if r["market"] in markets and r["chapter"] in chapters:
            cells[(r["market"], r["chapter"])] = {
                "usd": round(float(r["export_usd"] or 0), 2),
                "entities": int(r["entities"]),
            }
    in_view: dict[str, float] = {}
    for (mkt, _ch), cell in cells.items():
        in_view[mkt] = in_view.get(mkt, 0.0) + cell["usd"]
    return {
        "country": country.upper(),
        "markets": [
            {
                "code": m,
                "usd": round(float(next((r["usd"] for r in top if r["market"] == m), 0) or 0), 2),
                "usd_in_view": round(in_view.get(m, 0.0), 2),
            }
            for m in markets
        ],
        "chapters": chapters,
        "cells": [
            {"market": m, "chapter": c, "usd": cells[(m, c)]["usd"], "entities": cells[(m, c)]["entities"]}
            for m in markets for c in chapters if (m, c) in cells
        ],
    }
