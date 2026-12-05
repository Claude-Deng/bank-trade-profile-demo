"""GTI Demo 1.3 — relationship network.

Checks the API contract that the network view depends on:

* suppliers come from named import-side counterparties, never invented;
* buyers come from bills of lading and carry the B/L count;
* countries stay aggregates and named nodes stay named — the two are never mixed;
* every edge carries a direction and an evidence type;
* an entity with no records has no network at all (an empty network is the honest
  answer, not a made-up one).

Run:  python tests/test_demo13.py
"""

import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("GTI_BASE", "http://127.0.0.1:8000").rstrip("/")
FAILED = []


def check(name, cond, detail=""):
    if cond:
        print("PASS ", name)
    else:
        FAILED.append(name)
        print("FAIL ", name, ("— " + str(detail)) if detail else "")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def network(uid):
    return get("/v1/entities/%s/network" % uid)


def main():
    d = network("vn-core-07")

    check("CORE07 centre carries export/import", d["center"].get("export_usd", 0) > 0
          and d["center"].get("import_usd", 0) > 0, d["center"])
    check("CORE07 summary counts named links", d["summary"]["named_links"] ==
          d["summary"]["suppliers"] + d["summary"]["buyers"], d["summary"])
    check("CORE07 has three named suppliers", d["summary"]["suppliers"] == 3, d["summary"])
    check("CORE07 has two named buyers", d["summary"]["buyers"] == 2, d["summary"])
    check("CORE07 keeps five country nodes", d["summary"]["countries"] == 5, d["summary"])

    codes = sorted({s["code"] for s in d["suppliers"]})
    check("suppliers sit in China/Japan/Korea", codes == ["CN", "JP", "KR"], codes)
    check("every supplier is named", all(s.get("name") for s in d["suppliers"]),
          d["suppliers"])
    check("every supplier is an import flow",
          all(s.get("direction") == "import" for s in d["suppliers"]), d["suppliers"])

    buyer_names = sorted(b["name"] for b in d["buyers"])
    check("buyers are the named B/L buyers",
          buyer_names == ["Midwest Automation LLC", "Nippon Machinery Trading KK"],
          buyer_names)
    check("buyers carry a B/L count", all(b.get("bls", 0) >= 1 for b in d["buyers"]),
          d["buyers"])

    edges = d["edges"]
    kinds = sorted({e["kind"] for e in edges})
    check("edge kinds cover country/supplier/buyer", kinds == ["buyer", "country", "supplier"], kinds)
    check("every edge has a direction", all(e.get("direction") for e in edges),
          [e for e in edges if not e.get("direction")])
    check("every edge names its evidence", all(e.get("evidence") for e in edges),
          [e for e in edges if not e.get("evidence")])
    check("country edges are marked aggregate",
          all(e["aggregate"] for e in edges if e["kind"] == "country"), edges[:1])
    check("named edges are not aggregates",
          all(not e["aggregate"] for e in edges if e["kind"] != "country"), edges[:1])
    check("buyer edges rest on bills of lading",
          all(e["evidence"] == "bill_of_lading" for e in edges if e["kind"] == "buyer"), edges)
    check("supplier edges rest on import declarations",
          all(e["evidence"] == "customs_import" for e in edges if e["kind"] == "supplier"), edges)
    check("buyer edges start at the company",
          all(e["source"] == "center" for e in edges if e["kind"] == "buyer"), edges)
    check("supplier edges point at the company",
          all(e["target"] == "center" for e in edges if e["kind"] == "supplier"), edges)

    total_named = sum(s["usd"] for s in d["suppliers"]) + sum(b["usd"] for b in d["buyers"])
    total_country = sum(p["usd"] for p in d["partners"])
    check("named flows never exceed the customs total", total_named <= total_country + 1,
          (round(total_named, 2), round(total_country, 2)))

    empty = network("vn-core-08")
    check("CORE08 has no suppliers", empty["summary"]["suppliers"] == 0, empty["summary"])
    check("CORE08 has no buyers", empty["summary"]["buyers"] == 0, empty["summary"])
    check("CORE08 has no country nodes", empty["summary"]["countries"] == 0, empty["summary"])
    check("CORE08 has no edges", empty["edges"] == [], empty["edges"])

    try:
        get("/v1/entities/no-such-entity/network")
        check("unknown entity returns 404", False, "no error raised")
    except urllib.error.HTTPError as exc:
        check("unknown entity returns 404", exc.code == 404, exc.code)

    print()
    if FAILED:
        print("%d failed: %s" % (len(FAILED), ", ".join(FAILED)))
        return 1
    print("network checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
