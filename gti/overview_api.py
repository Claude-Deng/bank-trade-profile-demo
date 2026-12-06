"""GEI 6.3 - Global Intelligence Overview aggregation.

One read-only endpoint that answers "what does GEI know" at the enterprise
level: coverage, ownership/management, legal/regulatory, IP, licences,
geography, industries, featured enterprises and groups, relationship and risk
highlights, recent events and deterministic AI highlights.

Every figure is counted from an existing table; nothing is generated here.
"""
from __future__ import annotations

import sqlite3
from typing import Any, Dict, List

from fastapi import APIRouter, Request

router = APIRouter(prefix="/v1/intelligence", tags=["intelligence"])

LEGAL_CATEGORIES = ("judicial",)
REGULATORY_CATEGORIES = ("admin",)


def _one(conn: sqlite3.Connection, sql: str, args=()) -> int:
    row = conn.execute(sql, args).fetchone()
    return int(row[0] or 0) if row else 0


def _rows(conn: sqlite3.Connection, sql: str, args=()) -> List[sqlite3.Row]:
    return list(conn.execute(sql, args).fetchall())


def _name(row: sqlite3.Row, country: str | None = None) -> str:
    return row["legal_name"] or row["entity_name"] if "legal_name" in row.keys() else row["entity_name"]


def _country_labels(conn: sqlite3.Connection) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for r in _rows(conn, "SELECT code, label, label_en, label_vi FROM countries"):
        out[r["code"]] = {"zh": r["label"], "en": r["label_en"] or r["label"], "vi": r["label_vi"] or r["label_en"] or r["label"]}
    return out


def _coverage(conn: sqlite3.Connection) -> Dict[str, Any]:
    entities = _one(conn, "SELECT COUNT(*) FROM entities")
    countries = _one(conn, "SELECT COUNT(DISTINCT country_code) FROM entities WHERE country_code IS NOT NULL AND country_code <> ''")
    people = _one(conn, "SELECT COUNT(*) FROM persons")
    relationships = _one(conn, "SELECT COUNT(*) FROM entity_relations")
    groups = _one(conn, "SELECT COUNT(DISTINCT group_id) FROM group_members")
    trade_entities = _one(conn, "SELECT COUNT(DISTINCT entity_id) FROM trade_records")
    return {
        "enterprise_count": entities,
        "country_count": countries,
        "people_count": people,
        "relationship_count": relationships,
        "group_count": groups,
        "entities_with_trade": trade_entities,
    }


def _intelligence(conn: sqlite3.Connection) -> Dict[str, Any]:
    legal = _one(conn, "SELECT COUNT(*) FROM entity_events WHERE category = 'judicial'")
    regulatory = _one(conn, "SELECT COUNT(*) FROM entity_events WHERE category = 'admin'")
    events = _one(conn, "SELECT COUNT(*) FROM entity_events")
    return {
        "ownership_records": _one(conn, "SELECT COUNT(*) FROM shareholders"),
        "management_records": _one(conn, "SELECT COUNT(*) FROM officers"),
        "legal_events": legal,
        "regulatory_events": regulatory,
        "all_events": events,
        "ip_records": _one(conn, "SELECT COUNT(*) FROM ip_assets"),
        "licence_records": _one(conn, "SELECT COUNT(*) FROM licenses"),
    }


def _geography(conn: sqlite3.Connection, labels: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT e.country_code AS code, COUNT(*) AS entities,
               COUNT(DISTINCT e.industry) AS industries,
               SUM(CASE WHEN e.entity_id IN (SELECT entity_id FROM trade_records) THEN 1 ELSE 0 END) AS with_trade
        FROM entities e
        WHERE e.country_code IS NOT NULL AND e.country_code <> ''
        GROUP BY e.country_code
        ORDER BY entities DESC
    """)
    out = []
    for r in rows:
        lab = labels.get(r["code"], {"zh": r["code"], "en": r["code"], "vi": r["code"]})
        out.append({"code": r["code"], "label": lab, "entities": r["entities"],
                    "industries": r["industries"], "with_trade": r["with_trade"]})
    return out


def _industries(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT e.industry AS industry, COUNT(*) AS entities,
               COUNT(DISTINCT e.country_code) AS countries
        FROM entities e
        WHERE e.industry IS NOT NULL AND e.industry <> ''
        GROUP BY e.industry
        ORDER BY entities DESC
        LIMIT 10
    """)
    out = []
    for r in rows:
        sample = conn.execute("""
            SELECT e.uid, e.entity_name, e.country_code
            FROM entities e
            WHERE e.industry = ? AND e.uid IS NOT NULL
            ORDER BY LENGTH(e.entity_name) DESC
            LIMIT 1
        """, (r["industry"],)).fetchone()
        label_en = None
        try:
            row = conn.execute("SELECT label_en FROM industries WHERE industry = ? LIMIT 1", (r["industry"],)).fetchone()
            label_en = row[0] if row else None
        except sqlite3.Error:
            label_en = None
        out.append({
            "industry": r["industry"], "label_en": label_en,
            "entities": r["entities"], "countries": r["countries"],
            "sample": {"uid": sample["uid"], "name": sample["entity_name"],
                       "country": sample["country_code"]} if sample else None,
        })
    return out


def _featured(conn: sqlite3.Connection, labels: Dict[str, Dict[str, str]], limit: int = 8) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT e.entity_id, e.uid, e.entity_name, e.legal_name, e.country_code, e.industry,
               e.status, e.data_status, e.identity_status,
               (SELECT COUNT(*) FROM shareholders s WHERE s.entity_id = e.entity_id) AS shareholders,
               (SELECT COUNT(*) FROM officers o WHERE o.entity_id = e.entity_id) AS officers,
               (SELECT COUNT(*) FROM ip_assets i WHERE i.entity_id = e.entity_id) AS ip,
               (SELECT COUNT(*) FROM licenses l WHERE l.entity_id = e.entity_id) AS licences,
               (SELECT COUNT(*) FROM entity_events v WHERE v.entity_id = e.entity_id) AS events,
               (SELECT COUNT(*) FROM entity_relations r WHERE r.src_uid = e.uid OR r.dst_uid = e.uid) AS relations,
               (SELECT COUNT(*) FROM trade_records t WHERE t.entity_id = e.entity_id) AS trade_records
        FROM entities e
        WHERE e.uid IS NOT NULL
        ORDER BY (
            (CASE WHEN (SELECT COUNT(*) FROM shareholders s WHERE s.entity_id = e.entity_id) > 0 THEN 1 ELSE 0 END) +
            (CASE WHEN (SELECT COUNT(*) FROM officers o WHERE o.entity_id = e.entity_id) > 0 THEN 1 ELSE 0 END) +
            (CASE WHEN (SELECT COUNT(*) FROM ip_assets i WHERE i.entity_id = e.entity_id) > 0 THEN 1 ELSE 0 END) +
            (CASE WHEN (SELECT COUNT(*) FROM licenses l WHERE l.entity_id = e.entity_id) > 0 THEN 1 ELSE 0 END) +
            (CASE WHEN (SELECT COUNT(*) FROM entity_events v WHERE v.entity_id = e.entity_id) > 0 THEN 1 ELSE 0 END) +
            (CASE WHEN (SELECT COUNT(*) FROM entity_relations r WHERE r.src_uid = e.uid OR r.dst_uid = e.uid) > 0 THEN 1 ELSE 0 END)
        ) DESC, relations DESC, trade_records DESC
        LIMIT ?
    """, (limit,))
    out = []
    for r in rows:
        dims = sum(1 for k in ("shareholders", "officers", "ip", "licences", "events", "relations") if r[k] > 0)
        lab = labels.get(r["country_code"], {"zh": r["country_code"], "en": r["country_code"], "vi": r["country_code"]})
        out.append({
            "uid": r["uid"], "name": r["legal_name"] or r["entity_name"],
            "country": r["country_code"], "country_label": lab, "industry": r["industry"],
            "status": r["status"], "data_status": r["data_status"],
            "dimensions": dims,
            "counts": {"shareholders": r["shareholders"], "officers": r["officers"], "ip": r["ip"],
                       "licences": r["licences"], "events": r["events"], "relations": r["relations"],
                       "trade_records": r["trade_records"]},
        })
    return out


def _groups(conn: sqlite3.Connection, labels: Dict[str, Dict[str, str]], limit: int = 4) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT g.group_id, g.group_name, COUNT(DISTINCT g.member_uid) AS members,
               COUNT(DISTINCT e.country_code) AS countries
        FROM group_members g
        LEFT JOIN entities e ON e.uid = g.member_uid
        GROUP BY g.group_id, g.group_name
        ORDER BY members DESC
        LIMIT ?
    """, (limit,))
    out = []
    for r in rows:
        sample = conn.execute("""
            SELECT e.uid, e.entity_name, e.country_code FROM group_members g
            JOIN entities e ON e.uid = g.member_uid
            WHERE g.group_id = ? ORDER BY g.share_pct DESC LIMIT 1
        """, (r["group_id"],)).fetchone()
        out.append({"group_id": r["group_id"], "name": r["group_name"],
                    "members": r["members"], "countries": r["countries"],
                    "sample": {"uid": sample["uid"], "name": sample["entity_name"]} if sample else None})
    return out


def _relationship_highlights(conn: sqlite3.Connection, labels: Dict[str, Dict[str, str]], limit: int = 6) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT r.rel_id, r.src_uid, r.dst_uid, r.relation_type, r.weight, r.since,
               a.entity_name AS src_name, b.entity_name AS dst_name,
               a.country_code AS src_country, b.country_code AS dst_country
        FROM entity_relations r
        JOIN entities a ON a.uid = r.src_uid
        JOIN entities b ON b.uid = r.dst_uid
        WHERE r.relation_type = 'shareholder' AND a.entity_id <> b.entity_id
        ORDER BY (a.country_code <> b.country_code) DESC, r.weight DESC
        LIMIT ?
    """, (limit,))
    out = []
    for r in rows:
        out.append({
            "src": {"uid": r["src_uid"], "name": r["src_name"], "country": r["src_country"]},
            "dst": {"uid": r["dst_uid"], "name": r["dst_name"], "country": r["dst_country"]},
            "relation_type": r["relation_type"], "weight": r["weight"], "since": r["since"],
            "cross_border": r["src_country"] != r["dst_country"],
        })
    return out


def _risk_highlights(conn: sqlite3.Connection, labels: Dict[str, Dict[str, str]], limit: int = 8) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT v.event_id, v.uid, v.category, v.event_type, v.title_zh, v.title_en,
               v.severity, v.event_date, v.amount_usd, v.status,
               e.entity_name, e.legal_name, e.country_code
        FROM entity_events v
        JOIN entities e ON e.uid = v.uid
        WHERE v.category IN ('judicial', 'admin') AND v.severity >= 2
        ORDER BY v.severity DESC, v.event_date DESC
        LIMIT ?
    """, (limit,))
    out = []
    for r in rows:
        out.append({
            "event_id": r["event_id"], "uid": r["uid"],
            "entity": r["legal_name"] or r["entity_name"], "country": r["country_code"],
            "category": r["category"], "event_type": r["event_type"],
            "title_zh": r["title_zh"], "title_en": r["title_en"],
            "severity": r["severity"], "event_date": r["event_date"],
            "amount_usd": r["amount_usd"], "status": r["status"],
        })
    return out


def _recent_events(conn: sqlite3.Connection, limit: int = 10) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT v.event_id, v.uid, v.category, v.event_type, v.title_zh, v.title_en,
               v.severity, v.event_date, e.entity_name, e.legal_name, e.country_code
        FROM entity_events v
        JOIN entities e ON e.uid = v.uid
        ORDER BY v.event_date DESC
        LIMIT ?
    """, (limit,))
    return [{
        "event_id": r["event_id"], "uid": r["uid"], "category": r["category"],
        "event_type": r["event_type"], "title_zh": r["title_zh"], "title_en": r["title_en"],
        "severity": r["severity"], "event_date": r["event_date"],
        "entity": r["legal_name"] or r["entity_name"], "country": r["country_code"],
    } for r in rows]


def _ai_highlights(featured: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for f in featured[:3]:
        counts = f["counts"]
        if counts["events"] >= 10 or counts["shareholders"] >= 3:
            key = "coverage"
        elif counts["relations"] >= 3:
            key = "network"
        else:
            key = "profile"
        out.append({"uid": f["uid"], "name": f["name"], "key": key,
                    "dimensions": f["dimensions"], "counts": counts})
    return out


def build_overview(conn: sqlite3.Connection) -> Dict[str, Any]:
    labels = _country_labels(conn)
    featured = _featured(conn, labels)
    return {
        "coverage": _coverage(conn),
        "intelligence": _intelligence(conn),
        "geography": _geography(conn, labels),
        "industries": _industries(conn),
        "featured_enterprises": featured,
        "featured_groups": _groups(conn, labels),
        "relationship_highlights": _relationship_highlights(conn, labels),
        "risk_highlights": _risk_highlights(conn, labels),
        "recent_enterprise_events": _recent_events(conn),
        "ai_highlights": _ai_highlights(featured),
        "data_quality": {
            "synthetic_data": True,
            "coverage_notes": [
                "Enterprise, ownership, legal, IP, licence and trade records in this demo are synthetic.",
                "Country coverage reflects entities recorded in the demo dataset, not global registry coverage.",
                "No real-time monitoring feed is connected.",
            ],
        },
    }


@router.get("/overview")
def overview(request: Request) -> Dict[str, Any]:
    from gti import db as dbm
    conn = dbm.connect()
    conn.row_factory = sqlite3.Row
    try:
        return build_overview(conn)
    finally:
        conn.close()
