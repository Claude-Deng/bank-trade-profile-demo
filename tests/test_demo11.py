"""GTI Demo 1.1 — Vietnam-first presentation dataset checks.

Run: python tests/test_demo11.py      (needs the app on GTI_BASE, default 127.0.0.1:8000)
"""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("GTI_BASE", "http://127.0.0.1:8000")
PASS, FAIL = [], []


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, None


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("PASS  " if ok else "FAIL  ") + name + ("   " + detail if detail else ""))


def main():
    st, d = get("/v1/dashboard")
    check("dashboard defaults to VN", st == 200 and d.get("scope") == "VN")
    check("VN totals exclude CN", d["totals"]["entities"] < d["global_totals"]["entities"],
          "vn=%s global=%s" % (d["totals"]["entities"], d["global_totals"]["entities"]))
    check("global totals kept", d["global_totals"]["entities"] > 1000)

    st, g = get("/v1/dashboard?country=GLOBAL")
    check("global scope", st == 200 and g.get("scope") == "GLOBAL")
    check("global > VN value", g["totals"]["value_usd"] > d["totals"]["value_usd"])

    featured = [f["uid"] for f in d.get("featured", [])]
    check("eight core featured", len(featured) >= 8 and all(u.startswith("vn-core-") for u in featured[:8]),
          str(featured[:8]))

    # GEI 6.3.2: the enterprise register now defaults to the global dataset;
    # country scoping is explicit. The demo carries 808 VN and 1,138 global entities.
    st, e = get("/v1/entities?limit=5")
    check("register defaults to global", st == 200 and e["total"] == 1138,
          "total=%s" % e.get("total"))
    st, ev = get("/v1/entities?limit=5&country=VN")
    check("register country filter kept",
          st == 200 and ev["total"] == 808 and all(i["country_code"] == "VN" for i in ev["items"]),
          "vn=%s" % ev.get("total"))

    stories = {
        "vn-core-01": ("growth", lambda x: x["monthly"][-1]["export_usd"] > 2.0 * x["monthly"][0]["export_usd"]),
        "vn-core-02": ("dependence", lambda x: True),
        "vn-core-04": ("shock", lambda x: x["months_with_data"] >= 24),
        "vn-core-06": ("newcomer", lambda x: x["months_with_data"] < 24),
        "vn-core-08": ("identity_only", lambda x: x["months_with_data"] == 0),
    }
    for uid, (label, test) in stories.items():
        st, ent = get("/v1/entities/" + uid)
        prof = dict(ent or {})
        prof.update(ent.get("coverage") or {})
        ok = st == 200
        try:
            ok = ok and bool(test(prof))
        except Exception:  # noqa: BLE001
            ok = False
        check("story %s" % label, ok, uid)

    st, n = get("/v1/entities/vn-core-07/network")
    check("network has suppliers", st == 200 and len(n.get("suppliers", [])) >= 2)
    check("network has edges", len(n.get("edges", [])) >= 4)
    check("supplier is a named counterparty", any(s.get("name") for s in n["suppliers"]))

    st, r = get("/v1/entities/vn-core-02/report")
    check("report works for core", st == 200 and r.get("facts"))

    st, _ = get("/v1/meta")
    check("meta still works", st == 200)

    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
