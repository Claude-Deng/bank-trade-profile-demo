"""4.3.3 data integrity fixes.

P0-1  name provenance is only filled in when it is missing; existing valid
      statuses are never downgraded just because the entity is not a demo one.
P0-2  implied monthly FX rows are reconciled: months that no longer qualify are
      removed from ``fx_rates`` (scoped strictly to rows this pipeline owns) and
      their trade rows are detached from the derivation.
P0-4  ``v_market_chapter`` counts only exporting companies.
P1-1  B/L amounts are scaled down where a market-month total exceeded the
      matching customs export value (invariant repair, not a statistic edit).
"""

import calendar
import sqlite3

VERSION = "0016_data_integrity"

CURRENCIES = ("CNY", "EUR", "JPY", "MYR")
MIN_SAMPLES = 3
VALID = (
    "amount_usd > 0 AND amount_original > 0 AND COALESCE(transit_flag, 0) = 0 "
    "AND month IS NOT NULL AND lower(COALESCE(direction, '')) IN ('e','export','i','import')"
)

MARKET_CHAPTER = """
    CREATE VIEW v_market_chapter AS
    SELECT country_code,
           partner_country AS market,
           hs_chapter AS chapter,
           SUM(amount_usd) AS export_usd,
           COUNT(DISTINCT entity_id) AS entities
    FROM trade_records
    WHERE amount_usd > 0
      AND transit_flag = 0
      AND lower(direction) IN ('e','export')
    GROUP BY country_code, partner_country, hs_chapter
"""


def _month_end(month):
    y, m = int(month[:4]), int(month[5:7])
    return "%04d-%02d-%02d" % (y, m, calendar.monthrange(y, m)[1])


def _columns(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _names(conn):
    """Fill missing status only; never demote a status that is already recorded."""
    conn.execute(
        "UPDATE entities SET name_translation_status = 'legacy_unverified' "
        "WHERE name_translation_status IS NULL OR TRIM(name_translation_status) = ''"
    )
    conn.execute(
        "UPDATE entities SET name_translation_status = 'demo_curated' "
        "WHERE entity_id LIKE 'CORE%' AND name_translation_status IN "
        "('legacy_unverified', 'transliterated', 'source_declared', 'source_verified')"
    )
    dist = dict(conn.execute(
        "SELECT COALESCE(name_translation_status,'(null)'), COUNT(*) FROM entities "
        "GROUP BY 1 ORDER BY 2 DESC").fetchall())
    return {"distribution": dist}


def _fx(conn):
    cols = _columns(conn, "fx_rates")
    if "sample_count" not in cols:
        conn.execute("ALTER TABLE fx_rates ADD COLUMN sample_count INTEGER")

    rows = conn.execute(
        "SELECT currency, month, SUM(amount_usd) AS usd, SUM(amount_original) AS orig, "
        "COUNT(*) AS n FROM trade_records "
        "WHERE country_code = 'CN' AND currency IN (%s) AND %s "
        "GROUP BY currency, month" % (",".join("?" * len(CURRENCIES)), VALID),
        CURRENCIES).fetchall()

    rates, small = {}, []
    for r in rows:
        if int(r["n"]) < MIN_SAMPLES:
            small.append((r["currency"], r["month"]))
            continue
        if float(r["orig"]) <= 0:
            small.append((r["currency"], r["month"]))
            continue
        rates[(r["currency"], r["month"])] = (
            float(r["usd"]) / float(r["orig"]), _month_end(r["month"]), int(r["n"]))

    owned = "rate_source = 'synthetic_derived' AND rate_method = 'implied_trade_record_rate'"
    stale = [
        (b, p) for b, p in conn.execute(
            "SELECT base_currency, period_month FROM fx_rates WHERE " + owned).fetchall()
        if (b, p) not in rates
    ]
    for b, p in stale:
        conn.execute(
            "DELETE FROM fx_rates WHERE " + owned +
            " AND base_currency = ? AND period_month = ?", (b, p))

    # own the whole implied series: clear it first so re-runs cannot duplicate rows
    conn.execute("DELETE FROM fx_rates WHERE " + owned)

    for (cur, month), (rate, as_of, n) in rates.items():
        conn.execute(
            "INSERT INTO fx_rates (base_currency, quote_currency, rate, as_of, source, "
            "is_synthetic, source_id, data_status, rate_source, rate_method, period_month, sample_count) "
            "VALUES (?, 'USD', ?, ?, 'derived from demo rows', 1, 'src_syn_fx', 'synthetic', "
            "'synthetic_derived', 'implied_trade_record_rate', ?, ?) "
            "ON CONFLICT(base_currency, quote_currency, as_of, source) DO UPDATE SET "
            "rate = excluded.rate, period_month = excluded.period_month, "
            "rate_source = excluded.rate_source, rate_method = excluded.rate_method, "
            "sample_count = excluded.sample_count",
            (cur, rate, as_of, month, n))

    qual = " OR ".join(["(currency = ? AND month = ?)"] * len(rates)) or "0"
    params = [v for pair in rates for v in pair]
    conn.execute(
        "UPDATE trade_records SET fx_rate = NULL, fx_as_of = NULL, "
        "fx_rate_source = 'excluded_from_derivation' "
        "WHERE country_code = 'CN' AND currency IN (%s) AND NOT (%s)"
        % (",".join("?" * len(CURRENCIES)), qual), list(CURRENCIES) + params)
    conn.execute(
        "UPDATE trade_records SET fx_rate = NULL, fx_as_of = NULL, "
        "fx_rate_source = 'excluded_from_derivation' "
        "WHERE country_code = 'CN' AND currency IN (%s) AND month IS NULL"
        % ",".join("?" * len(CURRENCIES)), CURRENCIES)
    for (cur, month), (rate, as_of, _n) in rates.items():
        conn.execute(
            "UPDATE trade_records SET fx_rate = ?, fx_as_of = ?, "
            "fx_rate_source = 'implied_monthly' "
            "WHERE country_code = 'CN' AND currency = ? AND month = ? AND " + VALID,
            (rate, as_of, cur, month))
    return {"rate_rows": len(rates), "deleted_stale": len(stale),
            "skipped_months": len(small)}


def _market_chapter(conn):
    conn.execute("DROP VIEW IF EXISTS v_market_chapter")
    conn.execute(MARKET_CHAPTER)
    return {"view": "v_market_chapter"}


def _bl_cap(conn):
    """Enforce: per (entity, market, month) B/L value <= customs export value."""
    bad = conn.execute(
        """
        SELECT b.entity_id, b.market, b.month, SUM(b.amount_usd) AS bl, t.customs
        FROM (SELECT entity_id, origin_country AS market, substr(declaration_date,1,7) AS month,
                     amount_usd FROM bl_records) b
        JOIN (SELECT entity_id, partner_country, month, SUM(amount_usd) AS customs
              FROM trade_records WHERE lower(direction) IN ('e','export')
                AND amount_usd > 0 AND transit_flag = 0
              GROUP BY entity_id, partner_country, month) t
          ON t.entity_id = b.entity_id AND t.partner_country = b.market AND t.month = b.month
        GROUP BY b.entity_id, b.market, b.month
        HAVING SUM(b.amount_usd) > t.customs * 1.0001
        """).fetchall()

    fixed = 0
    for row in bad:
        factor = float(row["customs"]) / float(row["bl"])
        conn.execute(
            "UPDATE bl_records SET amount_usd = ROUND(amount_usd * ?, 2) "
            "WHERE entity_id = ? AND origin_country = ? "
            "AND substr(declaration_date,1,7) = ?",
            (factor, row["entity_id"], row["market"], row["month"]))
        fixed += 1
    return {"groups_scaled": fixed, "groups_checked": len(bad)}


def up(conn):
    stats = {"names": _names(conn), "fx": _fx(conn), "view": _market_chapter(conn),
             "bl": _bl_cap(conn)}
    return stats


def down(conn):
    conn.execute("DROP VIEW IF EXISTS v_market_chapter")
