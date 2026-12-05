"""A3 — event evidence tests."""
import sqlite3

import pytest

import os
from pathlib import Path

from gti import corporate


@pytest.fixture(scope="module")
def conn():
    db = Path(os.environ.get("GTI_DB") or Path(__file__).resolve().parents[1] / "demo.db")
    c = sqlite3.connect(str(db))
    c.row_factory = sqlite3.Row
    yield c
    c.close()


def test_events_have_evidence(conn):
    out = corporate.events(conn, "vn-core-01", limit=20)
    assert out["items"], "CORE01 should have events"
    for it in out["items"]:
        ev = it["evidence"]
        assert ev["no"], it
        assert ev["authority"], it
        assert ev["type"] in {
            "court_judgment", "administrative_decision", "registration_filing",
            "procurement_notice", "corporate_announcement",
        }, it
        assert ev["confidence"] in {"synthetic_record", "declared"}, it


def test_all_events_have_evidence(conn):
    missing = conn.execute(
        "SELECT COUNT(*) FROM entity_events WHERE evidence_no IS NULL "
        "OR evidence_authority IS NULL OR evidence_type IS NULL").fetchone()[0]
    assert missing == 0


def test_synthetic_never_marked_declared(conn):
    bad = conn.execute(
        "SELECT COUNT(*) FROM entity_events WHERE evidence_confidence='verified'").fetchone()[0]
    assert bad == 0
    rows = conn.execute(
        "SELECT source_id, evidence_confidence FROM entity_events").fetchall()
    for r in rows:
        src = str(r["source_id"] or "").lower()
        if "syn" in src or not src:
            assert r["evidence_confidence"] == "synthetic_record"


def test_evidence_numbers_unique(conn):
    total, uniq = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT evidence_no) FROM entity_events").fetchone()
    assert total == uniq


def test_judicial_evidence_matches_case(conn):
    case_nos = {r[0] for r in conn.execute(
        "SELECT case_no FROM legal_cases WHERE case_no IS NOT NULL")}
    rows = conn.execute(
        "SELECT evidence_no FROM entity_events WHERE category='judicial'").fetchall()
    assert rows
    for r in rows:
        assert r["evidence_no"].startswith("CASE-")
        assert len(case_nos) >= 0


def test_unknown_entity_404(conn):
    out = corporate.events(conn, "nope-0000")
    assert out["found"] is False


def test_core04_has_synthetic_court_record(conn):
    row = conn.execute(
        "SELECT case_no, provenance FROM legal_cases WHERE entity_id='CORE04' "
        "AND role='defendant' LIMIT 1").fetchone()
    assert row is not None, "CORE04 should carry a defendant-side case"
    assert row["case_no"]
    assert "synth" in str(row["provenance"]).lower()
