"""A2 — buyer evidence must distinguish observed customers from market samples."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gti.engines import buyers, engine  # noqa: E402

DB = ROOT / "demo.db"


def _build(uid, months=18):
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    try:
        return engine.build(con, uid, months=months)
    finally:
        con.close()


def test_every_market_has_evidence_type():
    r = _build("vn-core-01")
    assert r["markets"]
    for m in r["markets"]:
        ev = m.get("buyer_evidence")
        assert ev, m["market"]
        assert ev["evidence_type"] in ("observed_customer", "market_sample", "none")
        assert ev["sample_based"] is True


def test_candidates_never_count_as_established():
    con = sqlite3.connect(str(DB))
    con.row_factory = sqlite3.Row
    try:
        existing = buyers.company_buyers(con, "CORE04", "2024-07", "2025-12")
        cands = buyers.market_candidates(
            con, "CORE04", ["030617"], ["US"], "2024-07", "2025-12",
            {b["buyer_id"] for b in existing})
    finally:
        con.close()
    ids_existing = {b["buyer_id"] for b in existing}
    ids_cand = {b["buyer_id"] for b in cands}
    assert ids_existing, "expected observed buyers"
    assert not (ids_existing & ids_cand), "a sample buyer cannot be relabelled as a customer"
    for c in cands:
        assert c["relationship_status"] == "market_buyer_candidate"
        assert c["company_relationship"] == "not_established"


def test_acquisition_requires_no_observed_customer():
    r = _build("vn-core-01")
    by_market = {m["market"]: m["buyer_evidence"] for m in r["markets"]}
    for o in r["opportunities"]:
        if o["type"] != "buyer_acquisition":
            continue
        ev = by_market.get(o.get("market"))
        if ev:
            assert ev["observed_customers"] == 0, o["market"]


def test_replacement_requires_a_departure():
    r = _build("vn-core-04")
    by_market = {m["market"]: m["buyer_evidence"] for m in r["markets"]}
    repl = [o for o in r["opportunities"] if o["type"] == "buyer_replacement"]
    assert repl, "CORE04 has a lapsed US buyer"
    for o in repl:
        ev = by_market.get(o["market"])
        assert ev and ev["departed_customers"] >= 1, o["market"]


def test_concentration_is_sample_based():
    r = _build("vn-core-05")
    conc = r["buyers"]["concentration"]
    assert conc["sample_based"] is True
    assert conc.get("status") == "sample_based_concentration"
    assert 0 <= (conc.get("top_buyer_share_pct") or 0) <= 100


def test_no_buyers_means_no_buyer_rules():
    r = _build("vn-core-08")
    assert not r.get("markets") or not any(m.get("buyer_evidence", {}).get("observed_customers") for m in r["markets"])
    assert not [o for o in r["opportunities"] if o["type"].startswith("buyer_")]
