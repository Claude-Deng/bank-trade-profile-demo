"""B1 — cross signals between corporate risk events and trade behaviour.

Rules (deterministic, every number traceable to a query):

R1 event_trade_drop   : a judicial/admin event is followed by a >=20% drop in
                        exports over the next 6 months versus the 6 before it.
R2 concentration_risk : top market share >= 35% AND at least one judicial or
                        administrative event in the window.
R3 idle_buyer_penalty : at least one customer idle for 6+ months AND at least
                        one penalty on record.
"""
from __future__ import annotations

import sqlite3

EXPORT = "lower(t.direction) IN ('e','export')"
VALID = "t.amount_usd > 0 AND t.transit_flag = 0"

MIN_DROP = 0.20
TOP_SHARE = 0.35


def _shift(month: str, back: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    m += back
    while m <= 0:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return "%04d-%02d" % (y, m)


def _sum(conn, entity_id, start, end):
    row = conn.execute(
        "SELECT COALESCE(SUM(t.amount_usd),0) FROM trade_records t "
        "WHERE t.entity_id=? AND %s AND %s AND t.month BETWEEN ? AND ?" % (EXPORT, VALID),
        (entity_id, start, end)).fetchone()
    return float(row[0] or 0)


def event_trade_drop(conn: sqlite3.Connection, entity_id: str, months: int = 18) -> list[dict]:
    last = conn.execute(
        "SELECT MAX(month) FROM trade_records t WHERE t.entity_id=? AND %s AND %s" % (EXPORT, VALID),
        (entity_id,)).fetchone()[0]
    if not last:
        return []
    start = _shift(last, -(months - 1))
    out = []
    rows = conn.execute(
        "SELECT event_id, event_date, category, title_zh, evidence_no FROM entity_events "
        "WHERE entity_id=? AND category IN ('judicial','admin') AND substr(event_date,1,7) BETWEEN ? AND ? "
        "ORDER BY event_date DESC LIMIT 6", (entity_id, start, last)).fetchall()
    for r in rows:
        d = r["event_date"][:7]
        before = _sum(conn, entity_id, _shift(d, -6), _shift(d, -1))
        after = _sum(conn, entity_id, d, _shift(d, 6))
        if before <= 0:
            continue
        change = (after - before) / before
        if change <= -MIN_DROP:
            out.append({
                "code": "event_trade_drop",
                "severity": "high" if change <= -0.4 else "medium",
                "event_id": r["event_id"],
                "event_date": r["event_date"],
                "event_category": r["category"],
                "event_title": r["title_zh"],
                "evidence_no": r["evidence_no"],
                "metric": {"before_usd": round(before, 2), "after_usd": round(after, 2),
                           "change_pct": round(change * 100, 1), "window": [d, _shift(d, 6)]},
            })
    return out


def concentration_risk(conv, entity_id: str, markets: list[dict]) -> list[dict]:
    if not markets:
        return []
    total = sum(float(m.get("export_usd") or 0) for m in markets)
    if total <= 0:
        return []
    top = max(markets, key=lambda m: float(m.get("export_usd") or 0))
    share = float(top.get("export_usd") or 0) / total
    if share < TOP_SHARE:
        return []
    n = conv.execute(
        "SELECT COUNT(*) FROM entity_events WHERE entity_id=? AND category IN ('judicial','admin')",
        (entity_id,)).fetchone()[0]
    if not n:
        return []
    return [{
        "code": "concentration_risk",
        "severity": "high" if share >= 0.5 else "medium",
        "metric": {"market": top.get("market") or top.get("code"), "share_pct": round(share * 100, 1),
                   "risk_events": int(n), "export_usd": round(float(top.get("export_usd") or 0), 2)},
    }]


def idle_buyer_penalty(conn: sqlite3.Connection, entity_id: str, departed: int) -> list[dict]:
    if departed < 1:
        return []
    n = conn.execute(
        "SELECT COUNT(*) FROM entity_events WHERE entity_id=? AND category='admin'",
        (entity_id,)).fetchone()[0]
    if not n:
        return []
    return [{
        "code": "idle_buyer_penalty",
        "severity": "medium",
        "metric": {"departed_customers": int(departed), "penalties": int(n)},
    }]


def build(conn: sqlite3.Connection, entity_id: str, markets: list[dict], departed: int = 0) -> dict:
    items = []
    items += event_trade_drop(conn, entity_id)
    items += concentration_risk(conn, entity_id, markets)
    items += idle_buyer_penalty(conn, entity_id, departed)
    return {"count": len(items), "items": items, "provenance": "derived_from_events_and_trade"}
