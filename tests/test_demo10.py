"""GTI Demo 1.0 API checks (HTTP). Run: python tests/test_demo10.py"""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("GTI_BASE", "http://127.0.0.1:8000")
PASS, FAIL = [], []


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=15) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, None


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ("   " + detail if detail else ""))


def main():
    st, d = get("/v1/dashboard?country=GLOBAL")
    check("dashboard 200", st == 200)
    k = (d or {}).get("totals", {})
    check("dashboard kpis", k.get("entities") >= 1100 and k.get("trade_records") >= 50000,
          "entities=%s records=%s" % (k.get("entities"), k.get("records")))
    check("dashboard corridors 12", len((d or {}).get("by_country", [])) == 12)
    check("dashboard chapters 8", len((d or {}).get("chapters", [])) == 8)
    check("dashboard monthly > 40", len((d or {}).get("monthly", [])) >= 40)

    st, e = get("/v1/entities?limit=5&country=CN")
    check("entities list 200", st == 200 and len((e or {}).get("items", [])) == 5)
    check("entities facets", bool((e or {}).get("facets", {}).get("industries")))
    check("entities industry_en", bool(e["items"][0].get("industry_en")))

    st, ent = get("/v1/entities/vn-0011")
    check("entity 200", st == 200 and ent.get("uid") == "vn-0011")
    check("entity synthetic", ent.get("data_status") == "synthetic")

    st, n = get("/v1/entities/vn-0011/network")
    check("network 200", st == 200)
    check("network center", bool(n.get("center", {}).get("total_usd")))
    check("network partners", len(n.get("partners", [])) > 0)

    st, r = get("/v1/entities/vn-0011/report")
    check("report 200", st == 200)
    for sec in ("facts", "findings", "hypotheses", "recommendations", "gaps"):
        check("report." + sec, isinstance(r.get(sec), list))

    st, _ = get("/v1/entities/nope/report")
    check("report 404", st == 404)
    st, _ = get("/v1/entities/nope/network")
    check("network 404", st == 404)

    st, c = get("/v1/coverage")
    check("coverage 200", st == 200 and bool((c or {}).get("items")))

    try:
        with urllib.request.urlopen(BASE + "/v2/", timeout=15) as resp:
            html = resp.read().decode("utf-8")
        check("v2 shell 200", resp.status == 200 and "Global Enterprise Intelligence" in html and "app.js?v=" in html)
    except Exception as exc:  # noqa: BLE001
        check("v2 shell 200", False, str(exc))

    try:
        with urllib.request.urlopen(BASE + "/", timeout=15) as resp:
            check("v1 still served", resp.status == 200)
    except Exception as exc:  # noqa: BLE001
        check("v1 still served", False, str(exc))

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
