"""Final provenance semantics for the demo dataset.

* core demo company names are curated inside this project -> ``demo_curated``
  (they are neither self-declared by the company nor verified externally)
* the monthly FX derivation and the write-back now share exactly one set of
  validity rules; rows that did not take part keep an explicit status
* ``fx_rates.sample_count`` records how many trade rows backed each month
"""

import calendar
import sqlite3
from datetime import date

VERSION = "0015_provenance_semantics"

MIN_SAMPLES = 3
FX_CURRENCIES = ("CNY", "EUR", "JPY", "MYR")
DIRECTIONS = ("e", "export", "i", "import")

VALID_SQL = (
    "amount_usd > 0 AND amount_original > 0 "
    "AND COALESCE(transit_flag, 0) = 0 "
    "AND month IS NOT NULL "
    "AND lower(COALESCE(direction, '')) IN ('e', 'export', 'i', 'import')"
)

CORE_IDS = ("CORE01", "CORE02", "CORE03", "CORE04", "CORE05", "CORE06", "CORE07", "CORE08")


def _month_end(month: str) -> str:
    y, m = (int(x) for x in month.split("-")[:2])
    return date(y, m, calendar.monthrange(y, m)[1]).isoformat()


def _columns(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _names(conn) -> dict:
    """Curated demo names must not masquerade as a declared/verified source."""
    conn.execute(
        """UPDATE entities SET name_translation_status = 'demo_curated'
           WHERE entity_id IN (%s) AND name_translation_status IN
                 ('source_declared', 'source_verified', 'transliterated')"""
        % ",".join("?" * len(CORE_IDS)), CORE_IDS)
    # any legacy row that was wrongly upgraded is demoted, never the other way
    conn.execute(
        """UPDATE entities SET name_translation_status = 'legacy_unverified'
           WHERE name_translation_status IN ('source_declared', 'source_verified')
             AND entity_id NOT IN (%s)""" % ",".join("?" * len(CORE_IDS)), CORE_IDS)
    return {"demo_curated": conn.execute(
        "SELECT COUNT(*) FROM entities WHERE name_translation_status = 'demo_curated'"
    ).fetchone()[0]}


def _fx(conn) -> dict:
    if "sample_count" not in _columns(conn, "fx_rates"):
        conn.execute("ALTER TABLE fx_rates ADD COLUMN sample_count INTEGER")

    # rows that do not qualify are explicitly detached from the derivation
    conn.execute(
        """UPDATE trade_records
           SET fx_rate = NULL, fx_as_of = NULL, fx_rate_source = 'excluded_from_derivation'
           WHERE country_code = 'CN'
             AND currency IN ('CNY', 'EUR', 'JPY', 'MYR')
             AND NOT (%s)""" % VALID_SQL)

    rows = conn.execute(
        """SELECT currency, month, SUM(amount_usd) AS usd, SUM(amount_original) AS orig,
                  COUNT(*) AS n
           FROM trade_records
           WHERE country_code = 'CN' AND currency IN ('CNY', 'EUR', 'JPY', 'MYR')
             AND %s
           GROUP BY currency, month ORDER BY currency, month""" % VALID_SQL).fetchall()

    written, skipped, samples = 0, [], {}
    for r in rows:
        if int(r["n"]) < MIN_SAMPLES:
            skipped.append("%s %s (%d rows)" % (r["currency"], r["month"], r["n"]))
            continue
        rate_usd = float(r["usd"]) / float(r["orig"])
        if rate_usd <= 0:
            skipped.append("%s %s (non-positive)" % (r["currency"], r["month"]))
            continue
        samples[(r["currency"], r["month"])] = int(r["n"])
        as_of = _month_end(r["month"])
        conn.execute(
            """INSERT INTO fx_rates
                   (base_currency, quote_currency, rate, as_of, source, is_synthetic, source_id,
                    data_status, rate_source, rate_method, period_month, sample_count)
               VALUES ('USD', ?, ?, ?, 'implied from CN trade records', 1, 'src_syn_cn',
                       'synthetic', 'synthetic_derived', 'implied_trade_record_rate', ?, ?)
               ON CONFLICT(base_currency, quote_currency, as_of, source) DO UPDATE SET
                   rate = excluded.rate, rate_source = excluded.rate_source,
                   rate_method = excluded.rate_method, period_month = excluded.period_month,
                   sample_count = excluded.sample_count""",
            (r["currency"], round(1 / rate_usd, 6), as_of, r["month"], int(r["n"])))
        written += 1

    updated = 0
    for (currency, month), _n in samples.items():
        row = conn.execute(
            """SELECT rate FROM fx_rates
               WHERE base_currency = 'USD' AND quote_currency = ?
                 AND period_month = ? AND rate_method = 'implied_trade_record_rate'
               LIMIT 1""", (currency, month)).fetchone()
        if row is None:
            continue
        updated += conn.execute(
            """UPDATE trade_records
               SET fx_rate = ?, fx_as_of = ?, fx_rate_source = 'implied_monthly'
               WHERE country_code = 'CN' AND currency = ? AND month = ?
                 AND %s""" % VALID_SQL,
            (round(1.0 / float(row["rate"]), 8), _month_end(month), currency, month)).rowcount

    conn.execute("UPDATE trade_records SET fx_rate = 1.0, fx_rate_source = 'unit_currency' "
                 "WHERE currency = 'USD' AND country_code = 'CN'")
    return {"monthly_rows": written, "trade_rows_updated": updated,
            "min_samples": MIN_SAMPLES, "skipped": skipped}


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    report = {"names": _names(conn), "fx": _fx(conn)}
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, str(report)))
    return report
