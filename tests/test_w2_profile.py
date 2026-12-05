"""GTI 4.8 W2 (P1+P2) profile intelligence tests."""

import os
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import app

DB = os.environ.get("GTI_DB", "demo.db")
client = TestClient(app)


def _con():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


@pytest.fixture(scope="module")
def core():
    return "vn-core-01"


def test_registration(core):
    r = client.get(f"/v1/entities/{core}/registration")
    assert r.status_code == 200
    d = r.json()
    reg = d["registration"]
    assert reg["reg_no"]
    assert reg["capital_usd"] > 0
    assert len(d["changes"]) >= 0


def test_shareholders_sum(core):
    d = client.get(f"/v1/entities/{core}/shareholders?size=100").json()
    total = sum(x["share_pct"] for x in d["items"])
    assert 99.0 <= total <= 101.0
    assert all(x["holder_name"] for x in d["items"])
    assert all(x["capital_usd"] is not None for x in d["items"])


def test_officers_roles(core):
    d = client.get(f"/v1/entities/{core}/officers").json()
    roles = {x["role"] for x in d["items"]}
    assert "legal_rep" in roles
    assert all(x["name_zh"] for x in d["items"])


def test_group(core):
    d = client.get(f"/v1/entities/{core}/group").json()
    assert d["group"]["group_name"]
    assert d["group"]["member_count"] >= 2
    assert any(m["relation"] == "parent" for m in d["members"])


def test_licenses(core):
    d = client.get(f"/v1/entities/{core}/licenses").json()
    assert d["total"] >= 2
    assert all(x["license_no"] for x in d["items"])
    assert all(x["status"] in ("valid", "expired") for x in d["items"])


def test_person_page(core):
    off = client.get(f"/v1/entities/{core}/officers").json()
    pid = off["items"][0]["person_uid"]
    d = client.get(f"/v1/persons/{pid}").json()
    assert d["person"]["name_zh"]
    assert d["positions"]
    assert all(p["entity_name"] for p in d["positions"])


def test_group_page(core):
    g = client.get(f"/v1/entities/{core}/group").json()
    gid = g["group"]["group_id"]
    d = client.get(f"/v1/groups/{gid}").json()
    assert d["group"]["member_count"] == len(d["members"])
    assert all(m["entity_name"] for m in d["members"])


def test_unknown_entity():
    assert client.get("/v1/entities/nope/registration").status_code == 404
    assert client.get("/v1/persons/nope").status_code == 404
    assert client.get("/v1/groups/nope").status_code == 404


def test_pagination(core):
    a = client.get(f"/v1/entities/{core}/shareholders?size=2&page=1").json()
    assert len(a["items"]) <= 2
    assert a["page"] == 1
    assert a["total"] >= len(a["items"])


def test_counts_consistent(core):
    d = client.get(f"/v1/entities/{core}/shareholders").json()
    con = _con()
    n = con.execute(
        "SELECT COUNT(*) FROM shareholders s JOIN entities e ON e.entity_id=s.entity_id WHERE e.uid=?",
        (core,),
    ).fetchone()[0]
    assert d["total"] == n


def test_core_companies_have_groups():
    con = _con()
    rows = con.execute(
        "SELECT DISTINCT member_uid FROM group_members WHERE member_uid LIKE 'vn-core%'"
    ).fetchall()
    assert len(rows) >= 8


def test_license_status_semantics():
    con = _con()
    bad = con.execute(
        "SELECT COUNT(*) FROM licenses WHERE expires_at IS NOT NULL AND expires_at < '2025-12-31' AND status <> 'expired'"
    ).fetchone()[0]
    assert bad == 0
