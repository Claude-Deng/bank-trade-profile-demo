"""Relations layer checks: every number must trace back to trade_records / bl_records."""
import os
import sqlite3

import pytest

from gti import db, relations

DB = os.environ.get("GTI_DB") or os.path.join(os.path.dirname(__file__), "..", "demo.db")


@pytest.fixture(scope="module")
def con():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


def _uid(con, entity_id):
    row = con.execute("SELECT uid FROM entities WHERE entity_id=?", (entity_id,)).fetchone()
    return row["uid"]


def test_entity_header(con):
    r = relations.for_entity(con, _uid(con, "CORE07"))
    assert r["entity"]["uid"] == "vn-core-07"
    assert r["entity"]["country_code"] == "VN"
    assert r["coverage"]["months"] >= 12


def test_market_export_sums_match_trade_records(con):
    uid = _uid(con, "CORE07")
    r = relations.for_entity(con, uid)
    total = con.execute(
        "SELECT SUM(amount_usd) FROM trade_records WHERE entity_id='CORE07' AND lower(direction) IN ('e','export')"
    ).fetchone()[0]
    got = sum(m["export_usd"] for m in r["markets"])
    assert abs(got - total) < 1.0, (got, total)


def test_market_shares(con):
    r = relations.for_entity(con, _uid(con, "CORE02"))
    s = sum(m["share_pct"] for m in r["markets"])
    assert 0 < s <= 100.0 + 0.1
    top = max(r["markets"], key=lambda m: m["export_usd"])
    assert top["code"] == "US"


def test_buyers_do_not_exceed_market_value(con):
    r = relations.for_entity(con, _uid(con, "CORE04"))
    by_market = {m["code"]: m["export_usd"] for m in r["markets"]}
    for b in r["buyers"]:
        cap = by_market.get(b["country_code"], 0)
        assert b["amount_usd"] <= cap + 1.0, (b["name"], b["amount_usd"], cap)


def test_supplier_shares(con):
    r = relations.for_entity(con, _uid(con, "CORE07"))
    total = sum(s["share_pct"] for s in r["suppliers"])
    assert 0 < total <= 100.1
    for s in r["suppliers"]:
        assert s["share_pct"] >= 0


def test_sourcing_matches_imports(con):
    r = relations.for_entity(con, _uid(con, "CORE02"))
    got = sum(s["usd"] for s in r["sourcing"])
    assert abs(got - r["coverage"]["import_usd"]) < 1.0


def test_peer_gaps_have_no_self_trade(con):
    r = relations.for_entity(con, _uid(con, "CORE01"))
    own = {m["code"] for m in r["markets"]}
    for g in r["peer_gaps"]:
        assert g["code"] not in own
        assert g["entities"] >= 4


def test_no_trade_entity(con):
    r = relations.for_entity(con, _uid(con, "CORE08"))
    assert r["markets"] == []
    assert r["buyers"] == []
    assert any(g["key"] == "gap.no_trade" for g in r["gaps"])


def test_unknown_uid(con):
    with pytest.raises(LookupError):
        relations.for_entity(con, "nope-0000")


def test_matrix_matches_view(con):
    m = relations.market_chapter_matrix(con, "VN", limit=6)
    assert len(m["markets"]) == 6
    for row in m["markets"]:
        cells = [c["usd"] for c in m["cells"] if c["market"] == row["code"]]
        assert abs(sum(cells) - row["usd_in_view"]) < 1.0, row["code"]
        assert row["usd_in_view"] <= row["usd"] + 1.0


def test_matrix_chapters_exist(con):
    m = relations.market_chapter_matrix(con, "VN", limit=6)
    known = {r["chapter"] for r in con.execute("SELECT chapter FROM hs_chapters")}
    assert set(m["chapters"]).issubset(known)


def test_market_has_chapters_and_lanes(con):
    r = relations.for_entity(con, _uid(con, "CORE07"))
    top = r["markets"][0]
    assert top["chapters"] and top["chapters"][0]["export_usd"] > 0
    assert top["lanes"] and top["lanes"][0]["to"]
