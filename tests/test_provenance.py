"""GTI Demo 4.3 — data provenance and cross-page consistency (pytest)."""
from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from gti import db, opportunity, relations, repo

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo.db"
CORES = ["CORE0%d" % i for i in range(1, 9)]


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    path = tmp_path_factory.mktemp("gti43") / "p.db"
    shutil.copy(DEMO, path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def _uid(con, eid):
    return con.execute("SELECT uid FROM entities WHERE entity_id = ?", (eid,)).fetchone()[0]


def test_short_codes_are_flagged(con):
    rows = con.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE LENGTH(hs_code) <> 6
             AND COALESCE(hs_code_status,'') NOT IN ('synthetic_inferred','unknown')""").fetchone()[0]
    unknown = con.execute(
        "SELECT COUNT(*) FROM trade_records WHERE hs_code_status='unknown'").fetchone()[0]
    assert rows == 0 and unknown <= 4


def test_every_simulated_row_keeps_its_source_code(con):
    bad = con.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE hs_code_status = 'synthetic_inferred'
             AND (original_hs_code IS NULL OR original_hs_code = ''
                  OR classification_method IS NULL
                  OR classification_confidence IS NULL)""").fetchone()[0]
    assert bad == 0


def test_no_row_claims_verified_classification(con):
    n = con.execute(
        "SELECT COUNT(*) FROM trade_records WHERE hs_code_status IN ('declared','verified')").fetchone()[0]
    assert n == 0


def test_fx_rows_carry_provenance(con):
    bad = con.execute(
        """SELECT COUNT(*) FROM fx_rates
           WHERE rate_source IS NULL OR rate_method IS NULL""").fetchone()[0]
    assert bad == 0
    implied = con.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE rate_source='synthetic_derived'").fetchone()[0]
    assert implied >= 36 * 2


def test_cn_rows_have_implied_monthly_rate(con):
    missing = con.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE country_code='CN' AND amount_usd > 0 AND transit_flag = 0
             AND (fx_rate IS NULL OR fx_as_of IS NULL OR fx_rate_source IS NULL)""").fetchone()[0]
    assert missing <= 10


def test_generated_names_are_separated(con):
    mixed = con.execute(
        """SELECT COUNT(*) FROM entities
           WHERE english_name IS NOT NULL AND display_name_en IS NOT NULL
             AND english_name = display_name_en AND name_translation_status='transliterated'""").fetchone()[0]
    assert mixed == 0
    dup = con.execute(
        """SELECT COUNT(*) FROM (SELECT display_name_en FROM entities
           WHERE display_name_en <> '' GROUP BY display_name_en HAVING COUNT(*) > 1)""").fetchone()[0]
    assert dup == 0


@pytest.mark.parametrize("eid", CORES)
def test_profile_matches_relations(con, eid):
    uid = _uid(con, eid)
    prof = repo.entity(con, uid)
    rel = relations.for_entity(con, uid)
    cov = rel["coverage"]
    assert round(prof["coverage"]["export_usd"], 2) == round(cov["export_usd"], 2)
    assert round(prof["coverage"]["import_usd"], 2) == round(cov["import_usd"], 2)
    assert prof["coverage"]["months_with_data"] == cov["months"]
    assert len(prof["monthly"]) == len(rel["monthly"])
    months_prof = {(m["month"], round(m["export_usd"] or 0, 2)) for m in prof["monthly"]}
    months_rel = {(m["month"], round(m["export_usd"] or 0, 2)) for m in rel["monthly"]}
    assert months_prof == months_rel


@pytest.mark.parametrize("eid", CORES[:4])
def test_opportunity_windows_are_entity_local(con, eid):
    uid = _uid(con, eid)
    data = opportunity.discover(con, uid)
    if data["coverage"]["months_with_data"] == 0:
        assert data["insufficient"] is True
        return
    own = con.execute(
        """SELECT MAX(month) FROM trade_records
           WHERE entity_id=? AND transit_flag=0 AND amount_usd>0
             AND lower(direction) IN ('e','export','i','import')""", (eid,)).fetchone()[0]
    assert data["coverage"]["last_month"] <= own


def test_supplier_share_uses_import_total(con):
    uid = _uid(con, "CORE07")
    data = opportunity.discover(con, uid)
    sup = [o for o in data["opportunities"] if o["code"] == "supplier_substitution"]
    assert sup, "expected a supplier opportunity for CORE07"
    ev = dict((k, v) for k, v in sup[0]["evidence"])
    imp = relations.trade_totals(con, "CORE07")["import_usd"]
    share = ev["ev.supplier_share"]["value"]
    assert abs(share / imp * 100 - ev["ev.supplier_coverage"]["share_of_import"]) < 1.0


def test_confidence_is_bounded(con):
    for eid in CORES:
        data = opportunity.discover(con, _uid(con, eid))
        for o in data["opportunities"]:
            conf = o["confidence"]
            assert 0 < conf["score"] <= 1
            assert conf["level"] in ("low", "medium", "high")
            assert conf["factors"]
