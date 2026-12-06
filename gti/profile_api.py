"""W2 read APIs: registration, ownership, people, groups, licences, person & group pages."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query

from gti import db


def _detail_row(conn, sql, args):
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row else None


DETAIL_SOURCES = {
    "ip": ("ip_detail", "ip_id", "ip_assets"),
    "case": ("legal_case_detail", "case_id", "legal_cases"),
    "penalty": ("penalty_detail", "penalty_id", "penalties"),
    "license": ("license_detail", "license_id", "licenses"),
}

router = APIRouter()

PROVENANCE_LABEL = {
    "demo_curated": "curated demo record",
    "synthetic_generated": "synthetic generated",
    "synthetic_inferred": "synthetic inferred",
}


def _con():
    return db.connect()


def _one(con, sql: str, params: tuple = ()):
    row = con.execute(sql, params).fetchone()
    return dict(row) if row else None


def _shift(month: str, back: int) -> str:
    y, mo = int(month[:4]), int(month[5:7])
    idx = y * 12 + (mo - 1) + back
    return "%04d-%02d" % (idx // 12, idx % 12 + 1)


def _entity(con, uid: str):
    row = _one(con, "SELECT entity_id, uid, entity_name, display_name_en, country_code, industry, province, city FROM entities WHERE uid=?", (uid,))
    if not row:
        raise HTTPException(status_code=404, detail={"error": "not_found", "uid": uid})
    return row


def _page(page: int, size: int) -> tuple:
    size = max(1, min(size, 100))
    page = max(1, page)
    return (page - 1) * size, size


def _sources(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen = {}
    for r in rows:
        sid = r.get("source_id") or "src_syn"
        seen[sid] = {"source_id": sid, "provenance": r.get("provenance") or "synthetic_generated", "as_of": r.get("as_of") or "2025-12-31"}
    return list(seen.values())


@router.get("/entities/{uid}/registration")
def registration(uid: str):
    con = _con()
    try:
        e = _entity(con, uid)
        reg = _one(con, "SELECT * FROM entity_registration WHERE entity_id=?", (e["entity_id"],))
        if not reg:
            raise HTTPException(status_code=404, detail={"error": "no_registration"})
        changes = [dict(r) for r in con.execute(
            "SELECT change_id, field, old_value, new_value, change_date, event_ref FROM entity_reg_changes WHERE entity_id=? ORDER BY change_date DESC",
            (e["entity_id"],)).fetchall()]
        return {
            "entity": {"uid": e["uid"], "name": e["entity_name"], "name_en": e["display_name_en"]},
            "registration": reg,
            "changes": changes,
            "counts": {"changes": len(changes)},
            "sources": _sources([reg]),
        }
    finally:
        con.close()


@router.get("/entities/{uid}/shareholders")
def shareholders(uid: str, type: Optional[str] = None, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        where = ["entity_id=?"]
        params: List[Any] = [e["entity_id"]]
        if type in ("person", "entity"):
            where.append("holder_type=?")
            params.append(type)
        w = " AND ".join(where)
        total = con.execute("SELECT COUNT(*) FROM shareholders WHERE " + w, tuple(params)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            "SELECT id, holder_type, holder_uid, holder_name, share_pct, capital_usd, since, until, provenance "
            "FROM shareholders WHERE " + w + " ORDER BY share_pct DESC LIMIT ? OFFSET ?",
            tuple(params) + (lim, off)).fetchall()]
        counts = {"all": con.execute("SELECT COUNT(*) FROM shareholders WHERE entity_id=?", (e["entity_id"],)).fetchone()[0],
                  "person": con.execute("SELECT COUNT(*) FROM shareholders WHERE entity_id=? AND holder_type='person'", (e["entity_id"],)).fetchone()[0],
                  "entity": con.execute("SELECT COUNT(*) FROM shareholders WHERE entity_id=? AND holder_type='entity'", (e["entity_id"],)).fetchone()[0]}
        for r in rows:
            r["is_current"] = r.get("until") is None
            r["profile_url"] = ("#/person/" if r["holder_type"] == "person" else "#/entity/") + str(r["holder_uid"])
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": counts, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/entities/{uid}/officers")
def officers(uid: str, role: Optional[str] = None, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        where = ["o.entity_id=?"]
        params: List[Any] = [e["entity_id"]]
        if role:
            where.append("o.role=?")
            params.append(role)
        w = " AND ".join(where)
        total = con.execute("SELECT COUNT(*) FROM officers o WHERE " + w, tuple(params)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            "SELECT o.id, o.person_uid, p.name_zh, p.name_en, o.role, o.since, o.until, o.provenance "
            "FROM officers o LEFT JOIN persons p ON p.person_uid=o.person_uid WHERE " + w +
            " ORDER BY CASE o.role WHEN 'legal_rep' THEN 0 WHEN 'chair' THEN 1 ELSE 2 END, o.since LIMIT ? OFFSET ?",
            tuple(params) + (lim, off)).fetchall()]
        for r in rows:
            r["is_current"] = r.get("until") is None
            r["profile_url"] = "#/person/" + str(r["person_uid"])
        counts = {k: con.execute("SELECT COUNT(*) FROM officers WHERE entity_id=? AND role=?", (e["entity_id"], k)).fetchone()[0]
                  for k in ("legal_rep", "chair", "director", "supervisor", "gm", "cfo")}
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": counts, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/entities/{uid}/group")
def entity_group(uid: str):
    con = _con()
    try:
        e = _entity(con, uid)
        mine = _one(con, "SELECT * FROM group_members WHERE member_uid=?", (e["uid"],))
        if not mine:
            return {"group": None, "members": [], "parent": None, "counts": {"members": 0}, "sources": []}
        members = [dict(r) for r in con.execute(
            "SELECT m.member_uid, m.relation, m.share_pct, e2.entity_name, e2.display_name_en, e2.country_code, e2.industry, r.capital_usd "
            "FROM group_members m LEFT JOIN entities e2 ON e2.uid=m.member_uid LEFT JOIN entity_registration r ON r.entity_id=e2.entity_id "
            "WHERE m.group_id=? ORDER BY m.share_pct DESC", (mine["group_id"],)).fetchall()]
        parent = _one(con, "SELECT uid, entity_name, display_name_en FROM entities WHERE uid=?", (mine["parent_uid"],))
        total_cap = sum((m.get("capital_usd") or 0) for m in members)
        return {
            "group": {"group_id": mine["group_id"], "group_name": mine["group_name"], "member_count": len(members),
                      "total_capital_usd": round(total_cap, 2)},
            "members": members,
            "parent": parent,
            "counts": {"members": len(members)},
            "sources": [{"source_id": "src_syn", "provenance": "synthetic_generated", "as_of": "2025-12-31"}],
        }
    finally:
        con.close()


@router.get("/entities/{uid}/licenses")
def licenses(uid: str, type: Optional[str] = None, status: Optional[str] = None, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        where = ["entity_id=?"]
        params: List[Any] = [e["entity_id"]]
        if type:
            where.append("license_type=?")
            params.append(type)
        if status:
            where.append("status=?")
            params.append(status)
        w = " AND ".join(where)
        total = con.execute("SELECT COUNT(*) FROM licenses WHERE " + w, tuple(params)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            "SELECT license_id, license_type, license_no, authority, issued_at, expires_at, status, scope, provenance "
            "FROM licenses WHERE " + w + " ORDER BY expires_at IS NULL, expires_at LIMIT ? OFFSET ?",
            tuple(params) + (lim, off)).fetchall()]
        counts = {"all": con.execute("SELECT COUNT(*) FROM licenses WHERE entity_id=?", (e["entity_id"],)).fetchone()[0],
                  "valid": con.execute("SELECT COUNT(*) FROM licenses WHERE entity_id=? AND status='valid'", (e["entity_id"],)).fetchone()[0],
                  "expired": con.execute("SELECT COUNT(*) FROM licenses WHERE entity_id=? AND status='expired'", (e["entity_id"],)).fetchone()[0]}
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": counts, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/persons/{person_uid}")
def person(person_uid: str):
    con = _con()
    try:
        p = _one(con, "SELECT * FROM persons WHERE person_uid=?", (person_uid,))
        if not p:
            raise HTTPException(status_code=404, detail={"error": "not_found", "person_uid": person_uid})
        positions = [dict(r) for r in con.execute(
            "SELECT o.entity_id, e.uid, e.entity_name, e.display_name_en, o.role, o.since, o.until "
            "FROM officers o JOIN entities e ON e.entity_id=o.entity_id WHERE o.person_uid=? ORDER BY o.until IS NOT NULL, o.since DESC",
            (person_uid,)).fetchall()]
        holdings = [dict(r) for r in con.execute(
            "SELECT s.entity_id, e.uid, e.entity_name, e.display_name_en, s.share_pct, s.since, s.until "
            "FROM shareholders s JOIN entities e ON e.entity_id=s.entity_id WHERE s.holder_type='person' AND s.holder_uid=? ORDER BY s.share_pct DESC",
            (person_uid,)).fetchall()]
        ext_row = _one(con, "SELECT summary_zh, summary_en, education_zh AS education, career_json, birth_place, nationality, id_masked, risk_note_zh AS risk_note FROM person_profile_ext WHERE person_uid=?", (person_uid,))
        extension = None
        if ext_row:
            extension = dict(ext_row)
            try:
                extension["career"] = json.loads(extension.pop("career_json") or "[]")
            except Exception:
                extension["career"] = []
        return {"person": p, "positions": positions, "holdings": holdings,
                "extension": extension,
                "counts": {"positions": len(positions), "holdings": len(holdings)},
                "sources": [{"source_id": "src_syn", "provenance": p.get("provenance"), "as_of": p.get("as_of")}]}
    finally:
        con.close()


@router.get("/groups/{group_id}")
def group(group_id: str):
    con = _con()
    try:
        head = _one(con, "SELECT * FROM group_members WHERE group_id=? LIMIT 1", (group_id,))
        if not head:
            raise HTTPException(status_code=404, detail={"error": "not_found", "group_id": group_id})
        members = [dict(r) for r in con.execute(
            "SELECT m.member_uid, m.relation, m.share_pct, e.entity_name, e.display_name_en, e.country_code, e.industry, r.capital_usd, "
            "COALESCE(i.label_en, e.industry) AS industry_en "
            "FROM group_members m LEFT JOIN entities e ON e.uid=m.member_uid "
            "LEFT JOIN entity_registration r ON r.entity_id=e.entity_id "
            "LEFT JOIN industries i ON i.industry=e.industry AND i.country_code=e.country_code "
            "WHERE m.group_id=? ORDER BY m.share_pct DESC", (group_id,)).fetchall()]
        trade = con.execute(
            "SELECT COALESCE(SUM(t.amount_usd),0) FROM trade_records t JOIN entities e ON e.entity_id=t.entity_id "
            "WHERE e.uid IN (SELECT member_uid FROM group_members WHERE group_id=?) AND t.transit_flag=0 AND t.amount_usd>0",
            (group_id,)).fetchone()[0]
        risk = {r["entity_id"]: r["n"] for r in con.execute(
            "SELECT entity_id, COUNT(*) n FROM entity_events WHERE category IN ('judicial','admin') "
            "AND entity_id IN (SELECT e.entity_id FROM entities e JOIN group_members m ON m.member_uid=e.uid WHERE m.group_id=?) "
            "GROUP BY entity_id", (group_id,)).fetchall()}
        per_member = {r["entity_id"]: r["usd"] for r in con.execute(
            "SELECT t.entity_id, SUM(t.amount_usd) usd FROM trade_records t JOIN entities e ON e.entity_id=t.entity_id "
            "WHERE e.uid IN (SELECT member_uid FROM group_members WHERE group_id=?) AND t.transit_flag=0 AND t.amount_usd>0 "
            "GROUP BY t.entity_id", (group_id,)).fetchall()}
        countries = sorted({m.get("country_code") for m in members if m.get("country_code")})
        for m in members:
            row = con.execute("SELECT entity_id FROM entities WHERE uid=?", (m["member_uid"],)).fetchone()
            eid = row["entity_id"] if row else None
            m["trade_usd"] = round(per_member.get(eid, 0) or 0, 2)
            m["risk_events"] = int(risk.get(eid, 0))
        group_risk = sum(m["risk_events"] for m in members)
        return {"group": {"group_id": group_id, "group_name": head["group_name"], "member_count": len(members),
                          "total_capital_usd": round(sum((m.get("capital_usd") or 0) for m in members), 2),
                          "total_trade_usd": round(trade or 0, 2),
                          "countries": countries, "risk_events": group_risk},
                "members": members,
                "counts": {"members": len(members), "risk_events": group_risk, "countries": len(countries)},
                "sources": [{"source_id": "src_syn", "provenance": "synthetic_generated", "as_of": "2025-12-31"}]}
    finally:
        con.close()


@router.get("/entities/{uid}/peer-comparison")
def peer_comparison(uid: str, months: int = 12):
    con = _con()
    try:
        e = _entity(con, uid)
        m = 12 if months not in (6, 12, 24) else months
        end = con.execute("SELECT MAX(month) FROM trade_records WHERE entity_id=?", (e["entity_id"],)).fetchone()[0]
        if not end:
            return {"available": False, "reason": "no_trade_data", "company": None, "industry": None, "metrics": []}
        start = _shift(end, -(m - 1))
        def _stats(where_sql, args):
            row = con.execute(
                "SELECT COALESCE(SUM(t.amount_usd),0), COUNT(DISTINCT t.partner_country), COUNT(DISTINCT t.hs_code) "
                "FROM trade_records t JOIN entities x ON x.entity_id=t.entity_id "
                "WHERE t.transit_flag=0 AND t.amount_usd>0 AND lower(t.direction) IN ('e','export') "
                "AND t.month BETWEEN ? AND ? AND " + where_sql, [start, end] + args).fetchone()
            return {"export_usd": round(row[0] or 0, 2), "markets": row[1] or 0, "products": row[2] or 0}
        comp = _stats("x.entity_id=?", [e["entity_id"]])
        peers = _stats("x.country_code=? AND x.industry=? AND x.entity_id<>? AND x.entity_type='company'",
                       [e["country_code"], e["industry"], e["entity_id"]])
        # median export among peers (use per-entity sums)
        vals = [r[0] for r in con.execute(
            "SELECT SUM(t.amount_usd) FROM trade_records t JOIN entities x ON x.entity_id=t.entity_id "
            "WHERE x.country_code=? AND x.industry=? AND x.entity_type='company' AND x.entity_id<>? "
            "AND t.transit_flag=0 AND t.amount_usd>0 AND lower(t.direction) IN ('e','export') AND t.month BETWEEN ? AND ? "
            "GROUP BY x.entity_id", (e["country_code"], e["industry"], e["entity_id"], start, end)).fetchall()]
        def _median(xs):
            xs = sorted(x for x in xs if x)
            if not xs: return 0
            k = len(xs) // 2
            return xs[k] if len(xs) % 2 else (xs[k - 1] + xs[k]) / 2
        med = _median(vals)
        risk = con.execute("SELECT COUNT(*) FROM entity_events WHERE entity_id=? AND category IN ('judicial','admin')",
                           (e["entity_id"],)).fetchone()[0]
        return {"available": True, "months": m, "start": start, "end": end,
                "company": {"uid": uid, "name": e["entity_name"], **comp, "risk_events": risk},
                "industry": {"industry": e["industry"], "country_code": e["country_code"], "peer_count": len(vals),
                             "median_export_usd": round(med, 2), "total_export_usd": peers["export_usd"]},
                "metrics": [
                    {"key": "export_usd", "company": comp["export_usd"], "median": round(med, 2)},
                    {"key": "markets", "company": comp["markets"], "median": None},
                    {"key": "products", "company": comp["products"], "median": None},
                    {"key": "risk_events", "company": risk, "median": None},
                ],
                "sources": [{"source_id": "src_syn", "provenance": "synthetic_generated", "as_of": end}]}
    finally:
        con.close()


@router.get("/search")
def search(q: str = Query(..., min_length=1), type: Optional[str] = None, limit: int = 10):
    con = _con()
    try:
        lim = max(1, min(limit, 50))
        out: List[Dict[str, Any]] = []
        if type in (None, "entity"):
            rows = con.execute(
                "SELECT uid, entity_name, display_name_en, country_code, industry FROM entities "
                "WHERE entity_type='company' AND (entity_name LIKE ? OR COALESCE(display_name_en,'') LIKE ?) LIMIT ?",
                ("%" + q + "%", "%" + q + "%", lim)).fetchall()
            for r in rows:
                out.append({"type": "entity", "uid": r["uid"], "name": r["entity_name"],
                            "subtitle": "%s · %s" % (r["country_code"], r["industry"]), "href": "#/entity/" + r["uid"]})
        if type in (None, "person"):
            rows = con.execute(
                "SELECT person_uid, name_zh, name_en, country_code FROM persons WHERE name_zh LIKE ? OR name_en LIKE ? LIMIT ?",
                ("%" + q + "%", "%" + q + "%", lim)).fetchall()
            for r in rows:
                out.append({"type": "person", "uid": r["person_uid"], "name": r["name_zh"] or r["name_en"],
                            "subtitle": "%s · %s" % (r["country_code"], r["name_en"]), "href": "#/person/" + r["person_uid"]})
        if type in (None, "group"):
            rows = con.execute(
                "SELECT group_id, group_name, COUNT(*) n FROM group_members WHERE group_name LIKE ? GROUP BY group_id LIMIT ?",
                ("%" + q + "%", lim)).fetchall()
            for r in rows:
                out.append({"type": "group", "uid": r["group_id"], "name": r["group_name"],
                            "subtitle": "%d members" % r["n"], "href": "#/group/" + r["group_id"]})
        ql = q.lower()

        def _rank(it):
            name = (it.get("name") or "").lower()
            return (0 if name.startswith(ql) else 1, len(name), it.get("type", ""))

        out.sort(key=_rank)
        return {"items": out[:lim], "total": len(out), "page": 1, "size": lim}
    finally:
        con.close()


@router.get("/entities/{uid}/legal-cases")
def entity_legal_cases(uid: str, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        total = con.execute("SELECT COUNT(*) FROM legal_cases WHERE entity_id=?", (e["entity_id"],)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            "SELECT case_id, case_no, cause, role, court, filed_at, closed_at, amount_usd, status, result, provenance "
            "FROM legal_cases WHERE entity_id=? ORDER BY COALESCE(closed_at, filed_at) DESC LIMIT ? OFFSET ?",
            (e["entity_id"], lim, off)).fetchall()]
        counts = {"all": total, "open": con.execute(
            "SELECT COUNT(*) FROM legal_cases WHERE entity_id=? AND status<>'closed'", (e["entity_id"],)).fetchone()[0]}
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": counts, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/entities/{uid}/penalties")
def entity_penalties(uid: str, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        total = con.execute("SELECT COUNT(*) FROM penalties WHERE entity_id=?", (e["entity_id"],)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            "SELECT penalty_id, authority, penalty_type, reason, amount_usd, decided_at, status, provenance "
            "FROM penalties WHERE entity_id=? ORDER BY decided_at DESC LIMIT ? OFFSET ?",
            (e["entity_id"], lim, off)).fetchall()]
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": {"all": total}, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/entities/{uid}/ip-assets")
def entity_ip_assets(uid: str, ip_type: str = None, page: int = 1, size: int = 20):
    con = _con()
    try:
        e = _entity(con, uid)
        off, lim = _page(page, size)
        where = "entity_id=?"
        args = [e["entity_id"]]
        if ip_type:
            where += " AND ip_type=?"
            args.append(ip_type)
        total = con.execute(f"SELECT COUNT(*) FROM ip_assets WHERE {where}", tuple(args)).fetchone()[0]
        rows = [dict(r) for r in con.execute(
            f"SELECT ip_id, ip_type, title, reg_no, filed_at, granted_at, status, class_no, provenance "
            f"FROM ip_assets WHERE {where} ORDER BY COALESCE(granted_at, filed_at) DESC LIMIT ? OFFSET ?",
            tuple(args) + (lim, off)).fetchall()]
        counts = {k: con.execute("SELECT COUNT(*) FROM ip_assets WHERE entity_id=? AND ip_type=?", (e["entity_id"], k)).fetchone()[0]
                  for k in ("trademark", "patent", "software", "design")}
        return {"items": rows, "total": total, "page": page, "size": lim, "counts": counts, "sources": _sources(rows)}
    finally:
        con.close()


@router.get("/entities/{uid}/corporate-graph")
def corporate_graph(uid: str, limit: int = 40, depth: int = 1):
    con = _con()
    try:
        e = _entity(con, uid)
        lim = max(5, min(limit, 80))
        dep = 1 if depth not in (1, 2) else depth
        sql = ("SELECT r.rel_id, r.src_uid, r.dst_uid, r.relation_type, r.weight, r.evidence, r.since, "
               "  COALESCE(s.entity_name, p.name_zh) AS src_name, COALESCE(s.display_name_en, p.name_en) AS src_name_en, "
               "  COALESCE(s.country_code, p.country_code) AS src_country, COALESCE(s.entity_type, 'person') AS src_type, "
               "  d.entity_name AS dst_name, d.display_name_en AS dst_name_en, d.country_code AS dst_country, d.entity_type AS dst_type "
               "FROM entity_relations r LEFT JOIN entities s ON s.uid=r.src_uid LEFT JOIN persons p ON p.person_uid=r.src_uid "
               "LEFT JOIN entities d ON d.uid=r.dst_uid ")
        rows = [dict(r) for r in con.execute(sql + "WHERE r.src_uid=? OR r.dst_uid=? LIMIT ?", (uid, uid, lim)).fetchall()]
        if dep == 2:
            first = set()
            for r in rows:
                first.add(r["src_uid"]); first.add(r["dst_uid"])
            first.discard(uid)
            extra = []
            for hop in list(first)[:20]:
                for r in con.execute(sql + "WHERE (r.src_uid=? OR r.dst_uid=?) LIMIT 12", (hop, hop)).fetchall():
                    d = dict(r)
                    if d["rel_id"] in {x["rel_id"] for x in rows} or any(x["rel_id"] == d["rel_id"] for x in extra):
                        continue
                    extra.append(d)
            rows = rows + extra[: max(0, lim - len(rows))]
        # integrity: drop unresolved edges and self-loops, dedupe by rel_id, sort for stability
        clean, seen_ids = [], set()
        for r in rows:
            if not r.get("src_uid") or not r.get("dst_uid") or r["src_uid"] == r["dst_uid"]:
                continue
            if r["rel_id"] in seen_ids:
                continue
            if not r.get("src_name") or not r.get("dst_name"):
                continue
            seen_ids.add(r["rel_id"])
            r["direction"] = "out" if r.get("src_uid") == uid else "in"
            r["kind"] = ("executive" if r.get("relation_type") == "executive"
                         else "subsidiary" if r.get("relation_type") == "subsidiary" else "shareholder")
            clean.append(r)
        clean.sort(key=lambda x: (-(x.get("weight") or 0), x["rel_id"]))
        rows = clean
        nodes, seen = [], set()
        for r in rows:
            for side in ("src", "dst"):
                u = r[side + "_uid"]
                if u and u not in seen:
                    seen.add(u)
                    nodes.append({"uid": u, "name": r[side + "_name"], "name_en": r[side + "_name_en"],
                                  "country": r[side + "_country"], "type": r[side + "_type"]})
        if uid not in seen:
            nodes.append({"uid": uid, "name": e["entity_name"], "name_en": e["display_name_en"], "country": e["country_code"], "type": "company"})
        return {"center": {"uid": uid, "name": e["entity_name"], "name_en": e["display_name_en"]},
                "nodes": nodes, "edges": rows, "total": len(rows), "depth": dep}
    finally:
        con.close()


@router.get("/entities/{uid}/profile-ext")
def profile_ext(uid: str):
    con = _con()
    ent = _entity(con, uid)
    row = _one(con, "SELECT * FROM entity_profile_ext WHERE entity_id=?", (ent["entity_id"],))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    row["milestones"] = json.loads(row.get("milestones") or "[]")
    return {"entity": {k: ent.get(k) for k in ("uid", "entity_id", "name", "english_name", "country_code", "industry", "province")},
            "profile": row, "sources": _sources([row])}


@router.get("/ip/{ip_id}")
def ip_detail(ip_id: str):
    con = _con()
    row = _one(con, "SELECT * FROM ip_detail WHERE ip_id=?", (ip_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    base = _one(con, "SELECT * FROM ip_assets WHERE ip_id=?", (ip_id,))
    ent = _one(con, "SELECT uid, entity_id, entity_name, display_name_en, country_code FROM entities WHERE entity_id=?", (base["entity_id"],))
    row["inventors"] = [x for x in (row.get("inventors") or "").split("、") if x]
    return {"asset": base, "detail": row, "entity": ent, "sources": _sources([row])}


@router.get("/legal-cases/{case_id}")
def legal_case_detail(case_id: str):
    con = _con()
    row = _one(con, "SELECT * FROM legal_case_detail WHERE case_id=?", (case_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    base = _one(con, "SELECT * FROM legal_cases WHERE case_id=?", (case_id,))
    parties = con.execute("SELECT party_role, party_name, party_uid FROM case_parties WHERE case_id=?", (case_id,)).fetchall()
    ent = _one(con, "SELECT uid, entity_id, entity_name, display_name_en, country_code FROM entities WHERE entity_id=?", (base["entity_id"],))
    return {"case": base, "detail": row, "parties": [dict(p) for p in parties], "entity": ent,
            "sources": _sources([row])}


@router.get("/penalties/{penalty_id}")
def penalty_detail(penalty_id: str):
    con = _con()
    row = _one(con, "SELECT * FROM penalty_detail WHERE penalty_id=?", (penalty_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    base = _one(con, "SELECT * FROM penalties WHERE penalty_id=?", (penalty_id,))
    ent = _one(con, "SELECT uid, entity_id, entity_name, display_name_en, country_code FROM entities WHERE entity_id=?", (base["entity_id"],))
    return {"penalty": base, "detail": row, "entity": ent, "sources": _sources([row])}


@router.get("/licenses/{license_id}")
def license_detail(license_id: str):
    con = _con()
    row = _one(con, "SELECT * FROM license_detail WHERE license_id=?", (license_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    base = _one(con, "SELECT * FROM licenses WHERE license_id=?", (license_id,))
    ent = _one(con, "SELECT uid, entity_id, entity_name, display_name_en, country_code FROM entities WHERE entity_id=?", (base["entity_id"],))
    return {"license": base, "detail": row, "entity": ent, "sources": _sources([row])}
