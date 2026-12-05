"""Relation graph for one entity: markets, chapters, buyers, suppliers, lanes, peers.

Everything here is a query over the read-only views created by 0006_relations.
No business rules are computed in the frontend; the numbers come from SQL.
"""
from __future__ import annotations

import sqlite3
from datetime import date

MAX_MARKETS = 6
MAX_CHAPTERS = 5
MAX_BUYERS = 6
MAX_SUPPLIERS = 4
MAX_LANES = 4
IDLE_DAYS = 120
NEW_BUYER_MONTHS = 6


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    cur = conn.execute(sql, params)
    return cur.fetchall()


def _share(part: float, total: float) -> float:
    if not total:
        return 0.0
    return round(100.0 * part / total, 1)


def _month_index(m: str) -> int:
    y, mo = m.split("-")
    return int(y) * 12 + int(mo) - 1


def _month_label(idx: int) -> str:
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def _days_between(a: str, b: str) -> int:
    ya, ma, da = (int(x) for x in a.split("-"))
    yb, mb, db = (int(x) for x in b.split("-"))
    return (date(yb, mb, db) - date(ya, ma, da)).days


def for_entity(conn: sqlite3.Connection, uid: str) -> dict:
    ent = conn.execute(
        """SELECT e.*, (SELECT COUNT(DISTINCT month) FROM trade_records t
                        WHERE t.entity_id = e.entity_id AND t.amount_usd > 0) AS months,
                  (SELECT MIN(month) FROM trade_records t WHERE t.entity_id = e.entity_id AND t.amount_usd > 0) AS first_month,
                  (SELECT MAX(month) FROM trade_records t WHERE t.entity_id = e.entity_id AND t.amount_usd > 0) AS last_month
           FROM entities e WHERE e.uid = ?""",
        (uid,),
    ).fetchone()
    if ent is None:
        raise LookupError(uid)

    eid = ent["entity_id"]
    as_of = ent["last_month"] or ""
    totals = conn.execute(
        """SELECT SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
                  SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd
           FROM trade_records WHERE entity_id = ? AND amount_usd > 0""",
        (eid,),
    ).fetchone()
    export_total = float(totals["export_usd"] or 0.0)
    imp_total = float(totals["import_usd"] or 0.0)

    # ---- markets ---------------------------------------------------------
    mrows = _rows(
        conn,
        """SELECT m.market, m.export_usd, m.import_usd, m.records, m.months, m.first_month, m.last_month,
                  c.label AS label, c.label_en, c.label_vi
           FROM v_entity_market m LEFT JOIN countries c ON c.code = m.market
           WHERE m.entity_id = ? AND m.export_usd > 0 ORDER BY m.export_usd DESC LIMIT ?""",
        (eid, MAX_MARKETS),
    )
    markets = []
    for r in mrows:
        chapters = _rows(
            conn,
            """SELECT x.chapter, h.label AS label, h.label_en, h.label_vi, x.export_usd
               FROM v_entity_market_chapter x LEFT JOIN hs_chapters h ON h.chapter = x.chapter
               WHERE x.entity_id = ? AND x.market = ? AND x.export_usd > 0
               ORDER BY x.export_usd DESC LIMIT 3""",
            (eid, r["market"]),
        )
        buyers = _rows(
            conn,
            """SELECT b.buyer_id, b.buyer_name, b.buyer_country, b.amount_usd, b.shipments, b.last_date
               FROM v_buyer_activity b
               WHERE b.entity_id = ? AND b.buyer_country = ?
               ORDER BY b.amount_usd DESC LIMIT 3""",
            (eid, r["market"]),
        )
        lanes = _rows(
            conn,
            """SELECT l.from_port, l.to_port, l.shipments, l.amount_usd
               FROM v_lane_activity l WHERE l.entity_id = ? AND l.market = ?
               ORDER BY l.amount_usd DESC LIMIT 2""",
            (eid, r["market"]),
        )
        markets.append({
            "code": r["market"],
            "label": r["label"] or r["market"],
            "label_en": r["label_en"] or r["market"],
            "label_vi": r["label_vi"] or r["label_en"] or r["market"],
            "export_usd": round(float(r["export_usd"] or 0), 2),
            "import_usd": round(float(r["import_usd"] or 0), 2),
            "share_pct": _share(float(r["export_usd"] or 0), export_total),
            "records": int(r["records"]),
            "months": int(r["months"]),
            "first_month": r["first_month"],
            "last_month": r["last_month"],
            "chapters": [
                {
                    "chapter": c["chapter"],
                    "label": c["label"] or c["chapter"],
                    "label_en": c["label_en"] or c["chapter"],
                    "label_vi": c["label_vi"] or c["label_en"] or c["chapter"],
                    "export_usd": round(float(c["export_usd"] or 0), 2),
                }
                for c in chapters
            ],
            "buyers": [
                {
                    "buyer_id": b["buyer_id"],
                    "name": b["buyer_name"],
                    "country": b["buyer_country"],
                    "amount_usd": round(float(b["amount_usd"] or 0), 2),
                    "shipments": int(b["shipments"]),
                    "last_date": b["last_date"],
                }
                for b in buyers
            ],
            "lanes": [
                {"from": l["from_port"], "to": l["to_port"], "shipments": int(l["shipments"]),
                 "amount_usd": round(float(l["amount_usd"] or 0), 2)}
                for l in lanes
            ],
        })

    # ---- sourcing (import side, by country) ------------------------------
    src_rows = _rows(
        conn,
        """SELECT t.partner_country AS market, SUM(t.amount_usd) AS usd,
                  COUNT(DISTINCT t.partner_entity_uid) AS suppliers, COUNT(*) AS records
           FROM trade_records t
           WHERE t.entity_id = ? AND lower(t.direction) IN ('i','import') AND t.amount_usd > 0
           GROUP BY t.partner_country ORDER BY usd DESC LIMIT 5""",
        (eid,),
    )
    sourcing = [{
        "code": r["market"],
        "usd": round(float(r["usd"] or 0), 2),
        "share_pct": _share(float(r["usd"] or 0), imp_total),
        "suppliers": int(r["suppliers"] or 0),
        "records": int(r["records"]),
    } for r in src_rows]

    # ---- chapters --------------------------------------------------------
    crows = _rows(
        conn,
        """SELECT x.chapter, h.label AS label, h.label_en, h.label_vi,
                  SUM(x.export_usd) AS export_usd, COUNT(DISTINCT x.market) AS markets
           FROM v_entity_market_chapter x LEFT JOIN hs_chapters h ON h.chapter = x.chapter
           WHERE x.entity_id = ? AND x.export_usd > 0
           GROUP BY x.chapter ORDER BY export_usd DESC LIMIT ?""",
        (eid, MAX_CHAPTERS),
    )
    chapters = []
    for r in crows:
        top = _rows(
            conn,
            """SELECT market, export_usd FROM v_entity_market_chapter
               WHERE entity_id = ? AND chapter = ? AND export_usd > 0
               ORDER BY export_usd DESC LIMIT 3""",
            (eid, r["chapter"]),
        )
        chapters.append({
            "chapter": r["chapter"],
            "label": r["label"] or r["chapter"],
            "label_en": r["label_en"] or r["chapter"],
            "label_vi": r["label_vi"] or r["label_en"] or r["chapter"],
            "export_usd": round(float(r["export_usd"] or 0), 2),
            "share_pct": _share(float(r["export_usd"] or 0), export_total),
            "markets": int(r["markets"]),
            "top_markets": [{"code": t["market"], "export_usd": round(float(t["export_usd"] or 0), 2)} for t in top],
        })

    # ---- buyers ----------------------------------------------------------
    brows = _rows(
        conn,
        """SELECT * FROM v_buyer_activity WHERE entity_id = ?
           ORDER BY amount_usd DESC LIMIT ?""",
        (eid, MAX_BUYERS),
    )
    as_of_idx = _month_index(as_of) if as_of else None
    buyers = []
    for b in brows:
        chs = _rows(
            conn,
            """SELECT chapter, amount_usd FROM v_buyer_chapter
               WHERE entity_id = ? AND buyer_id = ? ORDER BY amount_usd DESC LIMIT 2""",
            (eid, b["buyer_id"]),
        )
        first_idx = _month_index(b["first_date"][:7])
        status = "active"
        if as_of_idx is not None and as_of_idx - first_idx < NEW_BUYER_MONTHS:
            status = "new"
        if as_of and b["last_date"] and _days_between(b["last_date"], as_of + "-28") > IDLE_DAYS:
            status = "idle"
        buyers.append({
            "buyer_id": b["buyer_id"],
            "name": b["buyer_name"],
            "country": b["buyer_country"],
            "city": b["buyer_city"],
            "amount_usd": round(float(b["amount_usd"] or 0), 2),
            "shipments": int(b["shipments"]),
            "first_date": b["first_date"],
            "last_date": b["last_date"],
            "lanes": int(b["lanes"]),
            "chapters": [{"chapter": c["chapter"], "amount_usd": round(float(c["amount_usd"] or 0), 2)} for c in chs],
            "status": status,
        })

    # ---- suppliers -------------------------------------------------------
    srows = _rows(
        conn,
        """SELECT s.supplier_uid, s.supplier_country, s.chapter,
                  SUM(s.amount_usd) AS amount_usd, MIN(s.first_month) AS first_month, MAX(s.last_month) AS last_month,
                  e.entity_name AS name, e.country_code AS country_code
           FROM v_entity_supplier s LEFT JOIN entities e ON e.uid = s.supplier_uid
           WHERE s.entity_id = ?
           GROUP BY s.supplier_uid ORDER BY amount_usd DESC LIMIT ?""",
        (eid, MAX_SUPPLIERS),
    )
    suppliers = [{
        "uid": s["supplier_uid"],
        "name": s["name"] or s["supplier_uid"],
        "country": s["country_code"] or s["supplier_country"],
        "chapter": s["chapter"],
        "amount_usd": round(float(s["amount_usd"] or 0), 2),
        "share_pct": _share(float(s["amount_usd"] or 0), imp_total),
        "first_month": s["first_month"],
        "last_month": s["last_month"],
    } for s in srows]

    # ---- lanes -----------------------------------------------------------
    lrows = _rows(
        conn,
        """SELECT from_port, to_port, market, shipments, amount_usd, first_date, last_date
           FROM v_lane_activity WHERE entity_id = ?
           ORDER BY amount_usd DESC LIMIT ?""",
        (eid, MAX_LANES),
    )
    lanes = [{
        "from": l["from_port"], "to": l["to_port"], "market": l["market"],
        "shipments": int(l["shipments"]), "amount_usd": round(float(l["amount_usd"] or 0), 2),
        "first_date": l["first_date"], "last_date": l["last_date"],
    } for l in lrows]

    # ---- peers (same province + industry) --------------------------------
    peer_rows = _rows(
        conn,
        """SELECT e.entity_id, e.entity_name, e.uid,
                  (SELECT SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END)
                     FROM trade_records t WHERE t.entity_id = e.entity_id) AS export_usd
           FROM entities e
           WHERE e.country_code = ? AND e.industry = ? AND e.entity_id <> ? AND COALESCE(e.entity_type,'') = 'company'
           ORDER BY export_usd DESC LIMIT 40""",
        (ent["country_code"], ent["industry"], eid),
    )
    own_markets = {m["code"] for m in markets}
    peer_market_rows = _rows(
        conn,
        """SELECT t.partner_country AS market, COUNT(DISTINCT t.entity_id) AS entities, SUM(t.amount_usd) AS usd
           FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
           WHERE e.country_code = ? AND e.industry = ? AND e.entity_id <> ?
             AND lower(t.direction) IN ('e','export') AND t.amount_usd > 0
           GROUP BY t.partner_country ORDER BY usd DESC LIMIT 8""",
        (ent["country_code"], ent["industry"], eid),
    )
    peers = {
        "count": len(peer_rows),
        "markets": [
            {
                "code": r["market"],
                "entities": int(r["entities"]),
                "export_usd": round(float(r["usd"] or 0), 2),
                "has_self": r["market"] in own_markets,
            }
            for r in peer_market_rows
        ],
    }

    # ---- coverage & gaps -------------------------------------------------
    companies = sum(1 for _ in range(0))  # placeholder for symmetry
    gaps = []
    if not buyers:
        gaps.append({"key": "gap.no_buyers", "params": {}})
    if export_total <= 0:
        gaps.append({"key": "gap.no_trade", "params": {}})
    if ent["data_status"] == "synthetic":
        gaps.append({"key": "gap.synthetic", "params": {}})

    peer_gaps = [m for m in peers["markets"] if not m["has_self"] and m["entities"] >= 4][:3]

    return {
        "entity": {
            "uid": uid,
            "entity_id": eid,
            "name": ent["entity_name"],
            "english_name": ent["english_name"],
            "country_code": ent["country_code"],
            "industry": ent["industry"],
            "province": ent["province"],
            "data_status": ent["data_status"],
            "identity_status": ent["identity_status"],
        },
        "as_of": as_of,
        "coverage": {
            "months": int(ent["months"] or 0),
            "first_month": ent["first_month"],
            "last_month": ent["last_month"],
            "export_usd": round(export_total, 2),
            "import_usd": round(imp_total, 2),
        },
        "markets": markets,
        "sourcing": sourcing,
        "peer_gaps": peer_gaps,
        "chapters": chapters,
        "buyers": buyers,
        "suppliers": suppliers,
        "lanes": lanes,
        "peers": peers,
        "gaps": gaps,
        "counts": {
            "markets": len(markets),
            "chapters": len(chapters),
            "buyers": len(buyers),
            "suppliers": len(suppliers),
            "sourcing": len(sourcing),
            "peer_gaps": len(peer_gaps),
            "lanes": len(lanes),
        },
    }


def market_chapter_matrix(conn: sqlite3.Connection, country: str, limit: int = 8) -> dict:
    top = _rows(
        conn,
        """SELECT market, SUM(export_usd) AS usd FROM v_market_chapter
           WHERE country_code = ? GROUP BY market ORDER BY usd DESC LIMIT ?""",
        (country.upper(), limit),
    )
    markets = [r["market"] for r in top]
    chapters = [r[0] for r in _rows(
        conn,
        """SELECT chapter FROM v_market_chapter WHERE country_code = ?
           GROUP BY chapter ORDER BY SUM(export_usd) DESC LIMIT 8""",
        (country.upper(),),
    )]
    cells = {}
    for r in _rows(
        conn,
        """SELECT market, chapter, export_usd, entities FROM v_market_chapter
           WHERE country_code = ?""",
        (country.upper(),),
    ):
        if r["market"] in markets and r["chapter"] in chapters:
            cells[(r["market"], r["chapter"])] = {
                "usd": round(float(r["export_usd"] or 0), 2),
                "entities": int(r["entities"]),
            }
    in_view = {}
    for (mkt, _ch), cell in cells.items():
        in_view[mkt] = in_view.get(mkt, 0.0) + cell["usd"]
    return {
        "country": country.upper(),
        "markets": [
            {
                "code": m,
                "usd": round(float(next((r["usd"] for r in top if r["market"] == m), 0) or 0), 2),
                "usd_in_view": round(in_view.get(m, 0.0), 2),
            }
            for m in markets
        ],
        "chapters": chapters,
        "cells": [
            {"market": m, "chapter": c, "usd": cells[(m, c)]["usd"], "entities": cells[(m, c)]["entities"]}
            for m in markets for c in chapters if (m, c) in cells
        ],
    }
