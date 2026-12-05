"""GTI 5.0 / A1 — rebuild market import values on an independent demand model.

Before: import_value_usd(total) = vietnam_export / scenario_share  -> circular.
After : import_value_usd(total) = market_model.demand(market, hs6, month)
        vietnam origin = min(customs export, 45% of total)
        remaining budget split across the origins present in the row set,
        so that SUM(origins) == total exactly.

The customs value of the Vietnam origin is kept in `customs_vn_usd` so the
migration is re-runnable: once capped, the row's own value can no longer be
used as the input.
"""
from __future__ import annotations

import sqlite3

from gti import market_model

VERSION = "0024_market_demand_rebuild"
SCENARIO = "gti-4.8"
ADDED = ("demand_method", "vn_overflow_usd", "vn_origin_usd", "customs_vn_usd")


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)]


def _add_columns(conn: sqlite3.Connection) -> None:
    cols = _columns(conn, "market_import_stats")
    if "demand_method" not in cols:
        conn.execute("ALTER TABLE market_import_stats ADD COLUMN demand_method TEXT")
    if "vn_overflow_usd" not in cols:
        conn.execute("ALTER TABLE market_import_stats ADD COLUMN vn_overflow_usd REAL DEFAULT 0")
    if "vn_origin_usd" not in cols:
        conn.execute("ALTER TABLE market_import_stats ADD COLUMN vn_origin_usd REAL DEFAULT 0")
    if "customs_vn_usd" not in cols:
        conn.execute("ALTER TABLE market_import_stats ADD COLUMN customs_vn_usd REAL")


def _split(rest: float, others: list[str], weights: dict[str, float]) -> dict[str, float]:
    if rest <= 0 or not others:
        return {k: 0.0 for k in others}
    total_w = sum(weights.get(k, 0.0) for k in others) or float(len(others))
    out, remaining = {}, rest
    for i, k in enumerate(others):
        if i == len(others) - 1:
            out[k] = round(remaining, 2)
        else:
            part = round(rest * (weights.get(k, 1.0) or 1.0) / total_w, 2)
            out[k] = part
            remaining = round(remaining - part, 2)
    return out


def up(conn: sqlite3.Connection) -> dict:
    _add_columns(conn)
    conn.row_factory = sqlite3.Row

    rows = list(conn.execute(
        "SELECT rowid AS rid, market_country, hs6, period, origin_country, import_value_usd, "
        "customs_vn_usd FROM market_import_stats WHERE scenario_id=?", (SCENARIO,)))
    if not rows:
        return {"updated": 0, "combos": 0}

    combos: dict[tuple[str, str, str], list[sqlite3.Row]] = {}
    for r in rows:
        combos.setdefault((r["market_country"], r["hs6"], r["period"]), []).append(r)

    updated = 0
    overflow_combos = 0
    bad_sum = 0
    for (market, hs6, period), rs in combos.items():
        total = market_model.demand(market, hs6, period)
        vn_row = next((r for r in rs if r["origin_country"] == "VN"), None)
        customs = float((vn_row["customs_vn_usd"] if vn_row and vn_row["customs_vn_usd"] is not None
                         else (vn_row["import_value_usd"] if vn_row else 0.0)) or 0.0)
        vn, overflow = market_model.cap_vn(customs, total)
        if overflow > 0:
            overflow_combos += 1
        others = [r["origin_country"] for r in rs if r["origin_country"] != "VN"]
        weights = {}
        base_sum = sum((r["import_value_usd"] or 0.0) for r in rs if r["origin_country"] != "VN")
        for r in rs:
            if r["origin_country"] == "VN":
                continue
            weights[r["origin_country"]] = ((r["import_value_usd"] or 0.0) / base_sum) if base_sum else 1.0
        parts = _split(round(total - vn, 2), others, weights)
        assigned = round(vn + sum(parts.values()), 2)
        if abs(assigned - total) > 0.05:
            bad_sum += 1
        for r in rs:
            code = r["origin_country"]
            if code == "VN":
                conn.execute(
                    "UPDATE market_import_stats SET import_value_usd=?, vn_origin_usd=?, customs_vn_usd=?,"
                    " vn_overflow_usd=?, demand_method='modelled' WHERE rowid=?",
                    (vn, vn, customs, overflow, r["rid"]))
            else:
                conn.execute(
                    "UPDATE market_import_stats SET import_value_usd=?, demand_method='modelled' WHERE rowid=?",
                    (parts.get(code, 0.0), r["rid"]))
            updated += 1
    conn.commit()
    return {"updated": updated, "combos": len(combos), "overflow_combos": overflow_combos, "bad_sum": bad_sum}


def down(conn: sqlite3.Connection) -> None:
    conn.execute("UPDATE market_import_stats SET demand_method='legacy_customs_share' WHERE scenario_id=?", (SCENARIO,))
    conn.commit()
