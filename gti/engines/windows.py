"""One analysis window for every module (4.8-B.1, Phase 1).

Nothing downstream may recompute a window.  `build()` calls `resolve()` once and
passes the object around; each source reports its own coverage so a thin source
cannot silently shorten the others.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Optional

SUPPORTED_MONTHS = (6, 12, 18, 24)
DEFAULT_MONTHS = 18


def shift(month: str, back: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + back
    return "%04d-%02d" % (idx // 12, idx % 12 + 1)


def _max_month(conn, sql: str, params=()) -> Optional[str]:
    cur = conn.execute(sql, params)
    row = cur.fetchone()
    if row is None:
        return None
    value = row[0]
    return value if value else None


def _count_months(conn, table: str, col: str, start: str, end: str, where: str = "", params=()) -> int:
    sql = "SELECT COUNT(DISTINCT %s) FROM %s WHERE %s BETWEEN ? AND ?" % (col, table, col)
    if where:
        sql += " AND " + where
    row = conn.execute(sql, (start, end) + tuple(params)).fetchone()
    return int(row[0] or 0) if row else 0


@dataclass
class AnalysisWindow:
    reporting_country: str
    months: int
    start_month: str
    end_month: str
    company_latest_month: Optional[str]
    peer_latest_month: Optional[str]
    market_latest_month: Optional[str]
    buyer_latest_month: Optional[str]
    sources: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    window_status: str = "available"

    def covers(self, month: Optional[str]) -> bool:
        return bool(month) and self.start_month <= month <= self.end_month

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def resolve(conn, entity_id: str, reporting_country: str, months: int = DEFAULT_MONTHS) -> AnalysisWindow:
    if months not in SUPPORTED_MONTHS:
        raise ValueError("unsupported window: %s" % months)

    company_latest = _max_month(
        conn,
        "SELECT MAX(month) FROM trade_records WHERE entity_id=? AND month IS NOT NULL",
        (entity_id,),
    )
    peer_latest = _max_month(
        conn,
        "SELECT MAX(month) FROM trade_records WHERE country_code=? AND month IS NOT NULL "
        "AND lower(COALESCE(direction,'')) IN ('e','export')",
        (reporting_country,),
    )
    market_latest = _max_month(
        conn,
        "SELECT MAX(period) FROM market_import_stats WHERE scenario_id='gti-4.8'",
    )
    buyer_latest = _max_month(
        conn,
        "SELECT MAX(period) FROM buyer_purchases WHERE scenario_id='gti-4.8'",
    )
    anchor = company_latest or peer_latest or market_latest or "2025-12"
    start = shift(anchor, -(months - 1))

    def src(name: str, latest: Optional[str], count: int) -> Dict[str, Any]:
        available = bool(latest) and count > 0
        return {
            "available": available,
            "latest_month": latest,
            "coverage_months": count,
            "coverage_ratio": round(min(1.0, count / float(months)), 2),
            "status": "available" if available else "missing",
        }

    sources = {
        "company_trade": src(
            "company_trade",
            company_latest,
            _count_months(
                conn, "trade_records", "month", start, anchor,
                "entity_id=? AND amount_usd>0 AND COALESCE(transit_flag,0)=0", (entity_id,),
            ),
        ),
        "peer_trade": src(
            "peer_trade",
            peer_latest,
            _count_months(
                conn, "trade_records", "month", start, anchor,
                "country_code=? AND amount_usd>0 AND COALESCE(transit_flag,0)=0", (reporting_country,),
            ),
        ),
        "market_demand": src(
            "market_demand",
            market_latest,
            _count_months(conn, "market_import_stats", "period", start, anchor,
                          "scenario_id='gti-4.8'"),
        ),
        "buyer_purchases": src(
            "buyer_purchases",
            buyer_latest,
            _count_months(conn, "buyer_purchases", "period", start, anchor,
                          "scenario_id='gti-4.8'"),
        ),
    }

    return AnalysisWindow(
        reporting_country=reporting_country,
        months=months,
        start_month=start,
        end_month=anchor,
        company_latest_month=company_latest,
        peer_latest_month=peer_latest,
        market_latest_month=market_latest,
        buyer_latest_month=buyer_latest,
        sources=sources,
        window_status="available" if sources["company_trade"]["available"] else "partial",
    )
