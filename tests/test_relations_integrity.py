"""Phase 5: relationship network integrity (corporate + trade)."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402
from app import app  # noqa: E402
from gti import db, repo  # noqa: E402

CLIENT = TestClient(app)
ALLOWED_REL = {"executive", "subsidiary", "shareholder"}


def test_corporate_graph_edges_are_resolved():
    for uid in ("vn-core-01", "vn-core-07", "cn-e0260"):
        data = CLIENT.get("/v1/entities/%s/corporate-graph" % uid).json()
        assert data["edges"], uid
        ids = {n["uid"] for n in data["nodes"]}
        for e in data["edges"]:
            assert e["src_uid"] != e["dst_uid"]
            assert e["src_uid"] in ids and e["dst_uid"] in ids
            assert e["relation_type"] in ALLOWED_REL
            assert e["src_name"] and e["dst_name"]
            assert e["kind"] in {"executive", "subsidiary", "shareholder"}
            assert e["direction"] in {"in", "out"}


def test_corporate_graph_depth_two_is_superset():
    one = CLIENT.get("/v1/entities/cn-e0108/corporate-graph?depth=1&limit=20").json()
    two = CLIENT.get("/v1/entities/cn-e0108/corporate-graph?depth=2&limit=40").json()
    one_ids = {e["rel_id"] for e in one["edges"]}
    two_ids = {e["rel_id"] for e in two["edges"]}
    assert one_ids <= two_ids
    assert len(two_ids) == len(two["edges"])  # no duplicates


def test_corporate_graph_unknown_entity_404():
    assert CLIENT.get("/v1/entities/nope/corporate-graph").status_code == 404


def test_trade_network_has_no_duplicate_edges():
    con = db.connect()
    try:
        for uid in ("vn-core-01", "vn-core-07", "cn-e0260"):
            data = repo.network(con, uid)
            keys = [(e["source"], e["target"], e.get("kind")) for e in data["edges"]]
            assert len(keys) == len(set(keys)), uid
            countries = [e for e in data["edges"] if e.get("kind") == "country"]
            assert len(countries) == data["summary"]["countries"]
            named = [e for e in data["edges"] if e.get("kind") in ("buyer", "supplier")]
            assert len(named) == data["summary"]["named_links"]
    finally:
        con.close()


def test_trade_network_direction_matches_kind():
    con = db.connect()
    try:
        data = repo.network(con, "vn-core-01")
        for e in data["edges"]:
            if e.get("kind") == "supplier":
                assert e["target"] == "center" and e["direction"] == "import", e
            elif e.get("kind") == "buyer":
                assert e["source"] == "center" and e["direction"] == "export", e
    finally:
        con.close()


def test_no_name_only_identity_in_graph():
    """Every node must carry a uid; no node is created from a bare name."""
    data = CLIENT.get("/v1/entities/vn-core-01/corporate-graph?depth=2").json()
    for n in data["nodes"]:
        assert n["uid"] and n["type"] in {"company", "person"}, n
