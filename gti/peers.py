"""One definition of "peer" for the whole product.

Relations and the opportunity engine used to compute peers slightly differently
(different industry aliases, one included transit rows, one did not, one counted
through a LIMIT). Every number shown to a user must come from this module.

Rule used everywhere:
  same reporting country + same industry (aliases merged)
  + company type only, self excluded
  + export rows above zero, transit rows excluded
  + a trailing window (default 18 months, same as the opportunity engine)
"""
from __future__ import annotations

import sqlite3

INDUSTRY_ALIAS = {
    "Nội thất": "Gỗ và nội thất",
    "May mặc": "Dệt may",
    "Nông sản": "Gạo",
}

DEFAULT_WINDOW = 18


def _shift(month: str, months: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + months
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def latest_month(conn: sqlite3.Connection, country: str = "VN") -> str:
    """Latest month that carries a *valid* export row.

    Invalid rows (zero/negative amount, transit) must not push the 18-month
    window forward, otherwise a country with one bad row would shift every peer
    statistic by a month or two.
    """
    row = conn.execute(
        """SELECT MAX(month) FROM trade_records
           WHERE country_code = ? AND amount_usd > 0 AND transit_flag = 0
             AND lower(direction) IN ('e','export')""",
        (country,),
    ).fetchone()
    return row[0] or "2025-12"


def industry_keys(industry: str) -> tuple[str, str]:
    return industry, INDUSTRY_ALIAS.get(industry, industry)


def peer_count(
    conn: sqlite3.Connection,
    country: str,
    industry: str,
    exclude_eid: str,
    months: int = DEFAULT_WINDOW,
) -> int:
    """How many companies in the same industry exported in the window."""
    a, b = industry_keys(industry)
    since = _shift(latest_month(conn, country), -(months - 1))
    row = conn.execute(
        """SELECT COUNT(DISTINCT e.entity_id) FROM entities e
           WHERE e.country_code = ? AND e.industry IN (?, ?) AND e.entity_id <> ?
             AND COALESCE(e.entity_type, '') = 'company'
             AND EXISTS (SELECT 1 FROM trade_records t
                         WHERE t.entity_id = e.entity_id AND t.month >= ?
                           AND lower(t.direction) IN ('e', 'export')
                           AND t.amount_usd > 0 AND t.transit_flag = 0)""",
        (country, a, b, exclude_eid, since),
    ).fetchone()
    return int(row[0] or 0)


def market_stats(
    conn: sqlite3.Connection,
    country: str,
    industry: str,
    exclude_eid: str,
    months: int = DEFAULT_WINDOW,
    limit: int | None = None,
) -> list[sqlite3.Row]:
    """Peer export value per partner country in the window."""
    a, b = industry_keys(industry)
    since = _shift(latest_month(conn, country), -(months - 1))
    sql = """SELECT t.partner_country AS market,
                    COUNT(DISTINCT t.entity_id) AS entities,
                    SUM(t.amount_usd) AS usd
             FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
             WHERE e.country_code = ? AND e.industry IN (?, ?) AND e.entity_id <> ?
               AND COALESCE(e.entity_type, '') = 'company'
               AND t.month >= ? AND lower(t.direction) IN ('e', 'export')
               AND t.amount_usd > 0 AND t.transit_flag = 0
             GROUP BY t.partner_country
             ORDER BY usd DESC"""
    params = (country, a, b, exclude_eid, since)
    if limit:
        sql += " LIMIT ?"
        params += (limit,)
    return conn.execute(sql, params).fetchall()
