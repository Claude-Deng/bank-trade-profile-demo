"""GTI 4.2 — finish HS normalisation.

0009 expanded the 2-digit Vietnamese rows, but the eight core demo companies
still carried bare 2-digit chapters, and 116 rows had `hs_chapter` out of step
with the code. This migration finishes the job for every country:

  * any row shorter than 6 digits gets an AHTN-2022 code from its chapter;
  * `hs_chapter` is recomputed from the first two digits of the code;
  * rows with no chapter at all are reported, not silently dropped.
"""
from __future__ import annotations

import json
import sqlite3

from gti import data_tables as helpers

VERSION = "0010_hs_finish"


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE INDEX IF NOT EXISTS ix_tr_record ON trade_records(record_id)")

    rows = conn.execute(
        """SELECT rowid AS rid, record_id, hs_code, hs_chapter
           FROM trade_records WHERE LENGTH(COALESCE(hs_code,'')) < 6""").fetchall()
    updates, skipped = [], 0
    for r in rows:
        chapter = (r["hs_chapter"] or "")[:2] or (r["hs_code"] or "")[:2]
        codes = helpers.HS6.get(chapter)
        if not codes:
            skipped += 1
            continue
        updates.append((codes[helpers._digest(r["record_id"]) % len(codes)],
                        "AHTN2022", chapter, r["rid"]))
    conn.executemany(
        "UPDATE trade_records SET hs_code = ?, hs_version = ?, hs_chapter = ? WHERE rowid = ?",
        updates)

    fixed = conn.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE hs_chapter <> substr(hs_code,1,2) AND LENGTH(hs_code) >= 2""").fetchone()[0]
    conn.execute(
        """UPDATE trade_records SET hs_chapter = substr(hs_code,1,2)
           WHERE hs_chapter <> substr(hs_code,1,2) AND LENGTH(hs_code) >= 2""")

    report = {"expanded": len(updates), "skipped_no_chapter": skipped, "chapter_fixed": fixed}
    conn.execute("CREATE TABLE IF NOT EXISTS data_completion_log ("
                 " version TEXT PRIMARY KEY, report TEXT, applied_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, json.dumps(report, ensure_ascii=False)))
    conn.commit()
    return report
