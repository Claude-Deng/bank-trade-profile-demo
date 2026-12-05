"""4.3.3 data-integrity regressions — every assertion recomputes from the database."""

import os
import shutil
import sqlite3
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DB = os.path.join(ROOT, "demo.db")
MIG = os.path.join(ROOT, "gti", "migrations", "0016_data_integrity.py")
VALID = (
    "amount_usd > 0 AND amount_original > 0 AND COALESCE(transit_flag, 0) = 0 "
    "AND month IS NOT NULL AND lower(COALESCE(direction, '')) IN ('e','export','i','import')"
)


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


@pytest.fixture()
def tmpdb(tmp_path):
    dst = tmp_path / "copy.db"
    shutil.copyfile(DB, dst)
    c = sqlite3.connect(str(dst))
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def _migration():
    import importlib.util

    spec = importlib.util.spec_from_file_location("mig0016", MIG)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- P0-1 names
def test_no_entity_without_name_status(tmpdb):
    n = tmpdb.execute(
        "SELECT COUNT(*) FROM entities WHERE name_translation_status IS NULL "
        "OR TRIM(name_translation_status) = ''").fetchone()[0]
    assert n == 0


def test_demo_curated_is_exactly_the_eight_demo_companies(tmpdb):
    rows = tmpdb.execute(
        "SELECT entity_id FROM entities WHERE name_translation_status = 'demo_curated' "
        "ORDER BY entity_id").fetchall()
    assert [r["entity_id"] for r in rows] == [f"CORE0{i}" for i in range(1, 9)]


def test_migration_does_not_demote_curated_names(tmpdb):
    mod = _migration()
    before = dict(tmpdb.execute(
        "SELECT name_translation_status, COUNT(*) FROM entities GROUP BY 1").fetchall())
    mod.up(tmpdb)
    after = dict(tmpdb.execute(
        "SELECT name_translation_status, COUNT(*) FROM entities GROUP BY 1").fetchall())
    assert after.get("demo_curated") == before.get("demo_curated") == 8


# ---------------------------------------------------------------- P0-2 fx
def test_implied_rates_match_recomputation(tmpdb):
    months = tmpdb.execute(
        "SELECT base_currency, period_month, rate, sample_count FROM fx_rates "
        "WHERE rate_method = 'implied_trade_record_rate'").fetchall()
    assert len(months) >= 60
    for m in months:
        agg = tmpdb.execute(
            "SELECT SUM(amount_usd) usd, SUM(amount_original) orig, COUNT(*) n "
            "FROM trade_records WHERE country_code='CN' AND currency=? AND month=? AND "
            + VALID, (m["base_currency"], m["period_month"])).fetchone()
        assert agg["n"] == m["sample_count"]
        assert agg["n"] >= 3
        assert abs(float(agg["usd"]) / float(agg["orig"]) - float(m["rate"])) < 1e-9


def test_no_implied_rate_below_min_samples(tmpdb):
    bad = tmpdb.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE rate_method='implied_trade_record_rate' "
        "AND (sample_count IS NULL OR sample_count < 3)").fetchone()[0]
    assert bad == 0


def test_trade_rows_only_point_at_published_implied_rates(tmpdb):
    pub = {(r["base_currency"], r["period_month"]) for r in tmpdb.execute(
        "SELECT base_currency, period_month FROM fx_rates "
        "WHERE rate_method='implied_trade_record_rate'")}
    rows = tmpdb.execute(
        "SELECT currency, month FROM trade_records WHERE fx_rate_source='implied_monthly'").fetchall()
    assert rows
    assert all((r["currency"], r["month"]) in pub for r in rows)


def test_excluded_rows_carry_no_rate(tmpdb):
    n = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records WHERE fx_rate_source='excluded_from_derivation' "
        "AND (fx_rate IS NOT NULL OR fx_as_of IS NOT NULL)").fetchone()[0]
    assert n == 0


def test_stale_implied_rows_are_deleted(tmpdb):
    """A rate for a month whose rows no longer qualify must be removed, not kept."""
    mod = _migration()
    tmpdb.execute(
        "INSERT INTO fx_rates (base_currency, quote_currency, rate, as_of, source, "
        "is_synthetic, source_id, data_status, rate_source, rate_method, period_month, sample_count) "
        "VALUES ('CNY','USD',0.14,'2019-01-31','derived from demo rows',1,'src_syn_fx',"
        "'synthetic','synthetic_derived','implied_trade_record_rate','2019-01',99)")
    stale = tmpdb.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE period_month='2019-01' "
        "AND rate_method='implied_trade_record_rate'").fetchone()[0]
    assert stale == 1
    stats = mod.up(tmpdb)
    left = tmpdb.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE period_month='2019-01' "
        "AND rate_method='implied_trade_record_rate'").fetchone()[0]
    assert left == 0
    assert stats["fx"]["deleted_stale"] >= 1


def test_rerun_is_idempotent(tmpdb):
    mod = _migration()
    mod.up(tmpdb)
    a = (tmpdb.execute("SELECT COUNT(*) FROM fx_rates").fetchone()[0],
         tmpdb.execute("SELECT COUNT(*) FROM trade_records WHERE fx_rate_source='implied_monthly'").fetchone()[0],
         tmpdb.execute("SELECT COUNT(*) FROM v_market_chapter").fetchone()[0])
    mod.up(tmpdb)
    b = (tmpdb.execute("SELECT COUNT(*) FROM fx_rates").fetchone()[0],
         tmpdb.execute("SELECT COUNT(*) FROM trade_records WHERE fx_rate_source='implied_monthly'").fetchone()[0],
         tmpdb.execute("SELECT COUNT(*) FROM v_market_chapter").fetchone()[0])
    assert a == b


# ---------------------------------------------------------------- P0-3 hs
def test_provenance_separates_the_four_rates():
    from gti import relations

    c = conn()
    p = relations.provenance(c, "vn-core-01")
    for key in ("hs_field_coverage_pct", "hs_granularity_coverage_pct",
                "hs_source_traceable_pct", "hs_verified_pct_of_coded"):
        assert key in p
    assert p["hs_field_coverage_pct"] == 100.0
    assert p["hs_six_digit_share_pct"] == 100.0
    assert p["hs_verified_rows"] == 0
    assert p["hs_verified_pct_of_coded"] == 0.0
    assert p["hs_granularity_key"] == "simulated"
    c.close()


def test_simulated_six_digit_is_not_reported_as_verified():
    from gti import relations

    c = conn()
    for uid in ("vn-core-01", "vn-core-04", "vn-core-07"):
        p = relations.provenance(c, uid)
        assert p["hs_granularity_key"] != "verified"
        assert "verified" not in p["hs_granularity"]
    c.close()


# ---------------------------------------------------------------- P0-4 view
def test_market_chapter_counts_exporters_only(tmp_path):
    db = tmp_path / "mini.db"
    c = sqlite3.connect(str(db))
    c.execute("""CREATE TABLE trade_records (entity_id TEXT, country_code TEXT,
                 partner_country TEXT, hs_chapter TEXT, direction TEXT,
                 amount_usd REAL, transit_flag INTEGER, month TEXT)""")
    c.executemany(
        "INSERT INTO trade_records VALUES (?,?,?,?,?,?,?,?)",
        [("EXP1", "VN", "US", "84", "export", 100.0, 0, "2025-01"),
         ("EXP2", "VN", "US", "84", "export", 50.0, 0, "2025-01"),
         ("IMP1", "VN", "US", "84", "import", 999.0, 0, "2025-01"),
         ("EXP1", "VN", "US", "84", "export", 10.0, 0, "2025-02")])
    c.commit()
    mod = _migration()
    mod._market_chapter(c)
    row = c.execute("SELECT export_usd, entities FROM v_market_chapter "
                    "WHERE market='US' AND chapter='84'").fetchone()
    assert row[1] == 2, "import-only company must not be counted as an exporter"
    assert row[0] == 160.0
    c.close()


# ---------------------------------------------------------------- P1-1 B/L
def test_bl_never_exceeds_customs_per_market_month():
    c = conn()
    bad = c.execute(
        """
        SELECT COUNT(*) FROM (
          SELECT entity_id, origin_country, substr(declaration_date,1,7) m,
                 SUM(amount_usd) bl FROM bl_records GROUP BY 1,2,3) x
        JOIN (SELECT entity_id, partner_country, month, SUM(amount_usd) cu
              FROM trade_records WHERE lower(direction) IN ('e','export')
                AND amount_usd > 0 AND transit_flag = 0 GROUP BY 1,2,3) t
          ON t.entity_id=x.entity_id AND t.partner_country=x.origin_country AND t.month=x.m
        WHERE x.bl > t.cu * 1.0001""").fetchone()[0]
    assert bad == 0
    c.close()


# ---------------------------------------------------------------- P1-2 script
def test_run_tests_script_has_no_absolute_path_and_propagates_failure():
    path = os.path.join(ROOT, "scripts", "run_tests.ps1")
    text = open(path, encoding="utf-8").read()
    assert "D:\\harnessspaces" not in text
    assert "$PSScriptRoot" in text
    assert "LASTEXITCODE" in text
    assert "exit 1" in text
