"""GEI 6.3 - Global Intelligence Overview (aggregate API + frontend wiring)."""
import io
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402

import app as appmod  # noqa: E402

client = TestClient(appmod.app)


def web(name):
    return io.open(os.path.join(ROOT, "web", "v2", name), encoding="utf-8").read()


@pytest.fixture(scope="module")
def ov():
    r = client.get("/v1/intelligence/overview")
    assert r.status_code == 200
    return r.json()


def test_coverage_counts_come_from_tables(ov):
    cov = ov["coverage"]
    assert cov["enterprise_count"] > 1000
    assert cov["country_count"] >= 2
    assert cov["people_count"] > 3000
    assert cov["relationship_count"] > 6000
    assert cov["group_count"] >= 100


def test_intelligence_counts_are_split_by_kind(ov):
    intel = ov["intelligence"]
    assert intel["ownership_records"] > 4000
    assert intel["management_records"] > 5000
    assert intel["legal_events"] > 0
    assert intel["regulatory_events"] > 0
    assert intel["ip_records"] > 3000
    assert intel["licence_records"] > 2000


def test_geography_and_industries(ov):
    geo = ov["geography"]
    assert len(geo) >= 5 and "code" in geo[0] and geo[0]["entities"] > 0
    inds = ov["industries"]
    assert 1 <= len(inds) <= 10 and inds[0]["entities"] > 0


def test_featured_enterprises_ranked_by_completeness(ov):
    feat = ov["featured_enterprises"]
    assert len(feat) == 8
    dims = [f["dimensions"] for f in feat]
    assert dims == sorted(dims, reverse=True)
    assert all(f["uid"] for f in feat)


def test_groups_relationships_risks_events(ov):
    assert ov["featured_groups"] and ov["featured_groups"][0]["members"] >= 2
    assert ov["relationship_highlights"]
    assert ov["risk_highlights"], "judicial/admin events must be surfaced"
    assert ov["recent_enterprise_events"]
    assert ov["ai_highlights"]


def test_data_quality_marks_synthetic(ov):
    dq = ov["data_quality"]
    assert dq["synthetic_data"] is True
    assert dq["coverage_notes"]


def test_frontend_renders_nine_modules_and_no_trade_first():
    src = web("app.js")
    for marker in ["ov3.kpi.enterprises", "ov3.map.title", "ov3.ind.title", "ov3.feat.title",
                   "ov3.rel.title", "ov3.group.title", "ov3.risk.title", "ov3.recent.title", "ov3.ai.title"]:
        assert marker in src, marker
    dash = src[src.index("async function renderDashboard"):src.index("async function renderCompanies")]
    assert "trade_flow" not in dash and "by_country" not in dash, "home must not reuse the trade dashboard payload"
    assert "/intelligence/overview" in dash


def test_overview_i18n_three_languages():
    src = web("i18n.js")
    for key in ["ov3.title", "ov3.kpi.enterprises", "ov3.map.title", "ov3.ai.title", "ov3.note"]:
        assert src.count('"%s"' % key) >= 3, key
