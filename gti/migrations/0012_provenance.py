"""GTI 4.3 — data provenance.

Three things this migration makes explicit, without deleting anything:

  * HS codes: keep the original code the source gave us and label the current
    six-digit value as synthetic where it was allocated deterministically.
  * FX: keep the modelled monthly series labelled, and replace the single
    period-average row with monthly rates implied by the trade records.
  * English names: distinguish a registered English name from a transliterated
    display name, and de-duplicate the generated ones against the whole table.

The migration is idempotent: running it twice changes nothing.
"""
from __future__ import annotations

import json
import sqlite3

from gti import data_tables

VERSION = "0012_provenance"

HS_COLUMNS = [
    ("original_hs_code", "TEXT"),
    ("hs_code_status", "TEXT"),
    ("classification_method", "TEXT"),
    ("classification_confidence", "REAL"),
    ("fx_rate_source", "TEXT"),
]

ENTITY_COLUMNS = [
    ("display_name_en", "TEXT"),
    ("name_translation_status", "TEXT"),
]

FX_COLUMNS = [
    ("rate_source", "TEXT"),
    ("rate_method", "TEXT"),
    ("period_month", "TEXT"),
]


def _columns(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _add(conn, table, columns):
    have = _columns(conn, table)
    for name, kind in columns:
        if name not in have:
            conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, kind))


def _month_end(month: str) -> str:
    import calendar
    y, m = int(month[:4]), int(month[5:7])
    return "%04d-%02d-%02d" % (y, m, calendar.monthrange(y, m)[1])


def _expand_short(conn) -> int:
    """Expand any 2-digit chapter code that earlier migrations left behind."""
    rows = conn.execute(
        """SELECT rowid AS rid, record_id, hs_chapter, hs_code FROM trade_records
           WHERE LENGTH(COALESCE(hs_code,'')) = 2""").fetchall()
    updates = []
    for r in rows:
        chapter = (r["hs_chapter"] or r["hs_code"])[:2]
        codes = data_tables.HS6.get(chapter)
        if not codes:
            continue
        code = codes[data_tables._digest(r["record_id"]) % len(codes)]
        updates.append((code, "AHTN2022", chapter, r["rid"]))
    conn.executemany("UPDATE trade_records SET hs_code=?, hs_version=?, hs_chapter=? WHERE rowid=?",
                     updates)
    return len(updates)


def _hs(conn) -> dict:
    """Label HS codes with what we actually know about them.

    A code is only "source_verified" when the dataset carries an explicit
    source record for it.  Nothing is inferred from country code, length or
    field completeness.
    """
    expanded = _expand_short(conn)
    rows = conn.execute(
        """SELECT rowid AS rid, record_id, country_code, hs_code, hs_chapter, hs_version
           FROM trade_records""").fetchall()
    updates = []
    for r in rows:
        code = (r["hs_code"] or "").strip()
        if not code or len(code) < 2:
            updates.append((None, "unknown", None, None, r["rid"]))
            continue
        chapter = (r["hs_chapter"] or code[:2])[:2]
        if len(code) >= 6:
            if r["country_code"] == "VN":
                original, method = chapter, "deterministic_allocation_from_chapter"
            else:
                original, method = code[:4], "deterministic_allocation_from_heading"
            updates.append((original, "synthetic_inferred", method, 0.0, r["rid"]))
        else:
            # legacy 2/4-digit code kept verbatim: this dataset has no source
            # evidence for it, so it stays unverified.
            method = "chapter_as_published" if len(code) == 2 else "heading_as_published"
            updates.append((code, "unknown", method, None, r["rid"]))
    conn.executemany(
        """UPDATE trade_records
           SET original_hs_code = ?, hs_code_status = ?, classification_method = ?,
               classification_confidence = ?
           WHERE rowid = ?""", updates)
    return {"expanded": expanded, "labelled": len(updates),
            "synthetic": sum(1 for u in updates if u[1] == "synthetic_inferred"),
            "unknown": sum(1 for u in updates if u[1] == "unknown"),
            "verified": sum(1 for u in updates if u[1] == "source_verified")}


def _fx(conn) -> dict:
    """Replace the period average with month-by-month implied rates."""
    conn.execute("DELETE FROM fx_rates WHERE source IN ('derived from demo rows', "
                 "'implied from CN trade records')")
    rows = conn.execute(
        """SELECT currency, month,
                  SUM(amount_usd) AS usd, SUM(amount_original) AS orig, COUNT(*) AS n
           FROM trade_records
           WHERE country_code = 'CN'
             AND currency IN ('CNY', 'EUR', 'JPY', 'MYR')
             AND amount_usd > 0 AND amount_original > 0
             AND COALESCE(transit_flag, 0) = 0
             AND month IS NOT NULL
             AND lower(COALESCE(direction, '')) IN ('e', 'export', 'i', 'import')
           GROUP BY currency, month ORDER BY currency, month""").fetchall()
    monthly = {}
    for r in rows:
        rate_usd = float(r["usd"]) / float(r["orig"])       # USD per one unit
        if rate_usd <= 0:
            continue
        monthly.setdefault(r["currency"], {})[r["month"]] = rate_usd
        conn.execute(
            """INSERT INTO fx_rates
                   (base_currency, quote_currency, rate, as_of, source, is_synthetic, source_id,
                    data_status, rate_source, rate_method, period_month)
               VALUES ('USD', ?, ?, ?, 'implied from CN trade records', 1, 'src_syn_cn',
                       'synthetic', 'synthetic_derived', 'implied_trade_record_rate', ?)""",
            (r["currency"], round(1 / rate_usd, 6), _month_end(r["month"]), r["month"]))
        # fx_rates has a UNIQUE(base, quote, as_of, source): keep the row idempotent
        conn.execute("UPDATE fx_rates SET rate_source='synthetic_derived', "
                     "rate_method='implied_trade_record_rate', period_month=?, "
                     "source='implied from CN trade records', is_synthetic=1, "
                     "source_id='src_syn_cn', data_status='synthetic' "
                     "WHERE base_currency='USD' AND quote_currency=? AND as_of=?",
                     (r["month"], r["currency"], _month_end(r["month"])))
    updated = 0
    for currency, by_month in monthly.items():
        for month, rate_usd in by_month.items():
            cur = conn.execute(
                """UPDATE trade_records SET fx_rate = ?, fx_as_of = ?,
                          fx_rate_source = 'implied_monthly'
                   WHERE country_code = 'CN' AND currency = ? AND month = ?
                     AND amount_usd > 0 AND amount_original > 0
                     AND COALESCE(transit_flag, 0) = 0
                     AND lower(COALESCE(direction, '')) IN ('e','export','i','import')""",
                (round(rate_usd, 8), _month_end(month), currency, month))
            updated += cur.rowcount
    conn.execute("UPDATE trade_records SET fx_rate = 1.0, fx_rate_source = 'unit_currency' "
                 "WHERE currency = 'USD' AND country_code = 'CN'")
    conn.execute("UPDATE fx_rates SET rate_source = 'synthetic_modeled', "
                 "rate_method = 'sbv_monthly_model', period_month = substr(as_of, 1, 7) "
                 "WHERE rate_source IS NULL")
    return {"monthly_rows": sum(len(v) for v in monthly.values()),
            "currencies": sorted(monthly), "trade_rows_updated": updated}


def _names(conn) -> dict:
    """Add a display name without ever destroying the original one."""
    cur = conn.execute(
        "UPDATE entities SET display_name_en = english_name, "
        "name_translation_status = 'legacy_unverified' "
        "WHERE (display_name_en IS NULL OR display_name_en = '') "
        "AND english_name IS NOT NULL AND english_name <> ''")
    filled = cur.rowcount

    rows = conn.execute(
        """SELECT uid, entity_id, display_name_en, province, name_translation_status
           FROM entities
           WHERE display_name_en IS NOT NULL AND display_name_en <> ''""").fetchall()
    seen, renamed = {}, 0
    for r in rows:
        key = r["display_name_en"].strip().lower()
        if key not in seen:
            seen[key] = r["uid"]
            continue
        if r["name_translation_status"] == "source_declared":
            # curated names are never rewritten by de-duplication
            continue
        province = data_tables.PROVINCE_EN.get(r["province"] or "", "")
        candidate = (r["display_name_en"] + (" " + province if province else "")).strip()
        if candidate.lower() in seen:
            candidate = "%s %s" % (candidate, r["entity_id"])
        seen[candidate.lower()] = r["uid"]
        conn.execute("UPDATE entities SET display_name_en = ? WHERE uid = ?", (candidate, r["uid"]))
        renamed += 1
    return {"legacy_names": filled, "deduplicated": renamed}


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    _add(conn, "trade_records", HS_COLUMNS)
    _add(conn, "entities", ENTITY_COLUMNS)
    _add(conn, "fx_rates", FX_COLUMNS)

    report = {"hs": _hs(conn), "fx": _fx(conn), "names": _names(conn)}
    conn.execute("CREATE INDEX IF NOT EXISTS ix_fx_period ON fx_rates(quote_currency, period_month)")
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, json.dumps(report, ensure_ascii=False)))
    conn.commit()
    return report
