"""GTI W3 profile layer tests: legal cases, penalties, IP assets, corporate graph."""

import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gti import db  # noqa: E402
from gti import profile_api  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

APP = FastAPI()
APP.include_router(profile_api.router, prefix="/v1")
CLIENT = TestClient(APP)


def _con():
    con = sqlite3.connect(db.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _first_uid_with_cases():
    con = _con()
    try:
        row = con.execute("SELECT e.uid FROM legal_cases l JOIN entities e ON e.entity_id=l.entity_id LIMIT 1").fetchone()
        return row[0] if row else None
    finally:
        con.close()


def test_legal_cases_shape():
    uid = _first_uid_with_cases()
    assert uid, "no legal cases in dataset"
    r = CLIENT.get(f"/v1/entities/{uid}/legal-cases")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] >= 1 and len(d["items"]) >= 1
    item = d["items"][0]
    for k in ("case_no", "cause", "role", "court", "filed_at", "status", "provenance"):
        assert k in item
    assert item["provenance"] == "synthetic_generated"


def test_legal_case_forced_cores():
    for uid, role in (("vn-core-01", "plaintiff"), ("vn-core-04", "defendant"), ("vn-core-07", "defendant")):
        d = CLIENT.get(f"/v1/entities/{uid}/legal-cases").json()
        assert d["total"] >= 1
        assert any(x["role"] == role for x in d["items"])


def test_penalties_shape():
    con = _con()
    try:
        row = con.execute("SELECT e.uid FROM penalties p JOIN entities e ON e.entity_id=p.entity_id LIMIT 1").fetchone()
    finally:
        con.close()
    assert row, "no penalties in dataset"
    d = CLIENT.get(f"/v1/entities/{row[0]}/penalties").json()
    assert d["total"] >= 1
    assert "authority" in d["items"][0] and "amount_usd" in d["items"][0]


def test_ip_assets_shape_and_counts():
    d = CLIENT.get("/v1/entities/vn-core-01/ip-assets?size=50").json()
    assert d["total"] >= 5
    assert set(d["counts"]) == {"trademark", "patent", "software", "design"}
    assert sum(d["counts"].values()) == d["total"]
    assert d["items"][0]["provenance"] == "synthetic_generated"


def test_ip_filter_by_type():
    d = CLIENT.get("/v1/entities/vn-core-01/ip-assets?ip_type=trademark&size=50").json()
    assert all(x["ip_type"] == "trademark" for x in d["items"])


def test_corporate_graph_has_center_and_edges():
    d = CLIENT.get("/v1/entities/vn-core-01/corporate-graph?limit=30").json()
    assert d["center"]["uid"] == "vn-core-01"
    assert len(d["nodes"]) >= 3 and len(d["edges"]) >= 3
    types = {e["relation_type"] for e in d["edges"]}
    assert types <= {"shareholder", "subsidiary", "executive"}


def test_corporate_graph_edges_reference_known_nodes():
    d = CLIENT.get("/v1/entities/vn-core-01/corporate-graph?limit=30").json()
    uids = {n["uid"] for n in d["nodes"]}
    for e in d["edges"]:
        assert e["src_uid"] in uids or e["dst_uid"] in uids


def test_person_nodes_have_names():
    d = CLIENT.get("/v1/entities/vn-core-01/corporate-graph?limit=30").json()
    persons = [n for n in d["nodes"] if n["type"] == "person"]
    assert persons, "no person nodes in graph"
    assert all(p["name"] for p in persons)


def test_unknown_entity_404():
    for p in ("legal-cases", "penalties", "ip-assets", "corporate-graph"):
        r = CLIENT.get(f"/v1/entities/nope/{p}")
        assert r.status_code == 404


def test_pagination_bounds():
    d = CLIENT.get("/v1/entities/vn-core-01/ip-assets?page=1&size=2").json()
    assert len(d["items"]) <= 2 and d["size"] == 2
