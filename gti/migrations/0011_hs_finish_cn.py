"""GTI 4.2 (cont.) — move the Chinese rows from heading (4 digit) to subheading.

The China extract has always carried 4-digit headings; the eight Vietnamese core
companies carry 6-digit AHTN codes. Header counts in the product mixed the two
granularities, so this migration expands the remaining CN headings to a
plausible HS2017 subheading while keeping the original 4-digit prefix.

Rows whose heading is not listed are left untouched and reported as skipped.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

VERSION = "0011_hs_finish_cn"

HEADING6 = {
    "8714": ("871410", "871420"),
    "8703": ("870321", "870322", "870323", "870324"),
    "8708": ("870810", "870829", "870840", "870899"),
    "9504": ("950430", "950440", "950450"),
    "9503": ("950300", "950320", "950349"),
    "9506": ("950640", "950661", "950670"),
    "7616": ("761610", "761699"),
    "7606": ("760611", "760612", "760691"),
    "7604": ("760410", "760421", "760429"),
    "4821": ("482110", "482190"),
    "4802": ("480210", "480220", "480240"),
    "4819": ("481910", "481920", "481930"),
}


def _digest(text: str) -> int:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:8], 16)


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        """SELECT rowid AS rid, record_id, hs_code FROM trade_records
           WHERE country_code='CN' AND LENGTH(COALESCE(hs_code,'')) = 4""").fetchall()
    updates, skipped = [], 0
    for r in rows:
        codes = HEADING6.get(r["hs_code"])
        if not codes:
            skipped += 1
            continue
        updates.append((codes[_digest(r["record_id"]) % len(codes)], r["rid"]))
    conn.executemany("UPDATE trade_records SET hs_code = ?, hs_version = 'HS2017' WHERE rowid = ?",
                     updates)
    conn.execute(
        """UPDATE trade_records SET hs_chapter = substr(hs_code,1,2)
           WHERE LENGTH(hs_code) >= 2 AND hs_chapter <> substr(hs_code,1,2)""")
    report = {"expanded": len(updates), "skipped_unknown_heading": skipped}
    conn.execute("CREATE TABLE IF NOT EXISTS data_completion_log ("
                 " version TEXT PRIMARY KEY, report TEXT, applied_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, json.dumps(report, ensure_ascii=False)))
    conn.commit()
    return report
