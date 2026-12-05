"""Corporate event queries for the entity page (W1)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

CATEGORY_KEYS = ("judicial", "admin", "change", "tender", "operation")

CATEGORY_LABEL = {
    "judicial": ("司法", "Judicial", "Tư pháp"),
    "admin": ("行政", "Administrative", "Hành chính"),
    "change": ("变更", "Changes", "Thay đổi"),
    "tender": ("招投标", "Tenders", "Đấu thầu"),
    "operation": ("经营异常", "Operations", "Bất thường"),
}


def _rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def events(conn, uid: str, category: Optional[str] = None, year: Optional[str] = None,
           limit: int = 200) -> Dict[str, Any]:
    """Summary plus the event list for one entity (uid or entity_id)."""
    ent = conn.execute(
        "SELECT entity_id, uid, entity_name FROM entities WHERE uid=? OR entity_id=?",
        (uid, uid),
    ).fetchone()
    if not ent:
        return {"found": False, "total": 0, "counts": {}, "severity": {}, "items": []}

    eid = ent[0]
    where = ["entity_id = ?"]
    params: List[Any] = [eid]
    if category:
        where.append("category = ?")
        params.append(category)
    if year:
        where.append("substr(event_date, 1, 4) = ?")
        params.append(str(year))
    clause = " AND ".join(where)

    items = [
        {
            "event_id": r["event_id"],
            "category": r["category"],
            "event_type": r["event_type"],
            "title_zh": r["title_zh"],
            "title_en": r["title_en"],
            "severity": r["severity"],
            "event_date": r["event_date"],
            "amount_usd": r["amount_usd"],
            "status": r["status"],
            "detail": r["detail"],
            "provenance": r["provenance"],
            "evidence": {
                "no": r["evidence_no"],
                "authority": r["evidence_authority"],
                "type": r["evidence_type"],
                "confidence": r["evidence_confidence"],
                "url": r["evidence_url"],
            },
        }
        for r in _rows(
            conn,
            "SELECT event_id, category, event_type, title_zh, title_en, severity, event_date, "
            "amount_usd, status, detail, provenance, evidence_no, evidence_authority, "
            "evidence_type, evidence_confidence, evidence_url FROM entity_events WHERE %s "
            "ORDER BY event_date DESC, severity DESC LIMIT ?" % clause,
            tuple(params + [limit]),
        )
    ]
    counts = {r["category"]: r["n"] for r in _rows(
        conn,
        "SELECT category, COUNT(*) AS n FROM entity_events WHERE entity_id=? GROUP BY category",
        (eid,),
    )}
    severity = {str(r["severity"]): r["n"] for r in _rows(
        conn,
        "SELECT severity, COUNT(*) AS n FROM entity_events WHERE entity_id=? GROUP BY severity",
        (eid,),
    )}
    by_year = {r["y"]: r["n"] for r in _rows(
        conn,
        "SELECT substr(event_date, 1, 4) AS y, COUNT(*) AS n FROM entity_events "
        "WHERE entity_id=? GROUP BY y ORDER BY y",
        (eid,),
    )}
    total = sum(counts.values())
    return {
        "found": True,
        "entity_id": eid,
        "uid": ent[1],
        "name": ent[2],
        "total": total,
        "counts": {k: int(counts.get(k, 0)) for k in CATEGORY_KEYS},
        "severity": severity,
        "by_year": by_year,
        "latest": items[0]["event_date"] if items else None,
        "items": items,
    }
