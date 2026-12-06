"""GEI 6.3.2 - Global Intelligence Overview with country context.

One read-only endpoint that answers "what does GEI know" for the whole dataset
or for one selected country.  Every number is counted from an existing table;
nothing is generated here.  Enterprise ranking is an explicit, reproducible
score, returned together with its reasons so the UI can explain it.
"""
from __future__ import annotations

import math
import sqlite3
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Request

from gti import industries as industry_dict

router = APIRouter(prefix="/v1/intelligence", tags=["intelligence"])

LEGAL_CATEGORIES = ("judicial",)
REGULATORY_CATEGORIES = ("admin",)

SCORE_MAX = {
    "profile": 10, "ownership": 20, "management": 15, "group": 10,
    "legal": 10, "ip": 15, "licence": 10, "trade": 10,
}


def _one(conn, sql, args=()) -> int:
    row = conn.execute(sql, args).fetchone()
    return int(row[0] or 0) if row and row[0] is not None else 0


def _rows(conn, sql, args=()):
    return list(conn.execute(sql, args).fetchall())


_COUNTRY_ZH = {
    "VN": "越南", "CN": "中国", "US": "美国", "JP": "日本", "DE": "德国", "KR": "韩国",
    "IT": "意大利", "MY": "马来西亚", "NL": "荷兰", "SE": "瑞典", "TH": "泰国", "TW": "中国台湾",
}

_COUNTRY_VI = {
    "VN": "Việt Nam", "CN": "Trung Quốc", "US": "Hoa Kỳ", "JP": "Nhật Bản", "DE": "Đức",
    "KR": "Hàn Quốc", "IT": "Ý", "MY": "Malaysia", "NL": "Hà Lan", "SE": "Thụy Điển",
    "TH": "Thái Lan", "TW": "Đài Loan",
}


def _country_labels(conn) -> Dict[str, Dict[str, str]]:
    out = {}
    for r in _rows(conn, "SELECT code, label, label_en, label_vi FROM countries"):
        out[r["code"]] = {"zh": _COUNTRY_ZH.get(r["code"]) or r["label"], "en": r["label_en"] or r["label"],
                          "vi": r["label_vi"] or _COUNTRY_VI.get(r["code"]) or r["label_en"] or r["label"]}
    return out


def _country_exists(conn, code: str) -> bool:
    return bool(_one(conn, "SELECT COUNT(*) FROM entities WHERE country_code = ?", (code,)))


def _where(country, alias="e"):
    return (" AND %s.country_code = ?" % alias, [country]) if country else ("", [])


def _coverage(conn, country=None) -> Dict[str, Any]:
    w, args = _where(country)
    entities = _one(conn, "SELECT COUNT(*) FROM entities e WHERE 1=1" + w, args)
    if country:
        people = _one(conn, """SELECT COUNT(DISTINCT o.person_uid) FROM officers o
                               JOIN entities e ON e.entity_id = o.entity_id WHERE 1=1""" + w, args)
        relations = _one(conn, """SELECT COUNT(*) FROM entity_relations r
                                  JOIN entities a ON a.uid = r.src_uid
                                  JOIN entities b ON b.uid = r.dst_uid
                                  WHERE (a.country_code = ? OR b.country_code = ?)""", (country, country))
        groups = _one(conn, """SELECT COUNT(DISTINCT g.group_id) FROM group_members g
                               JOIN entities e ON e.uid = g.member_uid WHERE 1=1""" + w, args)
        trade_entities = _one(conn, """SELECT COUNT(DISTINCT e.entity_id) FROM entities e
                                       WHERE e.entity_id IN (SELECT entity_id FROM trade_records)""" + w, args)
    else:
        people = _one(conn, "SELECT COUNT(*) FROM persons")
        relations = _one(conn, "SELECT COUNT(*) FROM entity_relations")
        groups = _one(conn, "SELECT COUNT(DISTINCT group_id) FROM group_members")
        trade_entities = _one(conn, "SELECT COUNT(DISTINCT entity_id) FROM trade_records")
    countries = _one(conn, """SELECT COUNT(DISTINCT country_code) FROM entities
                              WHERE country_code IS NOT NULL AND country_code <> ''""")
    return {
        "scope": country or "GLOBAL",
        "enterprise_count": entities,
        "country_count": countries if not country else 1,
        "people_count": people,
        "relationship_count": relations,
        "group_count": groups,
        "entities_with_trade": trade_entities,
    }


def _intelligence(conn, country=None) -> Dict[str, Any]:
    w, args = _where(country)
    legal = _one(conn, """SELECT COUNT(*) FROM entity_events e
                          WHERE category = 'judicial'""" + w, args)
    regulatory = _one(conn, """SELECT COUNT(*) FROM entity_events e
                               WHERE category = 'admin'""" + w, args)
    events = _one(conn, "SELECT COUNT(*) FROM entity_events e WHERE 1=1" + w, args)
    legal_cases = _one(conn, """SELECT COUNT(*) FROM legal_cases c
                                JOIN entities e ON e.entity_id = c.entity_id WHERE 1=1""" + w, args)
    penalties = _one(conn, """SELECT COUNT(*) FROM penalties p
                              JOIN entities e ON e.entity_id = p.entity_id WHERE 1=1""" + w, args)
    ip = _one(conn, """SELECT COUNT(*) FROM ip_assets i
                       JOIN entities e ON e.entity_id = i.entity_id WHERE 1=1""" + w, args)
    lic = _one(conn, """SELECT COUNT(*) FROM licenses l
                        JOIN entities e ON e.entity_id = l.entity_id WHERE 1=1""" + w, args)
    return {
        "ownership_records": _one(conn, """SELECT COUNT(*) FROM shareholders s
                                           JOIN entities e ON e.entity_id = s.entity_id WHERE 1=1""" + w, args),
        "management_records": _one(conn, """SELECT COUNT(*) FROM officers o
                                           JOIN entities e ON e.entity_id = o.entity_id WHERE 1=1""" + w, args),
        "legal_events": legal,
        "regulatory_events": regulatory,
        "all_events": events,
        "legal_cases": legal_cases,
        "penalties": penalties,
        "risk_signals_total": legal + regulatory + legal_cases + penalties,
        "ip_records": ip,
        "licence_records": lic,
    }


def _geography(conn, labels) -> List[Dict[str, Any]]:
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


def _industries(conn, country=None, limit=10) -> List[Dict[str, Any]]:
    w, args = _where(country)
    rows = _rows(conn, """
        SELECT e.industry AS industry, COUNT(*) AS entities,
               COUNT(DISTINCT e.country_code) AS countries
        FROM entities e
        WHERE e.industry IS NOT NULL AND e.industry <> ''""" + w + """
        GROUP BY e.industry
        ORDER BY entities DESC
        LIMIT ?
    """, args + [limit])
    out = []
    for r in rows:
        lab = industry_dict.labels(r["industry"])
        sample = conn.execute("""
            SELECT e.uid, e.entity_name, e.country_code
            FROM entities e WHERE e.industry = ? AND e.uid IS NOT NULL
            ORDER BY LENGTH(e.entity_name) DESC LIMIT 1
        """, (r["industry"],)).fetchone()
        out.append({
            "industry": r["industry"], "industry_key": lab["key"], "label": lab,
            "label_en": lab["en"], "entities": r["entities"], "countries": r["countries"],
            "sample": {"uid": sample["uid"], "name": sample["entity_name"],
                       "country": sample["country_code"]} if sample else None,
        })
    return out


def _score_row(r) -> Dict[str, Any]:
    """Explainable completeness score. Each dimension has a max and a reason."""
    counts = {
        "shareholders": r["shareholders"], "officers": r["officers"], "ip": r["ip"],
        "licences": r["licences"], "events": r["events"], "relations": r["relations"],
        "groups": r["groups"], "trade_months": r["trade_months"],
    }
    def scaled(n, k, mx):
        return round(mx * (1 - math.exp(-n / k)))

    parts = [
        ("profile", SCORE_MAX["profile"] if r["has_profile"] else 0, "企业简介" if r["has_profile"] else "无简介"),
        ("ownership", scaled(counts["shareholders"], 18, SCORE_MAX["ownership"]), "%d 条股东记录" % counts["shareholders"]),
        ("management", scaled(counts["officers"], 22, SCORE_MAX["management"]), "%d 位高管" % counts["officers"]),
        ("group", SCORE_MAX["group"] if counts["groups"] else 0, "集团成员 %d" % counts["groups"]),
        ("legal", scaled(counts["events"], 16, SCORE_MAX["legal"]), "%d 条风险事件" % counts["events"]),
        ("ip", scaled(counts["ip"], 14, SCORE_MAX["ip"]), "%d 项知识产权" % counts["ip"]),
        ("licence", scaled(counts["licences"], 10, SCORE_MAX["licence"]), "%d 项经营许可" % counts["licences"]),
        ("trade", scaled(counts["trade_months"], 30, SCORE_MAX["trade"]), "%d 个月贸易记录" % counts["trade_months"]),
    ]
    score = sum(p[1] for p in parts)
    band = "high" if score >= 70 else "medium" if score >= 40 else "low"
    return {"score": score, "band": band, "counts": counts,
            "reasons": [{"key": k, "points": pts, "max": SCORE_MAX[k], "detail": d}
                        for k, pts, d in parts if pts > 0]}


def _featured(conn, labels, country=None, limit=8) -> List[Dict[str, Any]]:
    w, args = _where(country)
    rows = _rows(conn, """
        SELECT e.entity_id, e.uid, e.entity_name, e.legal_name, e.country_code, e.industry,
               e.status, e.data_status, e.identity_status,
               (SELECT COUNT(*) FROM shareholders s WHERE s.entity_id = e.entity_id) AS shareholders,
               (SELECT COUNT(*) FROM officers o WHERE o.entity_id = e.entity_id) AS officers,
               (SELECT COUNT(*) FROM ip_assets i WHERE i.entity_id = e.entity_id) AS ip,
               (SELECT COUNT(*) FROM licenses l WHERE l.entity_id = e.entity_id) AS licences,
               (SELECT COUNT(*) FROM entity_events v WHERE v.entity_id = e.entity_id) AS events,
               (SELECT COUNT(*) FROM entity_relations r WHERE r.src_uid = e.uid OR r.dst_uid = e.uid) AS relations,
               (SELECT COUNT(*) FROM group_members g WHERE g.member_uid = e.uid) AS groups,
               (SELECT COUNT(DISTINCT t.month) FROM trade_records t WHERE t.entity_id = e.entity_id) AS trade_months,
               (SELECT COUNT(*) FROM entity_profile_ext p WHERE p.entity_id = e.entity_id) AS has_profile
        FROM entities e
        WHERE e.uid IS NOT NULL""" + w, args)
    scored = []
    for r in rows:
        s = _score_row(r)
        if s["score"] <= 0:
            continue
        lab = labels.get(r["country_code"], {"zh": r["country_code"], "en": r["country_code"], "vi": r["country_code"]})
        scored.append({
            "uid": r["uid"], "name": r["legal_name"] or r["entity_name"],
            "country": r["country_code"], "country_label": lab,
            "industry": r["industry"], "industry_label": industry_dict.labels(r["industry"]),
            "status": r["status"], "data_status": r["data_status"],
            "score": s["score"], "band": s["band"],
            "dimensions": len(s["reasons"]), "reasons": s["reasons"], "counts": s["counts"],
        })
    scored.sort(key=lambda x: (x["score"], x["counts"]["relations"], x["counts"]["trade_months"]), reverse=True)
    return scored[:limit]


def _groups(conn, labels, country=None, limit=4) -> List[Dict[str, Any]]:
    if country:
        rows = _rows(conn, """
            SELECT g.group_id, g.group_name,
                   COUNT(DISTINCT g.member_uid) AS members,
                   SUM(CASE WHEN e.country_code = ? THEN 1 ELSE 0 END) AS local_members,
                   COUNT(DISTINCT e.country_code) AS countries
            FROM group_members g LEFT JOIN entities e ON e.uid = g.member_uid
            GROUP BY g.group_id, g.group_name
            HAVING local_members > 0
            ORDER BY local_members DESC, members DESC
            LIMIT ?
        """, (country, limit))
    else:
        rows = _rows(conn, """
            SELECT g.group_id, g.group_name,
                   COUNT(DISTINCT g.member_uid) AS members,
                   COUNT(DISTINCT g.member_uid) AS local_members,
                   COUNT(DISTINCT e.country_code) AS countries
            FROM group_members g LEFT JOIN entities e ON e.uid = g.member_uid
            GROUP BY g.group_id, g.group_name
            ORDER BY members DESC
            LIMIT ?
        """, (limit,))
    out = []
    for r in rows:
        sample = conn.execute("""
            SELECT e.uid, e.entity_name FROM group_members g
            JOIN entities e ON e.uid = g.member_uid
            WHERE g.group_id = ? ORDER BY g.share_pct DESC LIMIT 1
        """, (r["group_id"],)).fetchone()
        out.append({"group_id": r["group_id"], "name": r["group_name"],
                    "members": r["members"], "local_members": r["local_members"],
                    "foreign_members": max(0, r["members"] - r["local_members"]),
                    "countries": r["countries"],
                    "sample": {"uid": sample["uid"], "name": sample["entity_name"]} if sample else None})
    return out


def _relations(conn, country=None, limit=6) -> List[Dict[str, Any]]:
    sql = """
        SELECT r.rel_id, r.src_uid, r.dst_uid, r.relation_type, r.since,
               a.entity_name AS src_name, b.entity_name AS dst_name,
               a.country_code AS src_country, b.country_code AS dst_country
        FROM entity_relations r
        JOIN entities a ON a.uid = r.src_uid
        JOIN entities b ON b.uid = r.dst_uid
        WHERE a.entity_id <> b.entity_id
    """
    args = []
    if country:
        sql += " AND (a.country_code = ? OR b.country_code = ?)"
        args = [country, country]
    sql += """ ORDER BY (a.country_code <> b.country_code) DESC, r.relation_type, r.since DESC LIMIT ?"""
    args.append(limit)
    out = []
    for r in _rows(conn, sql, args):
        cross = r["src_country"] != r["dst_country"]
        scope = "cross_border" if cross else ("local" if country else "domestic")
        out.append({
            "src": {"uid": r["src_uid"], "name": r["src_name"], "country": r["src_country"]},
            "dst": {"uid": r["dst_uid"], "name": r["dst_name"], "country": r["dst_country"]},
            "relation_type": r["relation_type"], "since": r["since"],
            "direction": ("controls" if r["relation_type"] == "subsidiary" else
                          "holds" if r["relation_type"] == "shareholder" else "linked"),
            "share_pct": None, "share_pct_status": "not_provided",
            "cross_border": cross, "scope": scope,
        })
    return out


def _risk_highlights(conn, country=None, limit=8) -> List[Dict[str, Any]]:
    w, args = _where(country)
    rows = _rows(conn, """
        SELECT v.event_id, v.uid, v.category, v.event_type, v.title_zh, v.title_en,
               v.severity, v.event_date, v.amount_usd, v.status,
               e.entity_name, e.legal_name, e.country_code
        FROM entity_events v JOIN entities e ON e.uid = v.uid
        WHERE v.category IN ('judicial', 'admin') AND v.severity >= 2""" + w + """
        ORDER BY v.severity DESC, v.event_date DESC LIMIT ?
    """, args + [limit])
    return [{
        "event_id": r["event_id"], "uid": r["uid"],
        "entity": r["legal_name"] or r["entity_name"], "country": r["country_code"],
        "category": r["category"], "event_type": r["event_type"],
        "title_zh": r["title_zh"], "title_en": r["title_en"],
        "severity": r["severity"], "event_date": r["event_date"],
        "amount_usd": r["amount_usd"], "status": r["status"],
    } for r in rows]


def _recent_events(conn, country=None, limit=8) -> List[Dict[str, Any]]:
    w, args = _where(country)
    rows = _rows(conn, """
        SELECT v.event_id, v.uid, v.category, v.event_type, v.title_zh, v.title_en,
               v.severity, v.event_date, e.entity_name, e.legal_name, e.country_code
        FROM entity_events v JOIN entities e ON e.uid = v.uid
        WHERE 1=1""" + w + """
        ORDER BY v.event_date DESC LIMIT ?
    """, args + [limit])
    return [{
        "event_id": r["event_id"], "uid": r["uid"], "category": r["category"],
        "event_type": r["event_type"], "title_zh": r["title_zh"], "title_en": r["title_en"],
        "severity": r["severity"], "event_date": r["event_date"],
        "entity": r["legal_name"] or r["entity_name"], "country": r["country_code"],
    } for r in rows]


def _ai_highlights(featured, country=None) -> List[Dict[str, Any]]:
    out, used = [], set()
    for f in featured:
        c = f["counts"]
        if c["events"] >= 5:
            k = "risk"
        elif c["relations"] >= 3:
            k = "network"
        elif c["ip"] >= 2:
            k = "ip"
        else:
            k = "coverage"
        if (f["uid"], k) in used:
            continue
        used.add((f["uid"], k))
        top = f["reasons"][:3]
        out.append({
            "uid": f["uid"], "name": f["name"], "key": k,
            "score": f["score"], "band": f["band"], "dimensions": f["dimensions"],
            "counts": c, "reasons": top,
            "confidence_type": "rule_signal",
            "scope": country or "GLOBAL",
            "basis": "；".join(x["detail"] for x in top),
            "pending": "合成演示数据，需以登记资料核验",
        })
        if len(out) >= 3:
            break
    return out


def _country_coverage(conn, labels) -> List[Dict[str, Any]]:
    rows = _rows(conn, """
        SELECT e.country_code AS code, COUNT(*) AS entities,
               SUM(CASE WHEN e.entity_id IN (SELECT entity_id FROM trade_records) THEN 1 ELSE 0 END) AS with_trade
        FROM entities e WHERE e.country_code IS NOT NULL AND e.country_code <> ''
        GROUP BY e.country_code ORDER BY entities DESC
    """)
    out = []
    for r in rows:
        c = r["code"]
        out.append({
            "code": c, "label": labels.get(c, {"zh": c, "en": c, "vi": c}),
            "entities": r["entities"], "with_trade": r["with_trade"],
            "people": _one(conn, """SELECT COUNT(DISTINCT o.person_uid) FROM officers o JOIN entities e
                                    ON e.entity_id = o.entity_id WHERE e.country_code = ?""", (c,)),
            "relations": _one(conn, """SELECT COUNT(*) FROM entity_relations r
                                       JOIN entities a ON a.uid = r.src_uid JOIN entities b ON b.uid = r.dst_uid
                                       WHERE a.country_code = ? OR b.country_code = ?""", (c, c)),
            "events": _one(conn, """SELECT COUNT(*) FROM entity_events e WHERE e.country_code = ?""", (c,)),
            "ip": _one(conn, """SELECT COUNT(*) FROM ip_assets i JOIN entities e ON e.entity_id = i.entity_id
                                WHERE e.country_code = ?""", (c,)),
            "licences": _one(conn, """SELECT COUNT(*) FROM licenses l JOIN entities e ON e.entity_id = l.entity_id
                                      WHERE e.country_code = ?""", (c,)),
            "trade_records": _one(conn, """SELECT COUNT(*) FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
                                           WHERE e.country_code = ?""", (c,)),
            "data_status": "synthetic_demo",
        })
    return out


def build_overview(conn, country=None) -> Dict[str, Any]:
    labels = _country_labels(conn)
    featured = _featured(conn, labels, country)
    return {
        "scope": country or "GLOBAL",
        "country": ({"code": country, "label": labels.get(country, {})} if country else None),
        "coverage": _coverage(conn, country),
        "global_coverage": _coverage(conn, None),
        "intelligence": _intelligence(conn, country),
        "geography": _geography(conn, labels),
        "industries": _industries(conn, country),
        "featured_enterprises": featured,
        "featured_groups": _groups(conn, labels, country),
        "relationship_highlights": _relations(conn, country),
        "risk_highlights": _risk_highlights(conn, country),
        "recent_enterprise_events": _recent_events(conn, country),
        "ai_highlights": _ai_highlights(featured, country),
        "data_quality": {
            "synthetic_data": True,
            "coverage_notes": [
                "Enterprise, ownership, legal, IP, licence and trade records in this demo are synthetic.",
                "Country coverage reflects entities recorded in the demo dataset, not global registry coverage.",
                "No real-time monitoring feed is connected.",
            ],
        },
    }


def _conn():
    from gti import db as dbm
    conn = dbm.connect()
    conn.row_factory = sqlite3.Row
    return conn


@router.get("/overview")
def overview(request: Request, country: str | None = None) -> Dict[str, Any]:
    code = (country or "").upper() or None
    if code in ("GLOBAL", "ALL"):
        code = None
    conn = _conn()
    try:
        if code and not _country_exists(conn, code):
            raise HTTPException(status_code=404, detail="country not found")
        return build_overview(conn, code)
    finally:
        conn.close()


@router.get("/countries")
def countries(request: Request) -> Dict[str, Any]:
    conn = _conn()
    try:
        labels = _country_labels(conn)
        return {"items": _country_coverage(conn, labels)}
    finally:
        conn.close()


@router.get("/events/{event_id}")
def event_detail(event_id: str, request: Request) -> Dict[str, Any]:
    conn = _conn()
    try:
        r = conn.execute("""
            SELECT v.*, e.entity_name, e.legal_name, e.country_code, e.uid
            FROM entity_events v JOIN entities e ON e.uid = v.uid
            WHERE v.event_id = ?
        """, (event_id,)).fetchone()
        if not r:
            raise HTTPException(status_code=404, detail="event not found")
        return {
            "event_id": r["event_id"], "uid": r["uid"],
            "entity": {"uid": r["uid"], "name": r["legal_name"] or r["entity_name"],
                       "country": r["country_code"]},
            "category": r["category"], "event_type": r["event_type"],
            "title": {"zh": r["title_zh"], "en": r["title_en"]},
            "severity": r["severity"], "event_date": r["event_date"],
            "amount_usd": r["amount_usd"], "status": r["status"], "detail": r["detail"],
            "evidence": {
                "evidence_no": r["evidence_no"], "authority": r["evidence_authority"],
                "type": r["evidence_type"], "confidence": r["evidence_confidence"],
                "url": r["evidence_url"],
            },
            "provenance": {"source_id": r["source_id"], "source_type": r["source_type"],
                           "verification_status": r["verification_status"],
                           "confidence": r["confidence"],
                           "description": r["evidence_description"], "as_of": r["as_of"]},
        }
    finally:
        conn.close()
