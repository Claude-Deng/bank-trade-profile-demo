"""GTI 6.0 deep-content layer tests.

These tests pin the contract of the detail tables and the five detail endpoints:
every row that the UI can open must return real, non-empty simulated content.
"""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import app

DB = "demo.db"
client = TestClient(app)


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def test_detail_tables_populated():
    c = conn()
    expect = {
        "entity_profile_ext": 1108,
        "ip_detail": 3292,
        "person_profile_ext": 3500,
        "legal_case_detail": 727,
        "penalty_detail": 270,
        "license_detail": 2042,
    }
    for table, n in expect.items():
        got = c.execute("SELECT COUNT(*) FROM %s" % table).fetchone()[0]
        assert got == n, (table, got, n)


def test_every_ip_asset_has_detail():
    c = conn()
    missing = c.execute(
        "SELECT COUNT(*) FROM ip_assets a LEFT JOIN ip_detail d ON d.ip_id=a.ip_id WHERE d.ip_id IS NULL"
    ).fetchone()[0]
    assert missing == 0


def test_every_case_and_penalty_and_license_has_detail():
    c = conn()
    assert c.execute(
        "SELECT COUNT(*) FROM legal_cases x LEFT JOIN legal_case_detail d ON d.case_id=x.case_id WHERE d.case_id IS NULL"
    ).fetchone()[0] == 0
    assert c.execute(
        "SELECT COUNT(*) FROM penalties x LEFT JOIN penalty_detail d ON d.penalty_id=x.penalty_id WHERE d.penalty_id IS NULL"
    ).fetchone()[0] == 0
    assert c.execute(
        "SELECT COUNT(*) FROM licenses x LEFT JOIN license_detail d ON d.license_id=x.license_id WHERE d.license_id IS NULL"
    ).fetchone()[0] == 0


def test_patent_detail_has_abstract_and_claims():
    c = conn()
    rows = c.execute(
        "SELECT d.abstract_zh, d.claims_n, d.inventors FROM ip_detail d JOIN ip_assets a ON a.ip_id=d.ip_id "
        "WHERE a.ip_type='patent' LIMIT 20"
    ).fetchall()
    assert rows
    for r in rows:
        assert (r["abstract_zh"] or "").strip()
        assert (r["claims_n"] or 0) >= 1
        assert (r["inventors"] or "").strip()


def test_company_profile_has_intro_and_milestones():
    c = conn()
    for eid in ("CORE01", "CORE04", "CORE08"):
        r = c.execute("SELECT intro_zh, milestones FROM entity_profile_ext WHERE entity_id=?", (eid,)).fetchone()
        assert r and r["intro_zh"]
        assert r["milestones"] and r["milestones"].startswith("[")


def test_person_extension_has_education_and_career():
    c = conn()
    r = c.execute(
        "SELECT p.education_zh, p.career_json FROM person_profile_ext p LIMIT 5"
    ).fetchall()
    assert r
    for x in r:
        assert (x["education_zh"] or "").strip()
        assert x["career_json"].startswith("[")


def test_profile_ext_endpoint():
    res = client.get("/v1/entities/vn-core-01/profile-ext")
    assert res.status_code == 200
    body = res.json()
    assert "profile" in body and body["profile"]["intro_zh"]
    assert isinstance(body["profile"]["milestones"], list)


def test_ip_detail_endpoint():
    c = conn()
    ip_id = c.execute("SELECT ip_id FROM ip_assets WHERE entity_id='CORE01' LIMIT 1").fetchone()[0]
    res = client.get("/v1/ip/%s" % ip_id)
    assert res.status_code == 200
    body = res.json()
    assert body["asset"]["ip_id"] == ip_id
    d = body["detail"]
    assert d.get("abstract_zh") or d.get("design_desc_zh") or d.get("goods_zh")


def test_case_penalty_license_detail_endpoints():
    c = conn()
    case_id = c.execute("SELECT case_id FROM legal_cases LIMIT 1").fetchone()[0]
    pen_id = c.execute("SELECT penalty_id FROM penalties LIMIT 1").fetchone()[0]
    lic_id = c.execute("SELECT license_id FROM licenses LIMIT 1").fetchone()[0]
    assert client.get("/v1/legal-cases/%s" % case_id).json()["case"]["case_id"] == case_id
    assert client.get("/v1/penalties/%s" % pen_id).json()["penalty"]["penalty_id"] == pen_id
    assert client.get("/v1/licenses/%s" % lic_id).json()["license"]["license_id"] == lic_id


def test_unknown_detail_ids_return_404():
    assert client.get("/v1/ip/nope").status_code == 404
    assert client.get("/v1/legal-cases/nope").status_code == 404
    assert client.get("/v1/penalties/nope").status_code == 404
    assert client.get("/v1/licenses/nope").status_code == 404


def test_person_page_endpoint_has_extension():
    c = conn()
    uid = c.execute("SELECT person_uid FROM officers LIMIT 1").fetchone()[0]
    res = client.get("/v1/persons/%s" % uid)
    assert res.status_code == 200
    body = res.json()
    assert body["extension"] and body["extension"]["education"]


def test_ip_titles_are_clean():
    c = conn()
    bad = c.execute(
        "SELECT COUNT(*) FROM ip_assets WHERE title LIKE '%外观设计外观设计%' OR title LIKE '%软件软件%' "
        "OR title LIKE '%本发明公开了一种本发明%'"
    ).fetchone()[0]
    assert bad == 0
