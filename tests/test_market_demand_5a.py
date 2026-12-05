"""GTI 5.0 / A1 — market demand model must not depend on Vietnam's exports."""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gti import market_model  # noqa: E402


def _load_migration():
    import importlib.util
    path = ROOT / "gti" / "migrations" / "0024_market_demand_rebuild.py"
    spec = importlib.util.spec_from_file_location("mig0024", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

DB = ROOT / "demo.db"
SCENARIO = "gti-4.8"


@pytest.fixture(scope="module")
def con():
    assert DB.exists(), "demo.db missing"
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def _combos(con):
    return list(con.execute(
        "SELECT market_country m, hs6, period p, SUM(import_value_usd) tot,"
        " SUM(CASE WHEN origin_country='VN' THEN import_value_usd ELSE 0 END) vn"
        " FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3", (SCENARIO,)))


def test_totals_match_model(con):
    rows = _combos(con)
    assert len(rows) > 4000
    bad = [r for r in rows if abs(market_model.demand(r["m"], r["hs6"], r["p"]) - r["tot"]) > 0.05]
    assert not bad, f"{len(bad)} combos deviate from the demand model"


def test_origin_sum_equals_total(con):
    rows = _combos(con)
    for r in rows:
        n = con.execute(
            "SELECT COUNT(*), MIN(import_value_usd), SUM(import_value_usd) FROM market_import_stats"
            " WHERE scenario_id=? AND market_country=? AND hs6=? AND period=?",
            (SCENARIO, r["m"], r["hs6"], r["p"])).fetchone()
        assert n[0] >= 2, "a market needs at least Vietnam plus one competitor"
        assert n[1] >= 0, "negative origin value"
        assert abs(n[2] - market_model.demand(r["m"], r["hs6"], r["p"])) < 0.05


def test_vn_share_capped(con):
    rows = _combos(con)
    shares = [r["vn"] / r["tot"] for r in rows if r["tot"] > 0]
    assert shares, "no data"
    assert max(shares) <= 0.4502, f"max share {max(shares):.6f}"
    assert sum(1 for s in shares if s > 0.4501) == 0


def test_demand_is_positive(con):
    rows = _combos(con)
    assert all(r["tot"] > 0 for r in rows)


def test_demand_ignores_vn_exports(tmp_path):
    """Changing the Vietnam origin must not move the market total."""
    src = DB
    dst = tmp_path / "a1.db"
    shutil.copyfile(src, dst)
    c = sqlite3.connect(str(dst))
    c.row_factory = sqlite3.Row
    row = c.execute(
        "SELECT rowid, market_country, hs6, period, customs_vn_usd, import_value_usd"
        " FROM market_import_stats WHERE scenario_id=? AND origin_country='VN' AND import_value_usd>1000 LIMIT 1",
        (SCENARIO,)).fetchone()
    assert row is not None
    key = (row["market_country"], row["hs6"], row["period"])
    before = c.execute(
        "SELECT SUM(import_value_usd) FROM market_import_stats WHERE scenario_id=? AND market_country=? AND hs6=? AND period=?",
        (SCENARIO, *key)).fetchone()[0]
    # push the customs value up by 10x, re-run the migration
    c.execute("UPDATE market_import_stats SET customs_vn_usd=customs_vn_usd*10 WHERE rowid=?", (row["rowid"],))
    c.commit()
    mig = _load_migration()
    mig.up(c)
    after = c.execute(
        "SELECT SUM(import_value_usd) FROM market_import_stats WHERE scenario_id=? AND market_country=? AND hs6=? AND period=?",
        (SCENARIO, *key)).fetchone()[0]
    assert abs(after - before) < 0.05, f"total moved with VN exports: {before} -> {after}"
    vn = c.execute(
        "SELECT import_value_usd FROM market_import_stats WHERE scenario_id=? AND market_country=? AND hs6=? AND period=? AND origin_country='VN'",
        (SCENARIO, *key)).fetchone()[0]
    assert vn <= 0.4501 * after + 0.05
    c.close()


def test_migration_is_idempotent(tmp_path):
    dst = tmp_path / "a1b.db"
    shutil.copyfile(DB, dst)
    c = sqlite3.connect(str(dst))
    mig = _load_migration()
    first = c.execute("SELECT SUM(import_value_usd), COUNT(*) FROM market_import_stats WHERE scenario_id=?", (SCENARIO,)).fetchone()
    mig.up(c)
    second = c.execute("SELECT SUM(import_value_usd), COUNT(*) FROM market_import_stats WHERE scenario_id=?", (SCENARIO,)).fetchone()
    assert abs(first[0] - second[0]) < 0.5 and first[1] == second[1]
    c.close()


def test_demand_method_present(con):
    n = con.execute(
        "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=? AND (demand_method IS NULL OR demand_method!='modelled')",
        (SCENARIO,)).fetchone()[0]
    assert n == 0


def test_overflow_recorded(con):
    rows = con.execute(
        "SELECT customs_vn_usd, import_value_usd, vn_overflow_usd FROM market_import_stats"
        " WHERE scenario_id=? AND vn_overflow_usd>0", (SCENARIO,)).fetchall()
    assert rows, "expected at least one capped origin"
    for r in rows:
        assert abs(r["customs_vn_usd"] - r["import_value_usd"] - r["vn_overflow_usd"]) < 0.05


def test_seasonality_and_trend_bounded():
    vals = [market_model.season("2024-%02d" % m, "US") for m in range(1, 13)]
    assert 0.85 <= min(vals) <= 1.15 and 0.85 <= max(vals) <= 1.15
    assert market_model.trend("2025-12", "IN") > market_model.trend("2024-01", "IN")


def test_products_differ():
    a = market_model.demand("US", "854442", "2025-06")
    b = market_model.demand("US", "090111", "2025-06")
    assert abs(a - b) > 1.0, "product weight has no effect"


def test_consistency_flags_capped_market(con):
    """The consistency payload must expose model vs declared, never a single number."""
    from gti import consistency
    eid = con.execute("SELECT entity_id FROM entities WHERE uid='vn-core-01'").fetchone()[0]
    rep = consistency.check(con, eid, ["US", "DE"])
    assert rep["status"] == "ok"
    codes = [c["code"] for c in rep["checks"]]
    assert "hs_all_synthetic" in codes
    rows = [c for c in rep["checks"] if c["code"] == "market_origin_vs_declared"]
    assert rows, "expected market checks"
    for c in rows:
        assert c["market_origin_usd"] <= c["declared_customs_usd"] + 0.05
        assert 0 <= c["capped_pct"] <= 100


def test_consistency_empty_entity(con):
    from gti import consistency
    eid = con.execute("SELECT entity_id FROM entities WHERE uid='vn-core-08'").fetchone()[0]
    rep = consistency.check(con, eid, ["US"])
    assert rep["status"] == "ok"
    assert all(c.get("severity") in ("info", "warning") for c in rep["checks"])
