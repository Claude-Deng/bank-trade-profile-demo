"""Label the eight core companies' HS codes as simulated classifications.

The eight demo companies were re-generated after 0009/0010/0011, so their HS
codes went back to the two-digit chapter. This migration gives them the same
treatment as every other row: keep the original value, assign a six-digit code
deterministically and record that the code is inferred, not declared.
"""
from __future__ import annotations

import sqlite3

from gti import data_tables

VERSION = "0013_core_hs_provenance"
METHOD = "deterministic_allocation_from_chapter"


def up(conn: sqlite3.Connection) -> dict:
    rows = conn.execute(
        "SELECT rowid AS rid, entity_id, hs_code, hs_chapter FROM trade_records "
        "WHERE hs_code_status IS NULL OR length(hs_code) < 6"
    ).fetchall()
    updated = 0
    for r in rows:
        chapter = (r["hs_chapter"] or (r["hs_code"] or "")[:2]).strip()
        codes = data_tables.HS6.get(chapter)
        if not codes:
            conn.execute(
                "UPDATE trade_records SET hs_code_status = 'unknown', "
                "classification_method = 'unmapped_chapter', original_hs_code = ? "
                "WHERE rowid = ?",
                (r["hs_code"] or "", r["rid"]),
            )
            continue
        code = codes[data_tables._digest(str(r["entity_id"]) + "|" + str(r["rid"])) % len(codes)]
        conn.execute(
            "UPDATE trade_records SET original_hs_code = ?, hs_code = ?, hs_chapter = ?, "
            "hs_code_status = 'synthetic_inferred', classification_method = ?, "
            "classification_confidence = 0 WHERE rowid = ?",
            (r["hs_code"] or "", code, code[:2], METHOD, r["rid"]),
        )
        updated += 1
    return {"rows": len(rows), "updated": updated}


def down(conn: sqlite3.Connection) -> None:
    conn.execute(
        "UPDATE trade_records SET hs_code = original_hs_code, hs_code_status = NULL, "
        "classification_method = NULL, classification_confidence = NULL, original_hs_code = NULL "
        "WHERE classification_method = ?",
        (METHOD,),
    )
