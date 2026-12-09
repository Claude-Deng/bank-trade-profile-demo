# -*- coding: utf-8 -*-
"""GTI 6.1 information-architecture tests (enterprise-centric navigation)."""
import io
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402
import app as app_mod  # noqa: E402

client = TestClient(app_mod.app)


def js(name):
    return io.open(os.path.join(ROOT, "web", "v2", name), encoding="utf-8").read()


def test_nav_has_seven_top_groups():
    src = js("app.js")
    block = src[src.index("const NAV = ["):src.index("];", src.index("const NAV = ["))]
    tops = re.findall(r'^\s{4}\{ id: "([a-z]+)", key: "nav\.([a-z]+)"', block, re.M)
    all_ids = [t[0] for t in tops]
    ids = [i for i in all_ids if i != "portal"]
    # 6.1 IA: seven intelligence groups; phase-1 customer service adds one external entrance.
    assert ids == ["overview", "enterprise", "network", "risk", "advisor", "monitor", "coverage"], ids
    assert "portal" in all_ids and 'href: "/portal/"' in block
    children = re.findall(r'children: \[(.*?)\]', block, re.S)
    joined = " ".join(children)
    for h in ["#/enterprises", "#/trade/overview", "#/risk/overview", "#/monitor/watchlist"]:
        assert h in joined, h


def test_entity_profile_has_ten_panes():
    src = js("profile.js")
    block = src[src.index("const PANES = {"):src.index("};", src.index("const PANES = {"))]
    panes = re.findall(r'(\w+): [A-Za-z]', block)
    assert panes == ["overview", "profile", "ownership", "people", "group", "graph",
                     "legal", "ip", "licences", "trade"], panes


def test_legacy_routes_are_mapped():
    src = js("app.js")
    block = src[src.index("const NAVMAP = {"):src.index("};", src.index("const NAVMAP = {"))]
    for old in ["companies", "watchlist", "report", "opportunities"]:
        assert old in block, old


def test_directory_and_risk_endpoints():
    for url in ["/v1/persons?limit=5", "/v1/groups?limit=5", "/v1/risk/overview"]:
        r = client.get(url)
        assert r.status_code == 200, (url, r.status_code)
        assert r.json(), url
    ov = client.get("/v1/risk/overview").json()
    assert ov["totals"]["events"] > 0
    cats = {c["category"] for c in ov.get("categories", [])}
    assert {"legal", "regulatory", "business"} <= cats


def test_trade_endpoints_render():
    ov = client.get("/v1/trade/overview").json()
    assert (ov["totals"].get("value") or ov["totals"].get("value_usd") or 0) > 0
    rec = client.get("/v1/trade/records?limit=50").json()
    assert rec["items"]
    dirs = {i["direction"] for i in rec["items"]}
    assert dirs <= {"export", "import"}, dirs
    for path in ["products", "partners", "buyers", "suppliers", "markets", "trends"]:
        r = client.get("/v1/trade/%s?limit=5" % path)
        assert r.status_code == 200, path
        assert r.json().get("items"), path


def test_risk_subpages():
    for path in ["legal-cases?limit=5", "penalties?limit=5", "relationships?limit=5"]:
        r = client.get("/v1/risk/" + path)
        assert r.status_code == 200, path
    for cat in ["legal", "regulatory", "business"]:
        r = client.get("/v1/risk/events?category=%s&limit=5" % cat)
        assert r.status_code == 200, cat


def test_i18n_has_ia_keys_in_three_languages():
    src = js("i18n.js")
    for key in ["nav.overview", "nav.enterprise", "nav.risk", "nav.monitor",
                "trade.records", "risk.overview", "people.title", "groups.title",
                "monitor.alerts", "tab.group", "tab.people"]:
        assert src.count('"%s"' % key) >= 3, key


def test_entity_profile_tabs_and_deeplink():
    prof = js("profile.js")
    appjs = js("app.js")
    assert "applyTab" in prof
    assert "replaceState" in prof and "PANES[id]" in prof
    r = client.get("/v1/entities/vn-core-01")
    assert r.status_code == 200
    body = r.json()
    assert body["uid"] == "vn-core-01"
