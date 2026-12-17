import re, json, subprocess, pathlib
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[1]
BANNED = re.compile(r"Synthetic demo|Synthetic ID match|合成演示|演示数据|演示主体|演示范围|模拟数据|模拟归类|not real market data|trình diễn", re.I)


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_frontend_shell_has_no_demo_labels():
    html = _read("web/v2/index.html")
    assert "demo-badge" not in html
    assert "Synthetic demo dataset" not in html
    assert "GEI 6.4.0" in html
    assert "GEI_NEUTRAL" in _read("web/v2/i18n.js")
    for f in ("web/v2/app.js", "web/v2/profile.js", "web/v2/viewer.js"):
        s = _read(f)
        assert "Synthetic demo" not in s, f
        assert "合成演示" not in s, f


def test_i18n_visible_values_are_neutral():
    s = _read("web/v2/i18n.js")
    s = s.split("/* GEI 6.4")[0]
    for phrase in ["Synthetic demo dataset", "Synthetic demo data", "Synthetic ID match",
                   "合成演示数据", "演示数据", "演示主体", "演示范围", "模拟归类", "not real market data"]:
        assert phrase not in s, phrase


def test_legacy_pages_neutral():
    html = _read("web/index.html")
    assert "badge-demo" not in html
    js = _read("web/i18n.js")
    for phrase in ["合成演示", "模拟 HS", "模拟数据"]:
        assert phrase not in js, phrase


def test_neutral_helper_runtime():
    js = _read("web/v2/i18n.js")
    harness = r"""
const fs = require("fs");
const vm = require("vm");
const src = fs.readFileSync(process.argv[2], "utf8");
const sandbox = { window: {}, document: { documentElement: { lang: "zh" } }, console };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(src, sandbox);
const N = sandbox.GEI_NEUTRAL;
const out = {
  text: N.text("首次发往 AU：2025-07，另有 6 个月记录。全部数字为合成演示数据。"),
  label: N.label("synthetic"),
  source: N.sourceName("Vietnam synthetic demo dataset (Phase 1)")
};
console.log(JSON.stringify(out));
"""
    harness_path = ROOT / "web" / "v2" / "_neutral_probe.cjs"
    harness_path.write_text(harness, encoding="utf-8")
    try:
        r = subprocess.run(["node", str(harness_path), str(ROOT / "web" / "v2" / "i18n.js")],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    finally:
        harness_path.unlink(missing_ok=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert "合成演示" not in out["text"]
    assert "2025-07" in out["text"]
    assert out["label"] != "synthetic"
    assert "synthetic" not in out["source"].lower()


def test_api_payloads_carry_no_demo_labels():
    import app as app_mod
    client = TestClient(app_mod.app)
    for url in ("/v1/intelligence/overview", "/v1/entities/vn-core-01/advisor?task=executive_brief",
                "/v1/entities/vn-core-01/report", "/v1/countries/VN"):
        r = client.get(url)
        assert r.status_code == 200, url
        body = json.dumps(r.json(), ensure_ascii=False)
        for phrase in ["合成演示", "Synthetic demo", "Synthetic provenance", "synthetic demo data"]:
            assert phrase not in body, (url, phrase)
