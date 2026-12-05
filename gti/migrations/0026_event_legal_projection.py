"""B1 support — mirror legal cases and penalties into the event timeline.

Legal cases and penalties already exist as first-class records (W3). The risk
timeline and the cross signals read `entity_events`, so this migration projects
the two tables into events with the same evidence numbers, keeping one source
of truth per record.
"""
from __future__ import annotations

import sqlite3

VERSION = "0026_event_legal_projection"


def _has(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


def up(conn: sqlite3.Connection) -> dict:
    cases = conn.execute(
        "SELECT c.case_id, c.entity_id, c.case_no, c.cause, c.filed_at,"
        " c.court, c.amount_usd, c.status, c.provenance, c.role"
        " FROM legal_cases c").fetchall()
    pens = conn.execute(
        "SELECT p.penalty_id, p.entity_id, p.penalty_type, p.reason,"
        " p.decided_at, p.authority, p.amount_usd, p.status, p.provenance"
        " FROM penalties p").fetchall()

    inserted = 0
    for c in cases:
        eid = "EV-%s" % c["case_id"]
        if _has(conn, "SELECT COUNT(*) FROM entity_events WHERE event_id=?", (eid,)):
            continue
        title = c["cause"] or c["case_type"] or "诉讼"
        conn.execute(
            "INSERT OR IGNORE INTO entity_events (event_id, entity_id, uid, country_code, category,"
            " event_type, title_zh, title_en, severity, event_date, amount_usd, status, detail,"
            " source_id, provenance, as_of, evidence_no, evidence_authority, evidence_type,"
            " evidence_confidence, evidence_url)"
            " VALUES (?,?,?,?, 'judicial', 'court_case', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (eid, c["entity_id"], None, "VN", title, title,
             3 if (c["amount_usd"] or 0) >= 500000 else 2, c["filed_at"],
             c["amount_usd"], c["status"], "%s · %s" % (c["role"], c["cause"] or ""),
             "src_syn_w3", c["provenance"] or "synthetic_generated", (c["filed_at"] or "")[:10],
             c["case_no"], c["court"], "court_judgment", "synthetic_record",
             "https://example.gov/case/%s" % (c["case_no"] or "").lower()))
        inserted += 1

    for p in pens:
        eid = "EV-%s" % p["penalty_id"]
        if _has(conn, "SELECT COUNT(*) FROM entity_events WHERE event_id=?", (eid,)):
            continue
        title = p["reason"] or p["penalty_type"] or "行政处罚"
        conn.execute(
            "INSERT OR IGNORE INTO entity_events (event_id, entity_id, uid, country_code, category,"
            " event_type, title_zh, title_en, severity, event_date, amount_usd, status, detail,"
            " source_id, provenance, as_of, evidence_no, evidence_authority, evidence_type,"
            " evidence_confidence, evidence_url)"
            " VALUES (?,?,?,?, 'admin', 'penalty', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (eid, p["entity_id"], None, "VN", title, title,
             3 if (p["amount_usd"] or 0) >= 150000 else 2, p["decided_at"],
             p["amount_usd"], p["status"], p["penalty_type"],
             "src_syn_w3", p["provenance"] or "synthetic_generated", (p["decided_at"] or "")[:10],
             "PEN-%s" % p["penalty_id"], p["authority"], "administrative_decision", "synthetic_record",
             "https://example.gov/penalty/%s" % ("PEN-%s" % p["penalty_id"]).lower()))
        inserted += 1

    conn.commit()
    return {"inserted": inserted, "cases": len(cases), "penalties": len(pens)}


def down(conn: sqlite3.Connection) -> dict:
    n = conn.execute("DELETE FROM entity_events WHERE event_id LIKE 'EV-%'").rowcount
    conn.commit()
    return {"deleted": n}
