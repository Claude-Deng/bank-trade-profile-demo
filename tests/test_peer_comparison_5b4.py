"""B4: peer comparison endpoint must expose a usable, self-consistent benchmark."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def _get(uid, months=12):
    r = client.get("/v1/entities/%s/peer-comparison?months=%d" % (uid, months))
    assert r.status_code == 200, r.text
    return r.json()


def test_core01_has_benchmark():
    d = _get("vn-core-01")
    assert d["available"] is True
    assert d["months"] == 12
    assert d["company"]["export_usd"] > 0
    assert d["industry"]["peer_count"] >= 4
    assert d["industry"]["median_export_usd"] > 0


def test_company_and_median_are_separate_scopes():
    d = _get("vn-core-01")
    # company value is one exporter, median is per-exporter median of the industry
    assert d["company"]["export_usd"] != d["industry"]["median_export_usd"]
    assert d["industry"]["total_export_usd"] >= d["industry"]["median_export_usd"]


def test_metrics_have_sources():
    d = _get("vn-core-01")
    codes = {m["key"] for m in d["metrics"]}
    assert {"export_usd", "markets", "products", "risk_events"} <= codes
    assert d["sources"]


def test_window_changes_result():
    a = _get("vn-core-01", 6)
    b = _get("vn-core-01", 12)
    assert a["start"] != b["start"]
    assert a["company"]["export_usd"] <= b["company"]["export_usd"]


def test_unknown_entity_404():
    r = client.get("/v1/entities/nope-0000/peer-comparison")
    assert r.status_code == 404