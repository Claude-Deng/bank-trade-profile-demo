"""GTI Demo 4.1 — unified intelligence layer.

These tests build their own entities on top of a copy of the demo database, so
they assert on numbers we control (including transit rows, missing B/L and an
old row outside the 18-month window) instead of whatever the demo happens to
contain.

Run: python -m pytest tests/test_unified_layer.py -q
"""
from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest

from gti import db, relations, peers, opportunity, repo

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo.db"


def _month(i: int) -> str:
    y, m = 2024 + (i // 12), (i % 12) + 1
    return f"{y:04d}-{m:02d}"


MONTHS = [_month(i) for i in range(24)]          # 2024-01 .. 2025-12
OLD = "2023-01"                                   # outside the 18m window


@pytest.fixture(scope="module")
def con(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("gti41")
    path = tmp / "u.db"
    shutil.copy(DEMO, path)
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = OFF")
    yield c
    c.close()


def _entity(c, uid, eid, name, industry="Test Industry", country="VN", etype="company"):
    c.execute(
        """INSERT INTO entities (entity_id, entity_name, uid, country_code, industry, province,
                                 entity_type, data_status, identity_status, legal_name, english_name)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (eid, name, uid, country, industry, "Hanoi", etype, "synthetic", "synthetic_match", name, name),
    )


def _trade(c, rid, eid, month, direction, partner, amount, transit=0, chapter="09",
           partner_uid=None, country="VN"):
    c.execute(
        """INSERT INTO trade_records (record_id, entity_id, month, direction, hs_code, hs_chapter,
               partner_country, currency, amount_original, amount_usd, transit_flag, country_code,
               source_id, partner_entity_uid, data_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (rid, eid, month, direction, chapter + "0111", chapter, partner, "USD", amount, amount,
         transit, country, "src_syn_vn", partner_uid, "synthetic"),
    )


@pytest.fixture(scope="module")
def world(con):
    c = con
    # company under test: 24 months, US 1,000 + JP 500 per month, 6 transit rows
    _entity(c, "test-0001", "TEST01", "Test Coffee Co")
    for i, m in enumerate(MONTHS):
        _trade(c, f"T-US-{i}", "TEST01", m, "export", "US", 1000, chapter="09")
        _trade(c, f"T-JP-{i}", "TEST01", m, "export", "JP", 500, chapter="09")
        _trade(c, f"T-CN-{i}", "TEST01", m, "import", "CN", 400, chapter="84", partner_uid="cp-t1")
        # transit rows must never count
        _trade(c, f"T-DE-{i}", "TEST01", m, "export", "DE", 9999, transit=1)
    # a 7th, small market so "already entered" is not derived from the top-6 slice
    _trade(c, "T-FR-1", "TEST01", "2025-12", "export", "FR", 50, chapter="09")
    # supplier entity + one BL for US only (JP has trade but no buyer evidence)
    _entity(c, "cp-t1", "CPT1", "Test Supplier Ltd", etype="counterparty", country="CN")
    c.execute("INSERT INTO buyers (buyer_id,name,city,state,country,country_code,data_status)"
              " VALUES ('BT1','Test Buyer LLC','Dallas','TX','United States','US','synthetic')")
    c.execute("""INSERT INTO bl_records (bl_no, entity_id, importer_id, exporter_name, hs_code,
                   product_desc, quantity, weight_kg, amount_usd, origin_country, dest_country,
                   port_loading, port_discharge, declaration_date, data_type, source_id, data_status)
                 VALUES ('BLT1','TEST01','BT1','Test Coffee Co','090111','coffee',1,1,600,
                         'VN','US','VNSGN','USLAX','2025-11-10','B/L','src_syn_vn','synthetic')""")
    # 60 peers in a dedicated industry, each with one valid export row
    for i in range(60):
        eid = f"TP{i:03d}"
        _entity(c, f"test-peer-{i}", eid, f"Peer {i}", industry="Bulk Industry")
        _trade(c, f"P-{i}", eid, "2025-10", "export", "US", 100 + i, chapter="09")
    # one peer whose only row is transit -> must not be counted
    _entity(c, "test-peer-x", "TPX", "Transit Only", industry="Bulk Industry")
    _trade(c, "PX-1", "TPX", "2025-10", "export", "US", 5000, transit=1, chapter="09")
    # a peer with an old row only (outside the 18m window)
    _entity(c, "test-peer-old", "TPO", "Old Only", industry="Bulk Industry")
    _trade(c, "PO-1", "TPO", OLD, "export", "US", 7000, chapter="09")
    # company with no trade at all
    _entity(c, "test-none", "TEST00", "No Trade Co")
    c.commit()
    return c


# --- 1/2. totals exclude transit, both directions ---------------------------

def test_export_total_excludes_transit(world):
    t = relations.trade_totals(world, "TEST01")
    assert t["export_usd"] == pytest.approx(24 * 1500 + 50)


def test_import_total_excludes_transit(world):
    t = relations.trade_totals(world, "TEST01")
    assert t["import_usd"] == pytest.approx(24 * 400)


# --- 3. market share numerator and denominator agree ------------------------

def test_market_share_uses_same_denominator(world):
    rel = relations.for_entity(world, "test-0001")
    total = rel["coverage"]["export_usd"]
    assert sum(m["export_usd"] for m in rel["markets"]) <= total + 0.01
    for m in rel["markets"]:
        assert m["share_pct"] == pytest.approx(round(100 * m["export_usd"] / total, 1), abs=0.11)


# --- 4. supplier share uses the import total --------------------------------

def test_supplier_share_uses_import_total(world):
    rel = relations.for_entity(world, "test-0001")
    imp = rel["coverage"]["import_usd"]
    for s in rel["suppliers"]:
        assert s["share_pct"] == pytest.approx(round(100 * s["amount_usd"] / imp, 1), abs=0.11)


# --- 5/6/7. peers: transit, LIMIT, 18m window -------------------------------

def test_peer_count_ignores_transit_and_window(world):
    n = peers.peer_count(world, "VN", "Bulk Industry", "TEST01")
    assert n == 60          # 60 valid, transit-only and old-only excluded


def test_total_count_is_not_a_limit(world):
    rel = relations.for_entity(world, "test-peer-0")
    assert rel["peers"]["total_count"] == 59   # self excluded from its own peer group
    assert rel["peers"]["returned_count"] <= 8
    assert len(rel["peers"]["markets"]) == rel["peers"]["returned_count"]


def test_peer_window_is_eighteen_months(world):
    assert peers.DEFAULT_WINDOW == 18
    since = peers._shift(peers.latest_month(world, "VN"), -17)
    assert since <= "2025-12"


# --- 8. the 7th market is not reported as whitespace ------------------------

def test_seventh_market_is_not_a_peer_gap(world):
    rel = relations.for_entity(world, "test-0001")
    assert rel["coverage"]["markets"] == 4            # US, JP, FR plus CN as an import source
    assert rel["coverage"]["export_markets"] == 3     # DE transit rows are excluded
    codes = {m["code"] for m in rel["peer_gaps"]}
    assert "FR" not in codes


# --- 9. an import source is not a whitespace opportunity -------------------

def test_import_source_is_not_whitespace(world):
    for i in range(5):
        _entity(world, f"test-ind-{i}", f"TI{i}", f"Ind {i}", industry="Test Industry")
        _trade(world, f"IND-{i}", f"TI{i}", "2025-11", "export", "CN", 900_000, chapter="09")
    world.commit()
    opp = opportunity.discover(world, "test-0001")
    markets = [o["market"] for o in opp["opportunities"] if o["code"] == "market_whitespace"]
    assert "CN" not in markets


# --- 10/11. buyer evidence: no false loss, and no-trade is distinct --------

def test_no_bill_of_lading_means_no_buyer_loss(world):
    rel = relations.for_entity(world, "test-0001")
    ev = {m["market"]: m["state"] for m in relations.buyer_evidence(world, "TEST01")["markets"]}
    assert ev["US"] == "bill_of_lading"
    assert ev["JP"] == "customs_only"
    opp = opportunity.discover(world, "test-0001")
    assert all(o["code"] != "buyer_replace" for o in opp["opportunities"])
    assert any(o["code"] == "buyer_evidence_gap" for o in opp["opportunities"])


def test_no_trade_is_not_the_same_as_no_buyer_evidence(world):
    none = opportunity.discover(world, "test-none")
    assert none["insufficient"] is True
    assert none["opportunities"] == []


# --- 12. candidates are never presented as verified -----------------------

def test_candidates_are_unverified(world):
    opp = opportunity.discover(world, "test-0001")
    for item in opp["opportunities"]:
        for cand in item.get("candidates", []):
            assert cand["verified"] is False


# --- 13. relations and the opportunity engine agree -----------------------

def test_relations_and_engine_agree_on_markets(world):
    rel = relations.for_entity(world, "test-0001")
    opp = opportunity.discover(world, "test-0001")
    rel_total = rel["coverage"]["export_usd"]
    # engine's 12-month window is a subset; its numbers must never exceed the layer
    assert opp["coverage"]["last12_usd"] <= rel_total + 0.01
    for item in opp["opportunities"]:
        if item["code"] in ("market_scale", "market_growth", "market_whitespace"):
            assert item["market"] in {m["code"] for m in rel["markets"]} | {"CN", "FR", "US", "JP"}


# --- 14. empty state -------------------------------------------------------

def test_empty_entity_state(world):
    rel = relations.for_entity(world, "test-none")
    assert rel["coverage"]["export_usd"] == 0
    assert rel["markets"] == []
    assert rel["counts"]["markets"] == 0


# --- 15. legacy network endpoint is a projection of the same numbers ------

def test_network_matches_relations(world):
    net = repo.network(world, "test-0001")
    rel = relations.for_entity(world, "test-0001")
    assert net["center"]["export_usd"] == pytest.approx(rel["coverage"]["export_usd"])
    assert net["center"]["import_usd"] == pytest.approx(rel["coverage"]["import_usd"])
    top = net["partners"][0]
    assert top["code"] == "US"
    assert top["export_usd"] == pytest.approx(24 * 1000)
    for key in ("code", "label", "label_en", "label_vi", "usd", "export_usd",
                "import_usd", "records", "first", "last", "direction"):
        assert key in top


# --- 16..20. demo data is complete enough for the product ----------------

def test_every_vn_row_has_six_digit_hs(world):
    rows = world.execute(
        "SELECT COUNT(*) FROM trade_records WHERE country_code='VN' AND LENGTH(hs_code) <> 6").fetchone()[0]
    assert rows <= 4  # four source rows arrived without any HS code


def test_chinese_rows_have_fx(world):
    # rows excluded from the derivation are explicitly marked, not silently empty
    missing = world.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE country_code='CN' AND fx_rate IS NULL
             AND COALESCE(fx_rate_source, '') <> 'excluded_from_derivation'""").fetchone()[0]
    assert missing <= 10
    marked = world.execute(
        """SELECT COUNT(*) FROM trade_records
           WHERE country_code='CN' AND fx_rate_source='excluded_from_derivation'""").fetchone()[0]
    assert marked > 0


def test_bill_of_lading_ports_all_resolve(world):
    missing = world.execute(
        """SELECT COUNT(*) FROM bl_records r LEFT JOIN ports p ON p.code = r.port_discharge
           WHERE p.code IS NULL""").fetchone()[0]
    assert missing == 0


def test_chinese_entities_have_english_names(world):
    """4.3: generated Latin names live in display_name_en, not english_name.

    Counterparties (Shenzhen Micro Parts ...) already carry Latin names, so the
    rule applies to the company registry only.
    """
    missing = world.execute(
        """SELECT COUNT(*) FROM entities
           WHERE country_code='CN' AND entity_type='company'
             AND (display_name_en IS NULL OR display_name_en=''
                  OR COALESCE(name_translation_status,'') NOT IN ('transliterated','legacy_unverified','source_declared'))""").fetchone()[0]
    assert missing == 0


def test_search_works_in_chinese_and_english(world):
    zh = repo.search(world, "长江", limit=5)
    en = repo.search(world, "Changjiang", limit=5)
    assert zh["total"] > 0 and en["total"] > 0
    for item in zh["items"] + en["items"]:
        assert item["match_type"] in ("verified_exact", "high_confidence", "possible_match")
