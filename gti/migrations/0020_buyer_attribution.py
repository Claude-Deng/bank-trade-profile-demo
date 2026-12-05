"""Attach synthetic purchases to the exporter that actually shipped.

Purchases were first assigned to a random entity of the origin country.  A
purchase is only "observed" evidence for a company if that company exported
the product to the destination in that period, so re-point every purchase at
the largest such exporter when one exists.
"""

from __future__ import annotations

import sqlite3

VERSION = "0020_buyer_attribution"


def _columns(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def up(conn: sqlite3.Connection) -> dict:
    cols = _columns(conn, "buyer_purchases")
    stats = {"total": 0, "attributed": 0, "left_market_sample": 0}

    total = conn.execute("SELECT COUNT(*) FROM buyer_purchases").fetchone()[0]
    stats["total"] = int(total or 0)

    rows = conn.execute(
        "SELECT purchase_id, destination_country, hs6, period FROM buyer_purchases"
    ).fetchall()

    for pid, dest, hs6, period in rows:
        match = conn.execute(
            """
            SELECT entity_id FROM trade_records
            WHERE month = ? AND hs_code = ? AND partner_country = ?
              AND amount_usd > 0 AND COALESCE(transit_flag, 0) = 0
              AND lower(COALESCE(direction, '')) IN ('e', 'export')
            GROUP BY entity_id
            ORDER BY SUM(amount_usd) DESC
            LIMIT 1
            """,
            (period, hs6, dest),
        ).fetchone()
        if match:
            conn.execute(
                "UPDATE buyer_purchases SET supplier_uid = ?, supplier_identity_status = 'named_supplier' "
                "WHERE purchase_id = ?",
                (match[0], pid),
            )
            stats["attributed"] += 1
        else:
            conn.execute(
                "UPDATE buyer_purchases SET supplier_uid = NULL, supplier_identity_status = 'unknown_supplier' "
                "WHERE purchase_id = ?",
                (pid,),
            )
            stats["left_market_sample"] += 1

    conn.commit()
    return stats


def down(conn: sqlite3.Connection) -> dict:
    return {"note": "no structural change"}
