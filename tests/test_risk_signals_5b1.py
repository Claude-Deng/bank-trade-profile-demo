"""B1 — risk x trade cross signals."""
import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

from gti.engines import risk_signals

ROOT = Path(__file__).resolve().parents[1]


def _src():
    return Path(os.environ.get("GTI_DB") or ROOT / "demo.db")


@pytest.fixture(scope="module")
def conn():
    c = sqlite3.connect(str(_src()))
    c.row_factory = sqlite3.Row
    yield c
    c.close()


@pytest.fixture()
def tmp_conn():
    src = sqlite3.connect(str(_src()))
    tmp = Path(tempfile.mkdtemp()) / "b1.db"
    dst = sqlite3.connect(str(tmp))
    src.backup(dst)
    src.close()
    dst.row_factory = sqlite3.Row
    yield dst
    dst.close()


def test_drop_rule_shape(conn):
    items = risk_signals.event_trade_drop(conn, "CORE04")
    assert isinstance(items, list)
    for it in items:
        assert it["code"] == "event_trade_drop"
        assert it["metric"]["change_pct"] <= -20.0
        assert it["evidence_no"]


def test_drop_rule_needs_baseline(conn):
    # CORE08 has no trade at all, so no baseline and no drop signal
    assert risk_signals.event_trade_drop(conn, "CORE08") == []


def test_concentration_requires_risk_event(tmp_conn):
    markets = [{"market": "US", "export_usd": 100.0}, {"market": "JP", "export_usd": 20.0}]
    tmp_conn.execute("DELETE FROM entity_events WHERE entity_id='CORE04'")
    tmp_conn.commit()
    assert risk_signals.concentration_risk(tmp_conn, "CORE04", markets) == []


def test_concentration_fires_for_core04(conn):
    markets = [{"market": "US", "export_usd": 520.0}, {"market": "JP", "export_usd": 200.0},
               {"market": "DE", "export_usd": 280.0}]
    items = risk_signals.concentration_risk(conn, "CORE04", markets)
    assert items and items[0]["code"] == "concentration_risk"
    assert items[0]["metric"]["share_pct"] >= 35.0
    assert items[0]["metric"]["risk_events"] >= 1


def test_idle_buyer_needs_penalty(conn):
    assert risk_signals.idle_buyer_penalty(conn, "CORE04", 0) == []
    # CORE04 carries no administrative penalty in the demo data
    assert risk_signals.idle_buyer_penalty(conn, "CORE04", 2) == []


def test_idle_buyer_fires_when_both(conn):
    row = conn.execute(
        "SELECT entity_id FROM entity_events WHERE category='admin' GROUP BY entity_id LIMIT 1").fetchone()
    assert row is not None
    items = risk_signals.idle_buyer_penalty(conn, row["entity_id"], 2)
    assert items and items[0]["metric"]["penalties"] >= 1


def test_build_counts(conn):
    markets = [{"market": "US", "export_usd": 900.0}, {"market": "JP", "export_usd": 100.0}]
    out = risk_signals.build(conn, "CORE07", markets, departed=1)
    assert out["count"] == len(out["items"])
    assert out["provenance"] == "derived_from_events_and_trade"
    assert "concentration_risk" in {i["code"] for i in out["items"]}


def test_no_events_no_signals(tmp_conn):
    tmp_conn.execute("DELETE FROM entity_events WHERE entity_id='CORE08'")
    tmp_conn.commit()
    out = risk_signals.build(tmp_conn, "CORE08", [{"market": "US", "export_usd": 1.0}], departed=0)
    assert out["count"] == 0
