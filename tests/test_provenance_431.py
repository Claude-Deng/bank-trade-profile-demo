"""Demo 4.3.1 — provenance integrity and confidence calibration."""

import io
import os
import re
import shutil
import sqlite3
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from gti import db, opportunity, relations  # noqa: E402
import importlib  # noqa: E402

repair = importlib.import_module("gti.migrations.0014_provenance_repair")

APP_JS = os.path.join(ROOT, "web", "v2", "app.js")


@pytest.fixture()
def conn():
    c = db.connect()
    yield c
    c.close()


@pytest.fixture()
def tmpdb():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "demo.db")
    shutil.copyfile(os.path.join(ROOT, "demo.db"), path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    yield c
    c.close()
    shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- HS status

def test_no_row_claims_a_verified_hs_without_evidence(conn):
    bad = conn.execute(
        "SELECT COUNT(*) FROM trade_records WHERE hs_code_status = 'source_verified'"
    ).fetchone()[0]
    assert bad == 0


def test_six_digit_codes_are_simulated(conn):
    rows = conn.execute(
        """SELECT hs_code_status, COUNT(*) n FROM trade_records
           WHERE LENGTH(COALESCE(hs_code,'')) >= 6 GROUP BY 1"""
    ).fetchall()
    assert rows and all(r["hs_code_status"] == "synthetic_inferred" for r in rows)


def test_unknown_codes_carry_no_confidence(conn):
    rows = conn.execute(
        "SELECT classification_confidence, hs_code_status FROM trade_records "
        "WHERE hs_code_status <> 'synthetic_inferred'"
    ).fetchall()
    assert rows
    for r in rows:
        assert r["classification_confidence"] is None


def test_original_code_is_kept(conn):
    total = conn.execute("SELECT COUNT(*) FROM trade_records").fetchone()[0]
    unknown = conn.execute(
        "SELECT COUNT(*) FROM trade_records WHERE hs_code_status = 'unknown'"
    ).fetchone()[0]
    kept = conn.execute(
        "SELECT COUNT(*) FROM trade_records "
        "WHERE original_hs_code IS NOT NULL AND original_hs_code <> ''"
    ).fetchone()[0]
    assert kept == total - unknown


def test_provenance_reports_verified_and_synthetic(conn):
    p = relations.provenance(conn, "vn-core-07")
    assert p["hs_verified_rows"] == 0
    assert p["hs_synthetic_rows"] == p["trade_rows"] == 216
    assert p["hs_verified_share_pct"] == 0.0
    assert p["hs_synthetic_share_pct"] == 100.0


# ---------------------------------------------------------------- names

def test_real_names_are_not_cleared(conn):
    missing = conn.execute(
        "SELECT COUNT(*) FROM entities WHERE english_name IS NULL OR english_name = ''"
    ).fetchone()[0]
    assert missing == 0


def test_unknown_names_are_not_called_transliterated(conn):
    n = conn.execute(
        "SELECT COUNT(*) FROM entities WHERE name_translation_status = 'transliterated'"
    ).fetchone()[0]
    assert n == 0


def test_curated_names_stay_declared(conn):
    rows = conn.execute(
        "SELECT entity_id, english_name, display_name_en, name_translation_status "
        "FROM entities WHERE entity_id LIKE 'CORE%'"
    ).fetchall()
    assert len(rows) == 8
    for r in rows:
        assert r["name_translation_status"] in ("source_declared", "demo_curated")
        assert r["english_name"] == r["display_name_en"] == repair.CORE_ENGLISH[r["entity_id"]]


def test_generated_display_names_are_separate(tmpdb):
    before = {(r["uid"], r["english_name"], r["display_name_en"])
              for r in tmpdb.execute("SELECT uid, english_name, display_name_en FROM entities")}
    repair.up(tmpdb)
    after = {(r["uid"], r["english_name"], r["display_name_en"])
             for r in tmpdb.execute("SELECT uid, english_name, display_name_en FROM entities")}
    assert before == after


def test_repair_is_idempotent(tmpdb):
    repair.up(tmpdb)
    first = [(r["uid"], r["english_name"], r["display_name_en"], r["name_translation_status"])
             for r in tmpdb.execute("SELECT uid, english_name, display_name_en, "
                                    "name_translation_status FROM entities ORDER BY uid")]
    repair.up(tmpdb)
    second = [(r["uid"], r["english_name"], r["display_name_en"], r["name_translation_status"])
              for r in tmpdb.execute("SELECT uid, english_name, display_name_en, "
                                     "name_translation_status FROM entities ORDER BY uid")]
    assert first == second


def test_display_names_are_unique(tmpdb):
    dups = tmpdb.execute(
        """SELECT display_name_en, COUNT(*) n FROM entities
           WHERE display_name_en <> '' GROUP BY LOWER(display_name_en) HAVING n > 1"""
    ).fetchall()
    assert not dups


# ---------------------------------------------------------------- FX

def _m16():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "m16", os.path.join(ROOT, "gti", "migrations", "0016_data_integrity.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _implied(conn, currency, month):
    row = conn.execute(
        """SELECT SUM(amount_usd) usd, SUM(amount_original) orig
           FROM trade_records
           WHERE country_code = 'CN' AND currency = ?
             AND amount_usd > 0 AND amount_original > 0
             AND COALESCE(transit_flag, 0) = 0
             AND lower(COALESCE(direction, '')) IN ('e', 'export', 'i', 'import')
             AND month = ?""", (currency, month)).fetchone()
    return float(row["usd"]) / float(row["orig"])


def test_monthly_rate_matches_valid_rows_only(conn):
    stored = conn.execute(
        """SELECT rate, period_month FROM fx_rates
           WHERE base_currency = 'CNY' AND quote_currency = 'USD'
             AND rate_method = 'implied_trade_record_rate'
             AND period_month = '2025-03'"""
    ).fetchone()
    assert stored is not None
    expected = _implied(conn, "CNY", "2025-03")
    assert stored["rate"] == pytest.approx(expected, rel=1e-4)


def test_transit_rows_do_not_move_the_rate(tmpdb):
    currency, month = "CNY", "2025-03"
    before = tmpdb.execute(
        "SELECT rate FROM fx_rates WHERE base_currency=? AND quote_currency='USD' "
        "AND period_month=? AND rate_method='implied_trade_record_rate'", (currency, month)).fetchone()["rate"]

    tmpdb.execute(
        """INSERT INTO trade_records
           (record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country,
            currency, amount_original, amount_usd, transit_flag, country_code)
           VALUES ('TEST-TRANSIT', 'CORE01', ?, 'export', '847130', '84', 'US',
                   ?, 90000000, 1.0, 1, 'CN')""", (month, currency))
    tmpdb.commit()

    _m16()._fx(tmpdb)
    after = tmpdb.execute(
        "SELECT rate FROM fx_rates WHERE base_currency=? AND quote_currency='USD' "
        "AND period_month=? AND rate_method='implied_trade_record_rate'", (currency, month)).fetchone()["rate"]
    assert after == pytest.approx(before, rel=1e-9)


def test_fx_rows_are_marked_synthetic(conn):
    rows = conn.execute(
        "SELECT rate_source, rate_method FROM fx_rates "
        "WHERE rate_method = 'implied_trade_record_rate'"
    ).fetchall()
    assert rows
    for r in rows:
        assert r["rate_source"] == "synthetic_derived"


# ---------------------------------------------------------------- confidence

def test_supplier_coverage_tiers_are_monotonic():
    factors = [opportunity.supplier_coverage_factor(p)[0]
               for p in (100, 90, 70, 60, 30, 5, 0)]
    assert factors == sorted(factors, reverse=True)
    assert factors[0] == 1.0
    assert factors[-1] < 0.7


def test_confidence_falls_with_coverage():
    item = {"code": "supplier_substitution"}
    full = opportunity._confidence(item, 100.0, False, 0.0, 100.0)
    part = opportunity._confidence(item, 100.0, False, 0.0, 30.0)
    low = opportunity._confidence(item, 100.0, False, 0.0, 5.0)
    none_ = opportunity._confidence(item, 100.0, False, 0.0, 0.0)
    assert full["score"] > part["score"] > low["score"] >= none_["score"]
    assert low["level"] != "high"
    keys = [f["key"] for f in low["factors"]]
    assert "conf.supplier_coverage_low" in keys


def test_no_import_records_means_no_high_confidence(conn):
    p = relations.provenance(conn, "vn-core-08")
    assert p["trade_rows"] == 0
    data = opportunity.discover(conn, "vn-core-08")
    assert data["insufficient"] is True
    assert data["opportunities"] == []


# ---------------------------------------------------------------- parity

@pytest.mark.parametrize("uid", ["vn-core-01", "vn-core-04", "vn-core-07"])
def test_profile_matches_relations(conn, uid):
    rel = relations.for_entity(conn, uid)
    ent = conn.execute("SELECT entity_id FROM entities WHERE uid = ?", (uid,)).fetchone()["entity_id"]
    cov = rel["coverage"]

    export = conn.execute(
        """SELECT SUM(amount_usd) v FROM trade_records
           WHERE entity_id=? AND lower(direction) IN ('e','export') AND transit_flag=0
             AND amount_usd > 0""", (ent,)).fetchone()["v"]
    assert cov["export_usd"] == pytest.approx(float(export or 0), abs=1.0)

    chapters = rel["chapters"]
    assert chapters and sum(c["usd"] for c in chapters) == pytest.approx(
        cov["export_usd"], rel=1e-6)

    months = rel["monthly"]
    assert len(months) == cov["months"]
    assert sum(m["export_usd"] for m in months) == pytest.approx(cov["export_usd"], rel=1e-6)

    markets = rel["markets"]
    assert sum(m["export_usd"] for m in markets) == pytest.approx(cov["export_usd"], rel=1e-6)
    assert all(m["export_usd"] >= m["import_usd"] for m in markets)


def test_import_chapters_are_a_separate_list(conn):
    rel = relations.for_entity(conn, "vn-core-07")
    assert rel["sourcing_chapters"]
    assert sum(c["usd"] for c in rel["sourcing_chapters"]) == pytest.approx(
        rel["coverage"]["import_usd"], rel=1e-6)


# ---------------------------------------------------------------- frontend

def test_company_page_has_no_legacy_fallbacks():
    src = io.open(APP_JS, encoding="utf-8").read()
    body = src[src.index("async function renderCompany"):]
    body = body[: body.index("async function renderNetwork")]
    for bad in ("e.products", "e.partners", "e.monthly", "e.coverage"):
        assert bad not in body, bad
    assert "hasRel" in body
    assert "company.kpi.no_rel" in body
