#!/usr/bin/env python
"""Phase 1 API test — hits the running service and prints PASS/FAIL per case.

    python tests/test_phase1_api.py            # expects http://127.0.0.1:8000
    GTI_BASE=http://127.0.0.1:8010 python tests/test_phase1_api.py

No third-party client: urllib only, so the test runs on a bare Python.
"""

import json
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.environ.get("GTI_BASE", "http://127.0.0.1:8000")
DB = os.environ.get("GTI_DB") or os.path.join(ROOT, "demo.db")

results = []


def call(path, expect=200):
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            status, body = resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        status, body = exc.code, exc.read().decode("utf-8")
    try:
        data = json.loads(body)
    except ValueError:
        data = None
    return status, data


def check(name, path, predicate, expect=200):
    status, data = call(path, expect)
    ok = status == expect
    detail = ""
    if ok and predicate is not None:
        try:
            ok = bool(predicate(data))
        except Exception as exc:                       # noqa: BLE001
            ok, detail = False, "predicate error: %s" % exc
    results.append((name, status, expect, ok, detail))
    print("%-5s %-46s %s" % ("PASS" if ok else "FAIL", name, path))
    return data


def sample_identifier(kind):
    con = sqlite3.connect(DB)
    try:
        row = con.execute(
            "SELECT identifier_value, country_code FROM entity_identifiers "
            "WHERE identifier_type=? ORDER BY (verification_status='verified') DESC LIMIT 1",
            (kind,)).fetchone()
    finally:
        con.close()
    return row


def main():
    vn_mst, _ = sample_identifier("MST")
    cn_uscc, _ = sample_identifier("USCC")
    print("service %s | db %s" % (BASE, DB))
    print("sample MST=%s  USCC=%s\n" % (vn_mst, cn_uscc))

    # ---------------- v1 (legacy, must stay CN-only) ----------------
    check("v1 meta is CN-only", "/api/meta",
          lambda d: d["dataset"]["entities"] >= 300 and d["dataset"]["records"] == 30122)
    check("v1 resolve by name", "/api/resolve?q=%E9%95%BF%E6%B1%9F",
          lambda d: d["items"] and d["items"][0]["entity_id"] == "E0004")
    check("v1 entity profile", "/api/entity/E0004",
          lambda d: d["entity"]["id"] == "E0004" and d["profile"]["total_12m"] > 0)
    check("v1 entity with no data", "/api/entity/E0071",
          lambda d: "no_data" in d["flags"])
    check("v1 registry page", "/api/entities",
          lambda d: d["total"] >= 300 and len(d["items"]) == 25)
    check("v1 peers", "/api/peers/E0004", lambda d: d["group"]["n"] >= 4)
    check("v1 hypotheses", "/api/hypotheses/E0004", lambda d: len(d["items"]) >= 3)
    check("v1 drilldown", "/api/drilldown/E0004?month=2026-08",
          lambda d: d["split"]["total_usd"] > 100000 and len(d["records"]) > 0)
    check("v1 shipments", "/api/shipments/E0004", lambda d: len(d["recent"]) > 0)
    check("v1 refuses a VN uid", "/api/entity/vn-0001", None, expect=404)
    check("v1 peers refuses VN uid", "/api/peers/vn-0001", None, expect=404)

    # ---------------- V2 country-aware ----------------
    check("v2 meta", "/v1/meta", lambda d: d["entities"]["total"] >= 1100)
    check("v2 countries (enabled only)", "/v1/countries",
          lambda d: d["count"] == 2 and
          {i["country_code"] for i in d["items"]} == {"CN", "VN"})
    check("v2 countries (all configured)", "/v1/countries?enabled_only=false",
          lambda d: d["count"] == 7)
    check("v2 VN config", "/v1/countries/VN",
          lambda d: d["default_language"] == "vi" and d["default_currency"] == "VND"
          and d["timezone"] == "Asia/Ho_Chi_Minh")
    check("v2 MY config visible but disabled", "/v1/countries/MY",
          lambda d: d["default_currency"] == "MYR" and d["enabled"] is False)
    check("v2 unknown country 404", "/v1/countries/XX", None, expect=404)
    check("v2 TH config visible but disabled", "/v1/countries/TH",
          lambda d: d["enabled"] is False)
    check("v2 coverage", "/v1/coverage",
          lambda d: len(d["items"]) >= 2)
    check("v2 coverage VN", "/v1/coverage?country=VN",
          lambda d: any(i["country_code"] == "VN" and i["entities"] >= 800 for i in d["items"]))
    check("v2 coverage bad country 404", "/v1/coverage?country=ZZ", None, expect=404)

    q = urllib.parse.quote(vn_mst or "")
    check("v2 search by MST -> synthetic_exact_match", "/v1/entities/search?q=" + q,
          lambda d: d["count"] == 1 and d["items"][0]["match_type"] == "synthetic_exact_match")
    check("v2 search same MST, country CN -> no bleed",
          "/v1/entities/search?q=%s&country=CN" % q,
          lambda d: all(i["country_code"] == "CN" for i in d["items"]))
    tone = urllib.parse.quote("May mặc")
    plain = urllib.parse.quote("may mac")
    d1 = check("v2 search with tones", "/v1/entities/search?q=" + tone,
               lambda d: bool(d["items"]))
    d2 = check("v2 search without tones", "/v1/entities/search?q=" + plain,
               lambda d: bool(d["items"]))
    if d1 and d2 and d1["items"] and d2["items"]:
        same = d1["items"][0]["uid"] == d2["items"][0]["uid"]
        results.append(("tone-insensitive ranking", "-", "-", same, ""))
        print("%-5s %-46s %s" % ("PASS" if same else "FAIL",
                                 "tone-insensitive ranking", d1["items"][0]["uid"]))
    check("v2 search empty q rejected", "/v1/entities/search?q=", None, expect=422)
    check("v2 search no hit", "/v1/entities/search?q=zzzqqq",
          lambda d: d["count"] == 0)
    uscc = urllib.parse.quote(cn_uscc or "")
    check("v2 USCC does not match VN entities",
          "/v1/entities/search?q=%s&country=VN" % uscc, lambda d: d["count"] == 0)
    check("v2 entity detail", "/v1/entities/vn-0001",
          lambda d: d["uid"] == "vn-0001"
          and d["coverage"]["months_with_data"] > 0
          and d["coverage"]["months_with_data"] == d["coverage"]["months"])
    check("v2 entity 404", "/v1/entities/nope", None, expect=404)
    check("v2 fx", "/v1/fx?base=USD&quote=VND", lambda d: len(d["rates"]) == 36)
    check("v2 fx unknown currency", "/v1/fx?base=XXX", None, expect=404)

    failed = [r for r in results if not r[3]]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    for name, status, expect, ok, detail in failed:
        print("  FAIL %-40s status=%s expected=%s %s" % (name, status, expect, detail))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
