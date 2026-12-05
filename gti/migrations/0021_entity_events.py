"""Corporate events: one table for every dated fact about an entity.

Judicial, administrative, registry-change, tender and operation events share the
same shape so new dimensions do not need new tables.  All rows are synthetic and
marked as such; the generator keeps causal order (judgment before enforcement,
enforcement before "dishonest debtor") so the corpus is coherent rather than random.
"""

from __future__ import annotations

import hashlib
import sqlite3
from typing import Any, Dict, List, Optional

VERSION = "0021_entity_events"
SCENARIO = "gti-4.9-w1"

CATEGORIES = ("judicial", "admin", "change", "tender", "operation")

TYPES = {
    "judicial": ("judgment", "enforcement", "dishonest", "limit_high", "equity_freeze"),
    "admin": ("tax_penalty", "customs_penalty", "env_penalty", "market_penalty", "safety_penalty"),
    "change": ("capital_change", "shareholder_change", "legal_rep_change", "address_change", "scope_change"),
    "tender": ("tender_win", "tender_bid"),
    "operation": ("abnormal_listed", "abnormal_removed", "license_revoked"),
}

TITLES = {
    "judgment": ("买卖合同纠纷判决", "Contract dispute judgment"),
    "enforcement": ("被列为被执行人", "Listed as enforced debtor"),
    "dishonest": ("被列入失信被执行人", "Listed as dishonest debtor"),
    "limit_high": ("限制高消费", "Consumption restriction"),
    "equity_freeze": ("股权被冻结", "Equity frozen"),
    "tax_penalty": ("税务行政处罚", "Tax administrative penalty"),
    "customs_penalty": ("海关行政处罚", "Customs administrative penalty"),
    "env_penalty": ("环保行政处罚", "Environmental penalty"),
    "market_penalty": ("市场监管处罚", "Market regulation penalty"),
    "safety_penalty": ("安全生产处罚", "Work safety penalty"),
    "capital_change": ("注册资本变更", "Registered capital changed"),
    "shareholder_change": ("股东变更", "Shareholder changed"),
    "legal_rep_change": ("法定代表人变更", "Legal representative changed"),
    "address_change": ("注册地址变更", "Registered address changed"),
    "scope_change": ("经营范围变更", "Business scope changed"),
    "tender_win": ("中标公告", "Tender awarded"),
    "tender_bid": ("参与投标", "Tender participation"),
    "abnormal_listed": ("列入经营异常名录", "Entered abnormal operations list"),
    "abnormal_removed": ("移出经营异常名录", "Removed from abnormal list"),
    "license_revoked": ("行政许可被撤销", "Administrative licence revoked"),
}

SEVERITY = {
    "judgment": 2, "enforcement": 3, "dishonest": 3, "limit_high": 3, "equity_freeze": 3,
    "tax_penalty": 2, "customs_penalty": 2, "env_penalty": 2, "market_penalty": 1, "safety_penalty": 2,
    "capital_change": 1, "shareholder_change": 1, "legal_rep_change": 1, "address_change": 1, "scope_change": 1,
    "tender_win": 1, "tender_bid": 1,
    "abnormal_listed": 2, "abnormal_removed": 1, "license_revoked": 3,
}


def _digest(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)


def _months(start: str = "2024-01", count: int = 24) -> List[str]:
    y, m = int(start[:4]), int(start[5:7])
    out = []
    for i in range(count):
        idx = y * 12 + (m - 1) + i
        out.append("%04d-%02d" % (idx // 12, idx % 12 + 1))
    return out


def _date(month: str, day: int) -> str:
    return "%s-%02d" % (month, min(day, 28))


def _pick(seq, seed: int):
    return seq[seed % len(seq)]


def _amount(kind: str, seed: int) -> Optional[float]:
    if kind in ("judgment", "enforcement", "equity_freeze"):
        return round(20_000 + (seed % 1_800_000), 2)
    if kind in ("tax_penalty", "customs_penalty", "env_penalty", "market_penalty", "safety_penalty"):
        return round(3_000 + (seed % 480_000), 2)
    if kind in ("tender_win", "tender_bid"):
        return round(80_000 + (seed % 4_800_000), 2)
    return None


def _status(kind: str, seed: int) -> str:
    if kind == "dishonest":
        return "unfulfilled" if seed % 3 else "fulfilled"
    if kind in ("enforcement", "judgment"):
        return "closed" if seed % 2 == 0 else "active"
    if kind in ("abnormal_listed",):
        return "listed"
    if kind in ("abnormal_removed",):
        return "removed"
    if kind in ("tender_win",):
        return "awarded"
    return "effective"


def _entity_rows(conn):
    return [dict(r) for r in conn.execute(
        "SELECT entity_id, uid, country_code, entity_name FROM entities"
    ).fetchall()]


def _existing(conn) -> int:
    try:
        return int(conn.execute("SELECT COUNT(*) FROM entity_events").fetchone()[0] or 0)
    except sqlite3.OperationalError:
        return 0


def up(conn: sqlite3.Connection) -> Dict[str, Any]:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entity_events (
            event_id       TEXT PRIMARY KEY,
            entity_id      TEXT NOT NULL,
            uid            TEXT,
            country_code   TEXT,
            category       TEXT NOT NULL,
            event_type     TEXT NOT NULL,
            title_zh       TEXT,
            title_en       TEXT,
            severity       INTEGER NOT NULL DEFAULT 1,
            event_date     TEXT NOT NULL,
            amount_usd     REAL,
            status         TEXT,
            detail         TEXT,
            source_id      TEXT,
            provenance     TEXT NOT NULL DEFAULT 'synthetic_generated',
            as_of          TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS ix_ev_entity ON entity_events(entity_id, event_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_ev_type ON entity_events(event_type)")

    if _existing(conn) > 0:
        return {"skipped": True, "rows": _existing(conn)}

    months = _months()
    rows = []
    for ent in _entity_rows(conn):
        eid = ent["entity_id"]
        seed = _digest("%s|events" % eid)

        changes = 3 + seed % 5
        admin_hits = 0 if seed % 10 < 4 else 1 + seed % 3
        judicial = 0 if seed % 10 < 7 else 1 + seed % 3
        tenders = 0 if seed % 10 < 5 else 1 + seed % 4
        abnormal = 1 if seed % 9 == 0 else 0

        def add(category: str, kind: str, month: str, day: int, detail: str = ""):
            sid = _digest("%s|%s|%s|%s" % (eid, kind, month, day))
            rows.append((
                "EV%06d" % (len(rows) + 1), eid, ent["uid"], ent["country_code"], category, kind,
                TITLES[kind][0], TITLES[kind][1], SEVERITY[kind], _date(month, day),
                _amount(kind, sid), _status(kind, sid), detail or None,
                "src_syn_events", "synthetic_generated", "2025-12",
            ))

        for i in range(changes):
            add("change", _pick(TYPES["change"], seed + i * 7),
                months[(seed + i * 5) % len(months)], 3 + (seed + i) % 24)

        for i in range(admin_hits):
            add("admin", _pick(TYPES["admin"], seed + i * 13),
                months[(seed + i * 11) % len(months)], 5 + (seed + i) % 20,
                detail="罚款已缴纳" if seed % 2 == 0 else "罚款未缴")

        if judicial:
            base = (seed % 8) + 2
            jm = months[base % len(months)]
            add("judicial", "judgment", jm, 8, detail="一审判决生效")
            for i in range(judicial - 1):
                fm = months[(base + 2 + i) % len(months)]
                kind = "enforcement" if i == 0 else _pick(("dishonest", "limit_high", "equity_freeze"), seed + i)
                add("judicial", kind, fm, 12 + i, detail="未履行生效法律文书" if kind == "dishonest" else "执行阶段")

        for i in range(tenders):
            add("tender", "tender_win" if seed % 2 == 0 else "tender_bid",
                months[(seed + i * 9) % len(months)], 10 + i,
                detail="公开招标" if i % 2 == 0 else "邀请招标")

        if abnormal:
            am = months[(seed % 12)]
            add("operation", "abnormal_listed", am, 6, detail="通过登记的住所无法联系")
            add("operation", "abnormal_removed", months[(seed % 12 + 3) % len(months)], 6, detail="已履行公示义务")

    if not rows:
        return {"events": 0, "note": "no entities in window"}
    conn.executemany("INSERT INTO entity_events VALUES (%s)" % ",".join("?" * len(rows[0])), rows)
    conn.commit()
    return {"inserted": len(rows)}


def down(conn: sqlite3.Connection) -> Dict[str, Any]:
    conn.execute("DROP TABLE IF EXISTS entity_events")
    return {"dropped": "entity_events"}
