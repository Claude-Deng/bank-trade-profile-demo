"""Tests for GTI 4.4–4.7 market intelligence, peer intel, opportunity engine and advisor."""
import json
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from gti import peer_intel, opportunity_engine, advisor  # noqa: E402

DB = os.path.join(ROOT, "demo.db")
CHECKS = []


def check(name, fn):
    try:
        fn()
        CHECKS.append((name, True, ""))
    except AssertionError as e:
        CHECKS.append((name, False, str(e) or "assertion failed"))
    except Exception as e:  # noqa: BLE001
        CHECKS.append((name, False, f"{type(e).__name__}: {e}"))


def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def q(c, sql, *a):
    return c.execute(sql, a).fetchall()


def test_products_seeded():
    c = conn()
    n = q(c, "SELECT COUNT(*) n FROM products")[0]["n"]
    assert n >= 20, n
    m = q(c, "SELECT COUNT(*) n FROM market_import_stats")[0]["n"]
    assert m > 10000, m
    b = q(c, "SELECT COUNT(*) n FROM buyer_purchases")[0]["n"]
    assert b > 3000, b


def test_origin_matches_customs():
    c = conn()
    rows = q(c, """SELECT s.market_country AS market, s.period AS month,
                          SUM(s.import_value_usd) AS v
                     FROM market_import_stats s
                    WHERE s.origin_country='VN' AND s.market_country='US'
                      AND s.scenario_id='gti-4.8'
                    GROUP BY s.period""")
    assert rows, "no rows"
    for r in rows:
        own = q(c, """SELECT COALESCE(SUM(t.amount_usd),0) v FROM trade_records t
                        JOIN entities e ON e.entity_id=t.entity_id
                       WHERE e.country_code='VN' AND t.partner_country='US'
                         AND t.hs_code IN (SELECT hs6 FROM products)
                         AND t.month=? AND lower(t.direction) IN ('e','export')
                         AND t.amount_usd>0 AND COALESCE(t.transit_flag,0)=0""", r["month"])[0]["v"]
        assert abs(own - r["v"]) < 0.02, (r["month"], own, r["v"])


def test_product_peers_levels():
    c = conn()
    out = peer_intel.product_peers(c, "vn-core-01")
    assert out["products"], "no products"
    p = out["products"][0]
    lv = p["levels"]
    assert lv["hs6"] <= lv["hs4"] <= lv["hs2"] <= lv["industry"], lv
    assert p["own_usd"] > 0


def test_peers_exclude_self():
    c = conn()
    out = peer_intel.product_peers(c, "vn-core-01")
    for p in out["products"]:
        ids = {x["entity_id"] for x in p["peers"]}
        assert "CORE01" not in ids, p["hs6"]
        assert len(ids) == len(p["peers"]), "duplicate peer rows"


def test_whitespace_codes():
    c = conn()
    out = peer_intel.whitespace(c, "vn-core-01")
    codes = {m["market"]: m["evidence"] for m in out["markets"]}
    assert "US" not in codes, "entered market leaked"
    assert codes.get("CN") in {"A", "B", "C", "D"}, codes


def test_engine_outputs():
    c = conn()
    out = opportunity_engine.discover(c, "vn-core-01")
    assert not out["insufficient"], out
    assert out["opportunities"], "empty"
    for o in out["opportunities"]:
        assert o["confidence_band"] in {"high", "medium", "low"}, o
        assert 0 <= o["opportunity_score"] <= 100, o["opportunity_score"]
        assert o["rule_version"] == opportunity_engine.RULE_VERSION
        assert o["data_gaps"] is not None


def test_engine_differs_by_company():
    c = conn()
    a = opportunity_engine.discover(c, "vn-core-01")
    b = opportunity_engine.discover(c, "vn-core-04")
    ta = [o["opportunity_type"] for o in a["opportunities"]]
    tb = [o["opportunity_type"] for o in b["opportunities"]]
    assert ta != tb or [o["target_market"] for o in a["opportunities"]] != [o["target_market"] for o in b["opportunities"]]


def test_engine_empty_company():
    c = conn()
    out = opportunity_engine.discover(c, "vn-core-08")
    assert out["insufficient"] is True
    assert out["opportunities"] == []


def test_advisor_sections():
    c = conn()
    rep = advisor.advise(c, "vn-core-01", "executive_brief")["sections"]
    keys = [s["key"] for s in rep]
    assert keys == ["fact", "finding", "risk", "hyp", "rec", "gap"], keys
    assert any("no registry or filing verification" in x.lower() for x in rep[0]["lines"]), "facts must disclose unverified provenance"
    assert rep[0]["lines"], "facts empty"


def test_advisor_no_llm():
    c = conn()
    rep = advisor.advise(c, "vn-core-01", "executive_brief")
    assert rep["llm_used"] is False
    assert rep["narrative"] is None


def test_advisor_unknown_entity():
    c = conn()
    assert advisor.advise(c, "nope", "executive_brief") == {}


def test_engine_deterministic():
    c1, c2 = conn(), conn()
    a = opportunity_engine.discover(c1, "vn-core-01")
    b = opportunity_engine.discover(c2, "vn-core-01")
    sa = [(o["opportunity_type"], o["target_market"], o["opportunity_score"]) for o in a["opportunities"]]
    sb = [(o["opportunity_type"], o["target_market"], o["opportunity_score"]) for o in b["opportunities"]]
    assert sa == sb



def _peer_of(uid):
    c = conn()
    return peer_intel.product_peers(c, uid)


def test_peers_follow_company_country():
    vn = _peer_of("vn-core-01")
    cn = _peer_of("cn-e0260")
    assert vn["products"] and cn["products"], "missing products"
    vn_ids = [p["entity_id"] for p in vn["products"][0]["peers"]]
    cn_ids = [p["entity_id"] for p in cn["products"][0]["peers"]]
    assert vn_ids and all(i.startswith("V") for i in vn_ids), vn_ids[:3]
    assert cn_ids and all(i.startswith("E") for i in cn_ids), cn_ids[:3]


def test_exact_product_not_faked():
    out = _peer_of("vn-core-01")
    p = out["products"][0]
    lv = p["levels"]
    assert lv.get("exact_product", 0) == 0
    assert lv.get("exact_product_status") == "unavailable"
    assert peer_intel.EXACT_PRODUCT_AVAILABLE is False
    assert p["levels"]["hs6"] > 0


def main():
    check("products and market stats seeded", test_products_seeded)
    check("origin rows equal customs exports", test_origin_matches_customs)
    check("peer levels nested", test_product_peers_levels)
    check("peers exclude self", test_peers_exclude_self)
    check("whitespace excludes entered markets", test_whitespace_codes)
    check("engine outputs ranked with confidence", test_engine_outputs)
    check("engine differs per company", test_engine_differs_by_company)
    check("empty company insufficient", test_engine_empty_company)
    check("advisor six sections", test_advisor_sections)
    check("advisor falls back without LLM", test_advisor_no_llm)
    check("advisor unknown entity", test_advisor_unknown_entity)
    check("engine deterministic", test_engine_deterministic)
    check("peer country follows company", test_peers_follow_company_country)
    check("exact product not faked", test_exact_product_not_faked)

    ok = sum(1 for _, p, _ in CHECKS if p)
    print(json.dumps({"total": len(CHECKS), "passed": ok, "failed": len(CHECKS) - ok}, ensure_ascii=False))
    for name, p, err in CHECKS:
        if not p:
            print("FAIL", name, "->", err)
    sys.exit(0 if ok == len(CHECKS) else 1)


if __name__ == "__main__":
    main()
