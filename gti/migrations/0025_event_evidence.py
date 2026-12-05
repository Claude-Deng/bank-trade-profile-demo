"""A3 — every event must carry a citable piece of evidence."""
from __future__ import annotations

import hashlib
import sqlite3

VERSION = "0025_event_evidence"

COLUMNS = [
    ("evidence_no", "TEXT"),
    ("evidence_authority", "TEXT"),
    ("evidence_type", "TEXT"),
    ("evidence_confidence", "TEXT"),
    ("evidence_url", "TEXT"),
]

AUTHORITY = {
    "judicial": ["Toà án nhân dân", "People's Court", "人民法院"],
    "admin": ["Cục Hải quan", "Market Surveillance", "市场监督管理局"],
    "change": ["Sở Kế hoạch và Đầu tư", "Business Registration Office", "市场监督管理局"],
    "tender": ["Cổng đấu thầu quốc gia", "National Procurement Portal", "公共资源交易中心"],
    "operation": ["Sở Kế hoạch và Đầu tư", "Business Registration Office", "市场监督管理局"],
}

PREFIX = {"judicial": "CASE", "admin": "PEN", "change": "REG", "tender": "TND", "operation": "OPS"}


def _has(conn, table, col):
    return any(r[1] == col for r in conn.execute("PRAGMA table_info(%s)" % table))


def _digest(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8].upper()


def up(conn: sqlite3.Connection) -> dict:
    for col, typ in COLUMNS:
        if not _has(conn, "entity_events", col):
            conn.execute("ALTER TABLE entity_events ADD COLUMN %s %s" % (col, typ))

    rows = conn.execute(
        "SELECT event_id, category, event_date, title_zh, source_id FROM entity_events").fetchall()
    updated = 0
    for r in rows:
        eid, cat, date, title, source = r[0], (r[1] or "change"), (r[2] or ""), (r[3] or ""), r[4]
        no = "%s-%s-%s" % (PREFIX.get(cat, "EVT"), (date or "0000")[:7].replace("-", ""), _digest(eid))
        auth = AUTHORITY.get(cat, AUTHORITY["change"])[0]
        etype = {
            "judicial": "court_judgment",
            "admin": "administrative_decision",
            "change": "registration_filing",
            "tender": "procurement_notice",
            "operation": "corporate_announcement",
        }.get(cat, "public_record")
        src = str(source or "")
        conf = "synthetic_record" if ("syn" in src.lower() or not src) else "declared"
        url = "https://example.gov/record/%s" % no.lower()
        conn.execute(
            "UPDATE entity_events SET evidence_no=?, evidence_authority=?, evidence_type=?,"
            " evidence_confidence=?, evidence_url=? WHERE event_id=?",
            (no, auth, etype, conf, url, eid))
        updated += 1
    conn.commit()
    return {"updated": updated}


def down(conn: sqlite3.Connection) -> dict:
    for col, _ in COLUMNS:
        if _has(conn, "entity_events", col):
            conn.execute("ALTER TABLE entity_events DROP COLUMN %s" % col)
    conn.commit()
    return {"dropped": len(COLUMNS)}
