"""GEI 6.2-A — enterprise overview window, tab wiring and navigation hygiene."""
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


def test_ten_windows_in_fixed_order():
    src = web("profile.js")
    order = ["overview", "profile", "ownership", "people", "group", "graph",
             "legal", "ip", "licences", "trade"]
    pos = [src.index('["%s"' % k) for k in order]
    assert pos == sorted(pos), "tabs must follow the 10-window order"
    assert '["overview"' in src and 'T("tab.overview")' in src


def test_overview_is_default_and_has_content():
    src = web("profile.js")
    assert '"overview"' in src and 'location.hash.split("/")[3] || "overview"' in src
    assert "function overviewPane(" in src
    for key in ["ov.kpi.related", "ov.kpi.events", "ov.recent", "ov.relations"]:
        assert key in src


def test_graph_tab_is_reachable():
    src = web("profile.js")
    assert "graph: graphSection" in src, "graph pane must be registered in PANES"
    assert 'id = "tab-graph"' in src


def test_no_duplicate_subtabs_on_risk_and_monitor():
    src = web("app.js")
    assert 'subtab${t === sub' not in src, "left navigation already covers risk/monitor subpages"


def test_overview_i18n_in_three_languages():
    src = web("i18n.js")
    assert '"tab.overview"' in src
    assert src.count('"ov.kpi.related"') >= 3
    assert src.count('"ov.recent"') >= 3


@pytest.mark.parametrize("path", [
    "/v1/risk/overview", "/v1/trade/overview", "/v1/persons?limit=3", "/v1/groups?limit=3",
])
def test_directory_endpoints(path):
    r = client.get(path)
    assert r.status_code == 200, path


def test_advisor_six_sections():
    r = client.get("/v1/entities/vn-core-01/advisor?task=executive_brief")
    assert r.status_code == 200
    sections = r.json()["sections"]
    names = [s.get("key") or s.get("name") for s in sections]
    for k in ["fact", "finding", "risk", "hyp", "rec", "gap"]:
        assert k in names
