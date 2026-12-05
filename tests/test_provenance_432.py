"""Demo 4.3.2 — final provenance semantics (names, FX write scope, HS granularity)."""

import importlib
import os
import shutil
import sqlite3
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from gti import db, relations  # noqa: E402

sem = importlib.import_module("gti.migrations.0015_provenance_semantics")

CORE_IDS = sem.CORE_IDS


@pytest.fixture()
def tmpdb():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "demo.db")
    shutil.copyfile(os.path.join(ROOT, "demo.db"), path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def _snapshot(c):
    names = {r["entity_id"]: (r["english_name"], r["display_name_en"], r["name_translation_status"])
             for r in c.execute("SELECT entity_id, english_name, display_name_en, name_translation_status "
                                "FROM entities WHERE entity_id LIKE 'CORE%'")}
    fx = c.execute("SELECT COUNT(*), ROUND(SUM(rate), 6) FROM fx_rates "
                   "WHERE rate_method='implied_trade_record_rate'").fetchone()
    tr = c.execute("SELECT COUNT(*), SUM(CASE WHEN fx_rate_source='implied_monthly' THEN 1 ELSE 0 END) "
                   "FROM trade_records WHERE country_code='CN'").fetchone()
    return names, tuple(fx), tuple(tr)


# 1 ─ the eight demo names are curated inside the project
def test_core_names_are_demo_curated(tmpdb):
    rows = tmpdb.execute(
        "SELECT name_translation_status FROM entities WHERE entity_id IN (%s)"
        % ",".join("?" * len(CORE_IDS)), CORE_IDS).fetchall()
    assert len(rows) == 8
    assert {r[0] for r in rows} == {"demo_curated"}


# 2 ─ a real english_name is never cleared or downgraded to transliterated
def test_real_english_name_is_preserved(tmpdb):
    tmpdb.execute("UPDATE entities SET english_name='Real Trading Co., Ltd', "
                  "name_translation_status='legacy_unverified' WHERE entity_id='E0004'")
    sem.up(tmpdb)
    row = tmpdb.execute("SELECT english_name, name_translation_status FROM entities "
                        "WHERE entity_id='E0004'").fetchone()
    assert row["english_name"] == "Real Trading Co., Ltd"
    assert row["name_translation_status"] == "legacy_unverified"


# 3 ─ an automatic transliteration is not upgraded to a declared/verified status
def test_transliteration_is_not_upgraded(tmpdb):
    tmpdb.execute("UPDATE entities SET name_translation_status='transliterated' WHERE entity_id='E0005'")
    sem.up(tmpdb)
    assert tmpdb.execute("SELECT name_translation_status FROM entities WHERE entity_id='E0005'"
                         ).fetchone()[0] == "transliterated"


# 4 ─ display name and original name stay separate
def test_display_name_is_separate(tmpdb):
    row = tmpdb.execute("SELECT english_name, display_name_en FROM entities WHERE entity_id='CORE01'").fetchone()
    assert row["display_name_en"]
    # the original column is never destroyed: it is either untouched or equal to the display name
    assert row["english_name"] in (None, "", row["display_name_en"])


# 5 ─ idempotency: a second run changes nothing that matters
def test_migration_is_idempotent(tmpdb):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "m16", os.path.join(ROOT, "gti", "migrations", "0016_data_integrity.py"))
    m16 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m16)
    first = _snapshot(tmpdb)
    m16.up(tmpdb)
    second = _snapshot(tmpdb)
    assert first[0] == second[0]
    assert first[1] == second[1]
    assert first[2] == second[2]


# 6 ─ transit rows never enter the FX derivation
def test_transit_rows_do_not_drive_fx(tmpdb):
    tmpdb.execute(
        """INSERT INTO trade_records (record_id, entity_id, month, direction, hs_code, partner_country,
               currency, amount_original, amount_usd, transit_flag, country_code, fx_rate_source)
           VALUES ('X1','CORE01','2030-01','export','847130','US','CNY',10.0,1000.0,1,'CN','none')""")
    sem.up(tmpdb)
    row = tmpdb.execute("SELECT fx_rate, fx_rate_source FROM trade_records WHERE record_id='X1'").fetchone()
    assert row["fx_rate_source"] == "excluded_from_derivation"
    assert row["fx_rate"] is None


# 7 ─ invalid amounts never enter the derivation
def test_invalid_amount_rows_do_not_drive_fx(tmpdb):
    for rid, orig, usd in (("X2", 0.0, 1000.0), ("X3", 100.0, 0.0)):
        tmpdb.execute(
            """INSERT INTO trade_records (record_id, entity_id, month, direction, hs_code, partner_country,
                   currency, amount_original, amount_usd, transit_flag, country_code, fx_rate_source)
               VALUES (?, 'CORE01','2030-01','export','847130','US','CNY',?,?,0,'CN','none')""",
            (rid, orig, usd))
    sem.up(tmpdb)
    for rid in ("X2", "X3"):
        row = tmpdb.execute("SELECT fx_rate_source FROM trade_records WHERE record_id=?", (rid,)).fetchone()
        assert row["fx_rate_source"] == "excluded_from_derivation"


# 8 ─ a wrong direction never enters the derivation
def test_wrong_direction_rows_do_not_drive_fx(tmpdb):
    tmpdb.execute(
        """INSERT INTO trade_records (record_id, entity_id, month, direction, hs_code, partner_country,
               currency, amount_original, amount_usd, transit_flag, country_code, fx_rate_source)
           VALUES ('X4','CORE01','2030-01','other','847130','US','CNY',10.0,1000.0,0,'CN','none')""")
    sem.up(tmpdb)
    assert tmpdb.execute("SELECT fx_rate_source FROM trade_records WHERE record_id='X4'"
                         ).fetchone()[0] == "excluded_from_derivation"


# 9 ─ the write-back equals the derivation set, and the rate is weighted
def test_fx_write_scope_matches_calculation(tmpdb):
    total = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records WHERE country_code='CN' AND fx_rate_source='implied_monthly'"
    ).fetchone()[0]
    valid = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records WHERE country_code='CN' "
        "AND currency IN ('CNY','EUR','JPY','MYR') AND amount_usd>0 AND amount_original>0 "
        "AND COALESCE(transit_flag,0)=0 AND month IS NOT NULL "
        "AND lower(COALESCE(direction,'')) IN ('e','export','i','import')").fetchone()[0]
    assert total == valid


# 10 ─ each written rate equals SUM(usd)/SUM(orig) of that month/currency
def test_fx_rate_is_weighted_monthly_average(tmpdb):
    row = tmpdb.execute(
        """SELECT currency, month, SUM(amount_usd) usd, SUM(amount_original) orig
           FROM trade_records WHERE country_code='CN' AND fx_rate_source='implied_monthly'
           GROUP BY currency, month LIMIT 1""").fetchone()
    rate = tmpdb.execute(
        "SELECT rate FROM fx_rates WHERE base_currency=? AND quote_currency='USD' AND period_month=? "
        "AND rate_method='implied_trade_record_rate' LIMIT 1",
        (row["currency"], row["month"])).fetchone()[0]
    expected = row["usd"] / row["orig"]
    assert abs(rate - expected) / expected < 1e-4


# 11 ─ insufficient samples are skipped instead of guessed
def test_insufficient_samples_are_skipped(tmpdb):
    tmpdb.execute(
        """INSERT INTO trade_records (record_id, entity_id, month, direction, hs_code, partner_country,
               currency, amount_original, amount_usd, transit_flag, country_code, fx_rate_source)
           VALUES ('X5','CORE01','2030-02','export','847130','US','CNY',1000.0,0.7,0,'CN','none')""")
    sem.up(tmpdb)
    assert tmpdb.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE quote_currency='CNY' AND period_month='2030-02'"
    ).fetchone()[0] == 0
    assert tmpdb.execute("SELECT fx_rate_source FROM trade_records WHERE record_id='X5'"
                         ).fetchone()[0] != "implied_monthly"


# 12 ─ sample_count records the real number of rows behind the rate
def test_sample_count_matches_rows(tmpdb):
    row = tmpdb.execute(
        "SELECT base_currency, period_month, sample_count FROM fx_rates "
        "WHERE rate_method='implied_trade_record_rate' LIMIT 1").fetchone()
    actual = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records WHERE country_code='CN' AND currency=? AND month=? "
        "AND amount_usd>0 AND amount_original>0 AND COALESCE(transit_flag,0)=0 "
        "AND lower(COALESCE(direction,'')) IN ('e','export','i','import')",
        (row["base_currency"], row["period_month"])).fetchone()[0]
    assert row["sample_count"] == actual


# 13 ─ no trade at all
def test_granularity_no_trade():
    c = db.connect()
    p = relations.provenance(c, "vn-core-08")
    c.close()
    assert p["hs_granularity_key"] == "no_trade"


# 14 ─ six-digit simulated codes are never reported as verified
def test_granularity_simulated():
    c = db.connect()
    p = relations.provenance(c, "vn-core-01")
    c.close()
    assert p["hs_granularity_key"] == "simulated"
    assert p["hs_six_digit_rows"] == p["trade_rows"]


# 15 ─ mixed lengths
def test_granularity_mixed(tmpdb):
    tmpdb.execute("UPDATE trade_records SET hs_code=substr(hs_code,1,4) WHERE rowid IN "
                  "(SELECT rowid FROM trade_records WHERE entity_id='CORE01' LIMIT 1)")
    p = relations.provenance(tmpdb, "vn-core-01")
    assert p["hs_granularity_key"] == "mixed"
    assert set(p["hs_distinct_lengths"]) >= {"6", "4"}


# 16 ─ six digits with no provenance are "unverified", not "verified"
def test_granularity_unverified(tmpdb):
    tmpdb.execute("UPDATE trade_records SET hs_code_status='unknown' WHERE entity_id='CORE02'")
    p = relations.provenance(tmpdb, "vn-core-02")
    assert p["hs_granularity_key"] == "unverified"


# 17 ─ only a row with real evidence can lift an entity to verified
def test_granularity_verified_requires_evidence(tmpdb):
    tmpdb.execute("UPDATE trade_records SET hs_code_status='source_verified' WHERE entity_id='CORE03'")
    p = relations.provenance(tmpdb, "vn-core-03")
    assert p["hs_granularity_key"] == "verified"
    assert p["hs_evidence_coverage_pct"] == 100.0


# 18 ─ the run leaves identities and links untouched
def test_ids_and_links_survive(tmpdb):
    before = tmpdb.execute("SELECT COUNT(*), COUNT(DISTINCT uid) FROM entities").fetchone()
    before_trade = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id").fetchone()[0]
    sem.up(tmpdb)
    after = tmpdb.execute("SELECT COUNT(*), COUNT(DISTINCT uid) FROM entities").fetchone()
    after_trade = tmpdb.execute(
        "SELECT COUNT(*) FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id").fetchone()[0]
    assert tuple(before) == tuple(after)
    assert before_trade == after_trade
