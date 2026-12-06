"""GTI 6.1 — cross-enterprise business & trade endpoints.

Thin projections over trade_records / bl_records / buyers. They exist so the
"Business & Trade" module has a real global view instead of duplicating the
company page.
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Query

router = APIRouter(prefix="/v1/trade", tags=["trade"])

EXPORT = "lower(t.direction) IN ('e','export')"
IMPORT = "lower(t.direction) IN ('i','import')"


def _con():
    from gti import db as dbm

    con = dbm.connect()
    con.row_factory = sqlite3.Row
    return con


def _where(country=None, hs=None, direction=None, q=None, start=None, end=None):
    where, args = ["t.amount_usd > 0", "COALESCE(t.transit_flag,0) = 0"], []
    if country:
        where.append("t.country_code = ?")
        args.append(country.upper())
    if hs:
        where.append("t.hs_code LIKE ?")
        args.append(hs + "%")
    if direction == "export":
        where.append(EXPORT)
    elif direction == "import":
        where.append(IMPORT)
    if q:
        where.append("x.entity_name LIKE ?")
        args.append("%" + q + "%")
    if start:
        where.append("t.month >= ?")
        args.append(start)
    if end:
        where.append("t.month <= ?")
        args.append(end)
    return " AND ".join(where), args


@router.get("/overview")
def overview(country: str | None = None):
    con = _con()
    cond, args = _where(country=country)
    row = con.execute(
        f"""SELECT COUNT(*) AS records, ROUND(SUM(t.amount_usd),2) AS value,
                   COUNT(DISTINCT t.entity_id) AS companies,
                   COUNT(DISTINCT t.partner_country) AS countries,
                   COUNT(DISTINCT t.hs_code) AS products,
                   MIN(t.month) AS first_month, MAX(t.month) AS last_month
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond}""", args).fetchone()
    monthly = [dict(r) for r in con.execute(
        f"""SELECT t.month,
                   ROUND(SUM(CASE WHEN {EXPORT} THEN t.amount_usd ELSE 0 END),2) AS export_usd,
                   ROUND(SUM(CASE WHEN {IMPORT} THEN t.amount_usd ELSE 0 END),2) AS import_usd
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.month ORDER BY t.month DESC LIMIT 24""", args).fetchall()]
    monthly.reverse()
    countries = [dict(r) for r in con.execute(
        f"""SELECT t.partner_country AS code, ROUND(SUM(t.amount_usd),2) AS usd,
                   COUNT(*) AS records
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.partner_country ORDER BY usd DESC LIMIT 8""", args).fetchall()]
    chapters = [dict(r) for r in con.execute(
        f"""SELECT t.hs_chapter AS chapter, ROUND(SUM(t.amount_usd),2) AS usd,
                   COUNT(*) AS records
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.hs_chapter ORDER BY usd DESC LIMIT 8""", args).fetchall()]
    return {"totals": dict(row), "monthly": monthly, "countries": countries,
            "chapters": chapters, "disclaimer": "Synthetic demo trade records."}


@router.get("/records")
def records(limit: int = Query(50, ge=1, le=300), offset: int = Query(0, ge=0),
            country: str | None = None, hs: str | None = None, q: str | None = None,
            direction: str | None = None):
    con = _con()
    cond, args = _where(country=country, hs=hs, q=q, direction=direction)
    total = con.execute(
        f"SELECT COUNT(*) FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id WHERE {cond}",
        args).fetchone()[0]
    rows = con.execute(
        f"""SELECT t.record_id, t.month, CASE WHEN lower(t.direction) IN ('e','export') THEN 'export' ELSE 'import' END AS direction, t.hs_code, t.hs_chapter,
                   t.partner_country, t.amount_usd, t.quantity, t.unit, t.currency,
                   x.uid AS entity_uid, x.entity_name
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} ORDER BY t.amount_usd DESC LIMIT ? OFFSET ?""",
        args + [limit, offset]).fetchall()
    return {"total": total, "items": [dict(r) for r in rows]}


@router.get("/products")
def products(country: str | None = None, limit: int = Query(20, ge=1, le=100)):
    con = _con()
    cond, args = _where(country=country)
    rows = con.execute(
        f"""SELECT t.hs_code, MAX(t.hs_chapter) AS chapter, COUNT(*) AS records,
                   COUNT(DISTINCT t.entity_id) AS companies,
                   ROUND(SUM(t.amount_usd),2) AS usd
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.hs_code ORDER BY usd DESC LIMIT ?""",
        args + [limit]).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/partners")
def partners(country: str | None = None, limit: int = Query(20, ge=1, le=100)):
    con = _con()
    cond, args = _where(country=country)
    rows = con.execute(
        f"""SELECT t.partner_country AS code, COUNT(*) AS records,
                   COUNT(DISTINCT t.entity_id) AS companies,
                   ROUND(SUM(CASE WHEN {EXPORT} THEN t.amount_usd ELSE 0 END),2) AS export_usd,
                   ROUND(SUM(CASE WHEN {IMPORT} THEN t.amount_usd ELSE 0 END),2) AS import_usd
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.partner_country ORDER BY records DESC LIMIT ?""",
        args + [limit]).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/buyers")
def buyers(limit: int = Query(20, ge=1, le=100)):
    con = _con()
    rows = con.execute(
        """SELECT b.buyer_id, b.name, b.city, b.country_code, COUNT(*) AS shipments,
                  ROUND(SUM(r.amount_usd),2) AS usd, MAX(r.declaration_date) AS last_seen
             FROM bl_records r JOIN buyers b ON b.buyer_id = r.importer_id
            GROUP BY b.buyer_id ORDER BY usd DESC LIMIT ?""", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/suppliers")
def suppliers(limit: int = Query(20, ge=1, le=100)):
    con = _con()
    rows = con.execute(
        """SELECT p.supplier_uid, p.supplier_country, COUNT(*) AS purchases,
                  ROUND(SUM(p.purchase_amount_usd),2) AS usd, COUNT(DISTINCT p.buyer_id) AS buyers
             FROM buyer_purchases p WHERE p.supplier_uid IS NOT NULL
            GROUP BY p.supplier_uid ORDER BY usd DESC LIMIT ?""", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/markets")
def markets(country: str | None = None, limit: int = Query(20, ge=1, le=100)):
    con = _con()
    cond, args = _where(country=country)
    rows = con.execute(
        f"""SELECT t.partner_country AS code, COUNT(DISTINCT t.entity_id) AS exporters,
                   COUNT(*) AS records, ROUND(SUM(t.amount_usd),2) AS usd
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} AND {EXPORT}
             GROUP BY t.partner_country ORDER BY usd DESC LIMIT ?""", args + [limit]).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/trends")
def trends(country: str | None = None):
    con = _con()
    cond, args = _where(country=country)
    rows = con.execute(
        f"""SELECT t.month,
                   ROUND(SUM(CASE WHEN {EXPORT} THEN t.amount_usd ELSE 0 END),2) AS export_usd,
                   ROUND(SUM(CASE WHEN {IMPORT} THEN t.amount_usd ELSE 0 END),2) AS import_usd,
                   COUNT(*) AS records
              FROM trade_records t JOIN entities x ON x.entity_id = t.entity_id
             WHERE {cond} GROUP BY t.month ORDER BY t.month""", args).fetchall()
    return {"items": [dict(r) for r in rows]}
