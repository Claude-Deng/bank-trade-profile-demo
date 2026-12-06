"""GTI 6.1 — cross-enterprise directory endpoints (persons, groups).

Read-only projections over the existing person / group tables.  Nothing here
writes to the database, and every row keeps its provenance fields so the UI can
show a confidence badge.
"""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Query

router = APIRouter(prefix="/v1", tags=["directory"])

LEGAL = ("court_case", "judgment", "investigation", "arbitration", "lawsuit", "ip_dispute")


def _conn(conn):
    return conn


@router.get("/persons")
def persons(q: str = Query("", max_length=80), limit: int = Query(25, ge=1, le=100),
            offset: int = Query(0, ge=0), country: str | None = None):
    from gti import db as dbm

    con = dbm.connect()
    con.row_factory = sqlite3.Row
    where, args = [], []
    if q.strip():
        where.append("(p.name_zh LIKE ? OR p.name_en LIKE ?)")
        like = "%" + q.strip() + "%"
        args += [like, like]
    if country:
        where.append("p.country_code = ?")
        args.append(country.upper())
    cond = ("WHERE " + " AND ".join(where)) if where else ""
    total = con.execute(f"SELECT COUNT(*) FROM persons p {cond}", args).fetchone()[0]
    rows = con.execute(
        f"""SELECT p.person_uid, p.name_zh, p.name_en, p.country_code, p.province,
                   p.birth_year, p.provenance, p.as_of,
                   (SELECT COUNT(DISTINCT o.entity_id) FROM officers o WHERE o.person_uid = p.person_uid) AS companies,
                   (SELECT COUNT(*) FROM officers o2 WHERE o2.person_uid = p.person_uid) AS roles,
                   (SELECT e.entity_name FROM officers o JOIN entities e ON e.entity_id = o.entity_id
                     WHERE o.person_uid = p.person_uid AND o.until IS NULL
                     ORDER BY o.since DESC LIMIT 1) AS top_company
              FROM persons p {cond}
             ORDER BY companies DESC, p.name_zh
             LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
    items = [{
        "person_uid": r["person_uid"], "name": r["name_zh"], "name_en": r["name_en"],
        "country": r["country_code"], "province": r["province"], "birth_year": r["birth_year"],
        "companies": r["companies"], "roles": r["roles"], "top_company": r["top_company"],
        "provenance": r["provenance"], "as_of": r["as_of"],
        "href": "#/person/" + r["person_uid"],
    } for r in rows]
    return {"total": total, "items": items, "limit": limit, "offset": offset}


@router.get("/search/all")
def search_all(q: str = Query(..., min_length=1, max_length=80),
               limit: int = Query(10, ge=1, le=30)):
    """Grouped search across companies, people and groups for the search centre."""
    from gti import db as dbm
    from gti import repo

    con = dbm.connect()
    con.row_factory = sqlite3.Row
    try:
        companies = repo.list_entities(con, q=q, limit=limit, offset=0, sort="name")
        person_rows = con.execute(
            """SELECT p.person_uid, p.name_zh, p.name_en, p.country_code, p.province,
                      p.birth_year,
                      (SELECT COUNT(DISTINCT o.entity_id) FROM officers o WHERE o.person_uid = p.person_uid) AS companies
                 FROM persons p
                WHERE p.name_zh LIKE ? OR p.name_en LIKE ?
                ORDER BY companies DESC, p.name_zh LIMIT ?""",
            ("%" + q + "%", "%" + q + "%", limit)).fetchall()
        group_rows = con.execute(
            """SELECT g.group_id, MAX(g.group_name) AS group_name, COUNT(*) AS members,
                      COUNT(DISTINCT e.country_code) AS countries
                 FROM group_members g LEFT JOIN entities e ON e.entity_id = g.member_uid
                WHERE g.group_name LIKE ?
                GROUP BY g.group_id ORDER BY members DESC LIMIT ?""",
            ("%" + q + "%", limit)).fetchall()
        return {
            "q": q,
            "companies": {"total": companies["total"], "items": companies["items"]},
            "people": {"total": len(person_rows), "items": [{
                "person_uid": r["person_uid"], "name": r["name_zh"], "name_en": r["name_en"],
                "country": r["country_code"], "province": r["province"],
                "birth_year": r["birth_year"], "companies": r["companies"],
                "href": "#/person/" + r["person_uid"]} for r in person_rows]},
            "groups": {"total": len(group_rows), "items": [{
                "group_id": r["group_id"], "name": r["group_name"], "members": r["members"],
                "countries": r["countries"], "href": "#/group/" + r["group_id"]} for r in group_rows]},
        }
    finally:
        con.close()


@router.get("/groups")
def groups(q: str = Query("", max_length=80), limit: int = Query(25, ge=1, le=100),
           offset: int = Query(0, ge=0)):
    from gti import db as dbm

    con = dbm.connect()
    con.row_factory = sqlite3.Row
    where, args = [], []
    if q.strip():
        where.append("g.group_name LIKE ?")
        args.append("%" + q.strip() + "%")
    cond = ("WHERE " + " AND ".join(where)) if where else ""
    total = con.execute(
        f"SELECT COUNT(DISTINCT g.group_id) FROM group_members g {cond}", args).fetchone()[0]
    rows = con.execute(
        f"""SELECT g.group_id, MAX(g.group_name) AS group_name, COUNT(*) AS members,
                   COUNT(DISTINCT e.country_code) AS countries,
                   COUNT(DISTINCT e.industry) AS industries,
                   (SELECT e2.entity_name FROM group_members g2 JOIN entities e2 ON e2.entity_id = g2.member_uid
                     WHERE g2.group_id = g.group_id AND g2.relation = 'parent' LIMIT 1) AS core_company,
                   SUM(CASE WHEN g.relation = 'subsidiary' THEN 1 ELSE 0 END) AS subsidiaries
              FROM group_members g LEFT JOIN entities e ON e.entity_id = g.member_uid {cond}
             GROUP BY g.group_id
             ORDER BY members DESC
             LIMIT ? OFFSET ?""", args + [limit, offset]).fetchall()
    items = [{
        "group_id": r["group_id"], "name": r["group_name"], "members": r["members"],
        "countries": r["countries"], "industries": r["industries"],
        "core_company": r["core_company"], "subsidiaries": r["subsidiaries"],
        "href": "#/group/" + r["group_id"],
    } for r in rows]
    return {"total": total, "items": items, "limit": limit, "offset": offset}
