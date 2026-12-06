"""GEI 6.3.2 — global context, routing and navigation experience.

These tests lock the behaviours the task book asks for:
country awareness in the overview, honest KPI arithmetic, the unified
country/industry dictionaries, the real search URL, and the global default
for the enterprise register.
"""

import io
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as appmod  # noqa: E402

client = TestClient(appmod.app)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web", "v2")


def ov(country=None):
    query = "?country=" + country if country else ""
    r = client.get("/v1/intelligence/overview" + query)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- context
def test_overview_global_and_country_scope():
    g = ov()
    v = ov("VN")
    assert g["coverage"]["enterprise_count"] == 1138
    assert v["coverage"]["enterprise_count"] == 808
    assert v["coverage"]["enterprise_count"] < g["coverage"]["enterprise_count"]
    assert v["coverage"]["country_count"] == 1
    assert v["coverage"]["people_count"] < g["coverage"]["people_count"]
    assert v["intelligence"]["ip_records"] < g["intelligence"]["ip_records"]


def test_overview_unknown_country_is_404():
    assert client.get("/v1/intelligence/overview?country=ZZ").status_code == 404


def test_kpi_arithmetic_is_honest():
    i = ov()["intelligence"]
    assert i["risk_signals_total"] == (
        i["legal_events"] + i["regulatory_events"] + i["legal_cases"] + i["penalties"]
    )
    assert i["ip_records"] != i["licence_records"]
    assert i["licence_records"] > 0


def test_featured_enterprises_are_filtered_and_scored():
    v = ov("VN")
    feats = v["featured_enterprises"]
    assert len(feats) == 8
    assert {f["country"] for f in feats} == {"VN"}
    assert len({f["score"] for f in feats}) >= 3, "scores must differentiate"
    assert all(0 <= f["score"] <= 100 for f in feats)
    assert all(f["reasons"] for f in feats)


def test_industries_follow_the_country():
    v = ov("VN")
    keys = {i["industry_key"] for i in v["industries"]}
    assert "electronics" in keys
    for it in v["industries"][:5]:
        assert it["label"]["zh"] and it["label"]["en"] and it["label"]["vi"]


# ---------------------------------------------------------------- countries
def test_country_coverage_matches_the_home_kpi():
    payload = client.get("/v1/intelligence/countries").json()
    items = payload["items"]
    assert len(items) == 12
    vn = next(i for i in items if i["code"] == "VN")
    assert vn["entities"] == 808
    assert vn["people"] > 0 and vn["relations"] > 0 and vn["licences"] > 0
    assert vn["label"]["vi"] == "Việt Nam"
    se = next(i for i in items if i["code"] == "SE")
    assert se["label"]["zh"] == "瑞典"


# ---------------------------------------------------------------- events
def test_event_detail_returns_entity_and_provenance():
    ev = ov()["recent_enterprise_events"][0]["event_id"]
    r = client.get("/v1/intelligence/events/" + ev)
    assert r.status_code == 200
    d = r.json()
    assert d["event_id"] == ev
    assert d["entity"]["uid"]
    assert d["title"]["zh"] or d["title"]["en"]
    assert d["provenance"]["source_type"]


def test_event_detail_unknown_is_404():
    assert client.get("/v1/intelligence/events/NOPE").status_code == 404


# ---------------------------------------------------------------- search
def test_unified_search_groups():
    r = client.get("/v1/search/all?q=长江&limit=5")
    assert r.status_code == 200
    d = r.json()
    assert d["companies"] and d["companies"]["items"]
    assert set(d.keys()) >= {"companies", "people", "groups"}
    assert d["companies"]["total"] >= 9


# ---------------------------------------------------------------- register
def test_enterprise_register_defaults_to_global():
    d = client.get("/v1/entities?limit=5").json()
    assert d["total"] == 1138
    assert {i["country_code"] for i in d["items"]} != {"VN"}


def test_enterprise_register_industry_key_filter():
    d = client.get("/v1/entities?industry_key=electronics&limit=20").json()
    assert d["total"] > 0
    assert all(i["industry_label"]["key"] == "electronics" for i in d["items"])


def test_enterprise_register_country_filter():
    d = client.get("/v1/entities?country=VN&limit=20").json()
    assert d["total"] == 808
    assert {i["country_code"] for i in d["items"]} == {"VN"}


# ---------------------------------------------------------------- front end
def test_frontend_has_real_search_route_and_scope_state():
    js = io.open(os.path.join(WEB, "app.js"), encoding="utf-8").read()
    assert "function parseHash" in js
    assert "function renderSearchCenter" in js
    assert "industry_key" in js
    assert "scope-chip" in js
    assert "intelligence/events/" in js


def test_frontend_nav_scrolls_and_map_is_accessible():
    css = io.open(os.path.join(WEB, "app.css"), encoding="utf-8").read()
    assert "overflow-y:auto" in css.replace(" ", "")
    assert ".rail nav" in css
    charts = io.open(os.path.join(WEB, "charts.js"), encoding="utf-8").read()
    assert 'aria-pressed' in charts
    assert 'tabindex' in charts


def test_i18n_has_632_keys_in_three_languages():
    src = io.open(os.path.join(WEB, "i18n.js"), encoding="utf-8").read()
    for key in ('"ov3.scope.global"', '"ov3.kpi.risk"', '"sr.title"', '"cov.col.licences"'):
        assert src.count(key) == 3, key + " must exist in en/vi/zh"
