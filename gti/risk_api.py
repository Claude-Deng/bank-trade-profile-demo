"""GTI 6.1 — cross-enterprise risk & compliance endpoints.

All figures are projections over the existing event / case / penalty tables.
The demo dataset is synthetic; every response says so explicitly.
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Query

router = APIRouter(prefix="/v1/risk", tags=["risk"])

DISCLAIMER = "Synthetic demo events; not a regulatory filing."

LEGAL = ("court_case", "judgment", "investigation", "arbitration", "lawsuit", "ip_dispute")
REGULATORY = ("administrative_penalty", "safety_penalty", "environmental_penalty", "tax_penalty",
              "customs_penalty", "regulatory_action", "licence_revoked", "product_recall")
BUSINESS = ("address_change", "scope_change", "shareholder_change", "capital_change",
            "legal_rep_change", "operating_abnormal", "abnormal_operation", "delisting_risk",
            "tender_bid", "tender_win", "tender_loss")

GROUPS = {"legal": LEGAL, "regulatory": REGULATORY, "business": BUSINESS}


def _ph(values):
    return "(" + ",".join("?" for _ in values) + ")"


def _con():
    from gti import db as dbm

    con = dbm.connect()
    con.row_factory = sqlite3.Row
    return con


def _event_rows(con, category, limit, offset, country=None, q=None):
    types = GROUPS.get(category) or tuple()
    where, args = [], []
    if types:
        where.append("e.event_type IN " + _ph(types))
        args += list(types)
    if country:
        where.append("e.country_code = ?")
        args.append(country.upper())
    if q:
        where.append("(e.title_zh LIKE ? OR e.title_en LIKE ?)")
        args += ["%" + q + "%", "%" + q + "%"]
    cond = ("WHERE " + " AND ".join(where)) if where else ""
    total = con.execute(f"SELECT COUNT(*) FROM entity_events e {cond}", args).fetchone()[0]
    rows = con.execute(
        f"""SELECT e.event_id, e.uid, e.country_code, e.category, e.event_type, e.title_zh,
                   e.title_en, e.severity, e.event_date, e.amount_usd, e.status,
                   e.evidence_no, e.evidence_authority, e.provenance,
                   x.entity_name, x.uid AS entity_uid
              FROM entity_events e LEFT JOIN entities x ON x.entity_id = e.entity_id
              {cond} ORDER BY e.event_date DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
    items = [dict(r) for r in rows]
    for it in items:
        it["detail_href"] = "#/entity/" + (it.get("entity_uid") or "")
    return total, items


@router.get("/overview")
def overview():
    con = _con()
    by_cat = {r[0]: r[1] for r in con.execute(
        "SELECT category, COUNT(*) FROM entity_events GROUP BY 1").fetchall()}
    by_sev = {r[0]: r[1] for r in con.execute(
        "SELECT severity, COUNT(*) FROM entity_events GROUP BY 1").fetchall()}
    categories = []
    for key, types in GROUPS.items():
        marks = ",".join("?" * len(types))
        n = con.execute("SELECT COUNT(*) FROM entity_events WHERE event_type IN (%s)" % marks, list(types)).fetchone()[0]
        row = {"category": key, "events": n}
        if key == "legal":
            row["cases"] = con.execute("SELECT COUNT(*) FROM legal_cases").fetchone()[0]
        if key == "regulatory":
            row["penalties"] = con.execute("SELECT COUNT(*) FROM penalties").fetchone()[0]
        categories.append(row)
    totals = {
        "events": con.execute("SELECT COUNT(*) FROM entity_events").fetchone()[0],
        "legal": con.execute("SELECT COUNT(*) FROM legal_cases").fetchone()[0],
        "penalties": con.execute("SELECT COUNT(*) FROM penalties").fetchone()[0],
        "ip": con.execute("SELECT COUNT(*) FROM ip_assets").fetchone()[0],
    }
    top = [dict(r) for r in con.execute(
        """SELECT x.uid, x.entity_name, x.country_code, COUNT(*) AS events
             FROM entity_events e JOIN entities x ON x.entity_id = e.entity_id
            GROUP BY x.entity_id ORDER BY events DESC LIMIT 8""").fetchall()]
    recent = [dict(r) for r in con.execute(
        """SELECT e.uid, e.event_type, e.title_zh, e.title_en, e.severity, e.event_date,
                  x.entity_name, x.uid AS entity_uid
             FROM entity_events e LEFT JOIN entities x ON x.entity_id = e.entity_id
            ORDER BY e.event_date DESC LIMIT 6""").fetchall()]
    return {"totals": totals, "by_category": by_cat,
        "categories": categories, "by_severity": by_sev,
            "top_companies": top, "recent": recent,
            "disclaimer": "Synthetic demo events; not a regulatory filing."}


@router.get("/events")
def events(category: str = Query("all"), limit: int = Query(30, ge=1, le=200),
           offset: int = Query(0, ge=0), country: str | None = None, q: str | None = None):
    con = _con()
    if category in ("all", ""):
        where, args = [], []
        if country:
            where.append("e.country_code = ?")
            args.append(country.upper())
        if q:
            where.append("(e.title_zh LIKE ? OR e.title_en LIKE ?)")
            args += ["%" + q + "%", "%" + q + "%"]
        cond = ("WHERE " + " AND ".join(where)) if where else ""
        total = con.execute(f"SELECT COUNT(*) FROM entity_events e {cond}", args).fetchone()[0]
        rows = con.execute(
            f"""SELECT e.*, x.entity_name, x.uid AS entity_uid FROM entity_events e
                  LEFT JOIN entities x ON x.entity_id = e.entity_id {cond}
                 ORDER BY e.event_date DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
        items = [dict(r) for r in rows]
        for it in items:
            it["detail_href"] = "#/entity/" + (it.get("entity_uid") or "")
        return {"total": total, "items": items}
    total, items = _event_rows(con, category, limit, offset, country, q)
    return {"total": total, "items": items}


@router.get("/legal-cases")
def legal_cases(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0),
                country: str | None = None):
    con = _con()
    where, args = [], []
    if country:
        where.append("x.country_code = ?")
        args.append(country.upper())
    cond = ("WHERE " + " AND ".join(where)) if where else ""
    total = con.execute(
        f"SELECT COUNT(*) FROM legal_cases c JOIN entities x ON x.entity_id = c.entity_id {cond}",
        args).fetchone()[0]
    rows = con.execute(
        f"""SELECT c.case_id, c.case_no, c.cause, c.role, c.court, c.filed_at, c.status,
                   c.amount_usd, c.result, c.provenance, x.entity_name, x.uid AS entity_uid
              FROM legal_cases c JOIN entities x ON x.entity_id = c.entity_id {cond}
             ORDER BY c.filed_at DESC LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
    return {"total": total, "items": [dict(r) for r in rows]}


@router.get("/penalties")
def penalties(limit: int = Query(30, ge=1, le=200), offset: int = Query(0, ge=0)):
    con = _con()
    total = con.execute("SELECT COUNT(*) FROM penalties").fetchone()[0]
    rows = con.execute(
        """SELECT p.penalty_id, p.authority, p.penalty_type, p.reason, p.amount_usd,
                  p.decided_at, p.status, p.provenance, x.entity_name, x.uid AS entity_uid
             FROM penalties p LEFT JOIN entities x ON x.entity_id = p.entity_id
            ORDER BY p.decided_at DESC LIMIT ? OFFSET ?""", (limit, offset)).fetchall()
    return {"total": total, "items": [dict(r) for r in rows]}


@router.get("/relationships")
def relationships(limit: int = Query(20, ge=1, le=100)):
    """Groups whose members carry the most risk events (relationship risk proxy)."""
    con = _con()
    rows = con.execute(
        """SELECT g.group_id, MAX(g.group_name) AS group_name, COUNT(DISTINCT g.member_uid) AS members,
                  SUM((SELECT COUNT(*) FROM entity_events e WHERE e.entity_id = g.member_uid)) AS events
             FROM group_members g GROUP BY g.group_id
            HAVING events > 0 ORDER BY events DESC LIMIT ?""", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows],
            "note": "Relationship risk is the sum of member events; it is not a legal finding."}


@router.get("/monitor/events")
def monitor_events(uids: str = Query(""), sub: str = Query("updates"), limit: int = Query(60, ge=1, le=200)):
    """Single-query feed for the monitoring centre (watchlist uids supplied by the client)."""
    con = _con()
    ids = [u.strip() for u in uids.split(",") if u.strip()][:50]
    if not ids:
        return {"items": [], "sub": sub, "disclaimer": DISCLAIMER}
    marks = ",".join("?" * len(ids))
    params = list(ids)
    extra = ""
    if sub == "alerts":
        extra = " AND e.severity >= 3"
    elif sub == "changes":
        extra = " AND (lower(e.event_type) LIKE '%change%' OR lower(e.event_type) LIKE '%shareholder%' OR lower(e.event_type) LIKE '%capital%')"
    rows = con.execute(
        f"""SELECT e.event_id, e.event_date, e.event_type, e.category, e.title_zh, e.title_en,
                   e.severity, e.amount_usd, x.uid AS entity_uid, x.entity_name
              FROM entity_events e LEFT JOIN entities x ON x.entity_id = e.entity_id
             WHERE x.uid IN ({marks}){extra}
             ORDER BY e.event_date DESC LIMIT ?""",
        params + [limit]).fetchall()
    items = [dict(r) for r in rows]
    return {"items": items, "sub": sub, "count": len(items), "disclaimer": DISCLAIMER}
