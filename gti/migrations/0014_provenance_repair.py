"""Repair the provenance damage done by the first 0012 pass.

0012 originally
  * marked 2/4-digit codes ``source_verified`` merely because the country was
    not Vietnam,
  * moved every historical ``english_name`` into ``display_name_en``, labelled
    it ``transliterated`` and then cleared the original column,
  * derived monthly FX rates without excluding transit rows.

This migration restores a defensible state for an existing database and is
idempotent: running it twice produces the same rows.
"""

import calendar
import sqlite3
from datetime import date

VERSION = "0014_provenance_repair"

CORE_ENGLISH = {
    "CORE01": "Sao Mai Electronics JSC",
    "CORE02": "Viet Thanh Wood Furniture Co., Ltd",
    "CORE03": "Dak Lak Green Coffee JSC",
    "CORE04": "Ca Mau East Sea Seafood Co., Ltd",
    "CORE05": "Hung Yen Textile & Garment JSC",
    "CORE06": "Hai Phong Star Footwear Co., Ltd",
    "CORE07": "An Phat Precision Mechanics JSC",
    "CORE08": "Dong Thap Green Agri Co., Ltd",
}


def _month_end(month: str) -> str:
    y, m = (int(x) for x in month.split("-")[:2])
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def _hs(conn) -> dict:
    downgraded = conn.execute(
        """UPDATE trade_records
           SET hs_code_status = 'unknown',
               classification_method = CASE
                   WHEN LENGTH(COALESCE(hs_code, '')) = 2 THEN 'chapter_as_published'
                   ELSE 'heading_as_published' END,
               classification_confidence = NULL
           WHERE hs_code_status = 'source_verified'""").rowcount

    remark = 0
    for row in conn.execute(
            """SELECT rowid AS rid, country_code FROM trade_records
               WHERE LENGTH(COALESCE(hs_code, '')) >= 6
                 AND (hs_code_status IS NULL OR hs_code_status <> 'synthetic_inferred')""").fetchall():
        method = ("deterministic_allocation_from_chapter" if row["country_code"] == "VN"
                  else "deterministic_allocation_from_heading")
        conn.execute(
            """UPDATE trade_records
               SET hs_code_status = 'synthetic_inferred', classification_method = ?,
                   classification_confidence = 0.0
               WHERE rowid = ?""", (method, row["rid"]))
        remark += 1
    return {"downgraded_from_verified": downgraded, "relabelled_synthetic": remark}


def _names(conn) -> dict:
    restored = conn.execute(
        """UPDATE entities SET english_name = display_name_en
           WHERE (english_name IS NULL OR english_name = '')
             AND display_name_en IS NOT NULL AND display_name_en <> ''""").rowcount

    conn.execute(
        """UPDATE entities SET name_translation_status = 'legacy_unverified'
           WHERE name_translation_status IS NULL
              OR name_translation_status IN ('transliterated', 'unknown')""")

    curated = 0
    for entity_id, name in CORE_ENGLISH.items():
        cur = conn.execute(
            """UPDATE entities
               SET english_name = ?, display_name_en = ?, name_translation_status = 'demo_curated'
               WHERE entity_id = ?""", (name, name, entity_id))
        curated += cur.rowcount

    rows = conn.execute(
        """SELECT uid, entity_id, display_name_en, province, name_translation_status
           FROM entities WHERE display_name_en IS NOT NULL AND display_name_en <> ''""").fetchall()
    seen, renamed = {}, 0
    for r in rows:
        key = r["display_name_en"].strip().lower()
        if key not in seen:
            seen[key] = r["uid"]
            continue
        if r["name_translation_status"] in ("demo_curated", "source_declared"):
            continue
        from gti import data_tables
        province = data_tables.PROVINCE_EN.get(r["province"] or "", "")
        candidate = (r["display_name_en"] + (" " + province if province else "")).strip()
        if candidate.lower() in seen:
            candidate = "%s %s" % (candidate, r["entity_id"])
        seen[candidate.lower()] = r["uid"]
        conn.execute("UPDATE entities SET display_name_en = ? WHERE uid = ?", (candidate, r["uid"]))
        renamed += 1
    return {"restored": restored, "curated": curated, "deduplicated": renamed}


def _fx(conn) -> dict:
    conn.execute(
        "DELETE FROM fx_rates WHERE rate_method = 'implied_trade_record_rate'")

    rows = conn.execute(
        """SELECT currency, month, SUM(amount_usd) AS usd, SUM(amount_original) AS orig
           FROM trade_records
           WHERE country_code = 'CN'
             AND currency IN ('CNY', 'EUR', 'JPY', 'MYR')
             AND amount_usd > 0 AND amount_original > 0
             AND COALESCE(transit_flag, 0) = 0
             AND month IS NOT NULL
             AND lower(COALESCE(direction, '')) IN ('e', 'export', 'i', 'import')
           GROUP BY currency, month ORDER BY currency, month""").fetchall()

    monthly, upserted = {}, 0
    for r in rows:
        rate_usd = float(r["usd"]) / float(r["orig"])
        if rate_usd <= 0:
            continue
        monthly.setdefault(r["currency"], {})[r["month"]] = rate_usd
        as_of = _month_end(r["month"])
        conn.execute(
            """INSERT INTO fx_rates
                   (base_currency, quote_currency, rate, as_of, source, is_synthetic, source_id,
                    data_status, rate_source, rate_method, period_month)
               VALUES ('USD', ?, ?, ?, 'implied from CN trade records', 1, 'src_syn_cn',
                       'synthetic', 'synthetic_derived', 'implied_trade_record_rate', ?)
               ON CONFLICT(base_currency, quote_currency, as_of, source) DO UPDATE SET
                   rate = excluded.rate, rate_source = excluded.rate_source,
                   rate_method = excluded.rate_method, period_month = excluded.period_month""",
            (r["currency"], round(1 / rate_usd, 6), as_of, r["month"]))
        upserted += 1

    updated = 0
    for currency, by_month in monthly.items():
        for month, rate_usd in by_month.items():
            updated += conn.execute(
                """UPDATE trade_records SET fx_rate = ?, fx_as_of = ?,
                          fx_rate_source = 'implied_monthly'
                   WHERE country_code = 'CN' AND currency = ? AND month = ?
                     AND amount_usd > 0 AND amount_original > 0
                     AND COALESCE(transit_flag, 0) = 0
                     AND lower(COALESCE(direction, '')) IN ('e','export','i','import')""",
                (round(rate_usd, 8), _month_end(month), currency, month)).rowcount

    conn.execute("UPDATE trade_records SET fx_rate = 1.0, fx_rate_source = 'unit_currency' "
                 "WHERE currency = 'USD' AND country_code = 'CN'")
    return {"monthly_rows": upserted, "trade_rows_updated": updated}


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    report = {"hs": _hs(conn), "names": _names(conn), "fx": _fx(conn)}
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, str(report)))
    return report
