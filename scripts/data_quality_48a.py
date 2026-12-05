"""4.8-A.1 data-quality validator.

Runs read-only checks against ``GTI_DB`` (default: repository demo.db) and writes
``docs/GTI_4.8_A_DATA_QUALITY_REPORT.md``.
"""
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("GTI_DB") or os.path.join(ROOT, "demo.db")
OUT = os.path.join(ROOT, "docs", "GTI_4.8_A_DATA_QUALITY_REPORT.md")
SCEN = "gti-4.8"


def q(c, sql, args=()):
    return c.execute(sql, args).fetchall()


def one(c, sql, args=()):
    r = c.execute(sql, args).fetchone()
    return r[0] if r else None


def main():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    checks = []

    def add(name, value, ok, detail=""):
        checks.append({"check": name, "value": value, "ok": bool(ok), "detail": detail})

    combos = one(c, "SELECT COUNT(*) FROM (SELECT DISTINCT market_country,hs6,period"
                    " FROM market_import_stats WHERE scenario_id=?)", (SCEN,))
    months = one(c, "SELECT COUNT(DISTINCT period) FROM market_import_stats WHERE scenario_id=?", (SCEN,))
    hs = one(c, "SELECT COUNT(DISTINCT hs6) FROM market_import_stats WHERE scenario_id=?", (SCEN,))
    add("market matrix combinations", combos, combos == 8 * 26 * months, "8 markets x 26 HS6 x months")
    add("matrix months", months, months >= 24, "24 months required for 12v12 growth")
    add("matrix products", hs, hs == 26)

    zero_vn = one(c, """SELECT COUNT(*) FROM (SELECT market_country,hs6,period
        FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3
        HAVING SUM(CASE WHEN origin_country='VN' THEN import_value_usd ELSE 0 END)=0)""", (SCEN,))
    add("combinations without VN exports", zero_vn, zero_vn > 1000, "demand independent of VN footprint")

    sum_bad = one(c, """SELECT COUNT(*) FROM (SELECT market_country,hs6,period,
        SUM(import_value_usd) s FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3)
        WHERE s <= 0""", (SCEN,))
    add("non-positive market totals", sum_bad, sum_bad == 0)

    qty_null = one(c, "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=? AND import_quantity IS NULL", (SCEN,))
    add("rows missing quantity", qty_null, qty_null == 0)

    neg = one(c, "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=? AND (import_value_usd<0 OR import_quantity<0)", (SCEN,))
    add("negative values", neg, neg == 0)

    dup = one(c, """SELECT COUNT(*) FROM (SELECT market_country,hs6,period,origin_country,COUNT(*) n
        FROM market_import_stats WHERE scenario_id=? GROUP BY 1,2,3,4 HAVING n>1)""", (SCEN,))
    add("duplicate market/origin/period rows", dup, dup == 0)

    missing_vn = one(c, """SELECT COUNT(*) FROM (SELECT market_country,hs6,period FROM market_import_stats
        WHERE scenario_id=? GROUP BY 1,2,3 HAVING SUM(CASE WHEN origin_country='VN' THEN 1 ELSE 0 END)=0)""", (SCEN,))
    add("combinations without a VN origin row", missing_vn, missing_vn == 0)

    buyers = one(c, "SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=?", (SCEN,))
    add("buyer purchase rows", buyers, buyers > 1000)
    orphan = one(c, """SELECT COUNT(*) FROM buyer_purchases p LEFT JOIN buyers b ON b.buyer_id=p.buyer_id
        WHERE p.scenario_id=? AND b.buyer_id IS NULL""", (SCEN,))
    add("buyer rows without a buyer entity", orphan, orphan == 0)
    bcountry = one(c, """SELECT COUNT(*) FROM buyer_purchases p JOIN buyers b ON b.buyer_id=p.buyer_id
        WHERE p.scenario_id=? AND b.country_code<>p.destination_country""", (SCEN,))
    add("buyer country != destination", bcountry, bcountry == 0)

    named = one(c, "SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND supplier_identity_status='named_supplier'", (SCEN,))
    unknown = one(c, "SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND supplier_identity_status='unknown_supplier'", (SCEN,))
    add("named supplier rows", named, named > 0)
    add("unknown supplier rows", unknown, unknown > 0, "unknown must stay distinguishable")
    snull = one(c, """SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND supplier_identity_status='named_supplier'
        AND supplier_uid IS NULL""", (SCEN,))
    add("named supplier without entity", snull, snull == 0)
    smismatch = one(c, """SELECT COUNT(*) FROM buyer_purchases p JOIN entities e ON e.entity_id=p.supplier_uid
        WHERE p.scenario_id=? AND p.supplier_identity_status='named_supplier' AND e.country_code<>p.supplier_country""", (SCEN,))
    add("supplier country != entity country", smismatch, smismatch == 0)
    unull = one(c, """SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND supplier_identity_status='unknown_supplier'
        AND supplier_uid IS NOT NULL""", (SCEN,))
    add("unknown supplier with entity", unull, unull == 0)

    prodnull = one(c, "SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND product_id IS NULL", (SCEN,))
    add("purchases without product id", prodnull, prodnull == 0)

    over = one(c, """SELECT COUNT(*) FROM (SELECT p.destination_country m, p.hs6 h, p.period t,
        SUM(p.purchase_amount_usd) s,
        (SELECT SUM(import_value_usd) FROM market_import_stats m2 WHERE m2.scenario_id=?
          AND m2.market_country=p.destination_country AND m2.hs6=p.hs6 AND m2.period=p.period) cap
        FROM buyer_purchases p WHERE p.scenario_id=? GROUP BY 1,2,3) WHERE s > cap + 0.01""", (SCEN, SCEN))
    add("purchases above market value", over, over == 0)

    cat = one(c, "SELECT COUNT(*) FROM products WHERE product_category IS NOT NULL AND product_category<>''")
    add("products with category", cat, cat == 26)
    cat_null = one(c, "SELECT COUNT(*) FROM products WHERE material IS NULL OR application IS NULL")
    add("products missing material/application", cat_null, cat_null == 0)

    cp_bad = one(c, "SELECT COUNT(*) FROM company_products WHERE status IS NULL OR status NOT IN ('observed_export','observed_import','capability_inferred')")
    add("company_products with invalid status", cp_bad, cp_bad == 0)

    prov_bad = one(c, """SELECT COUNT(*) FROM buyer_purchases WHERE scenario_id=? AND provenance IS NULL""", (SCEN,))
    add("buyer rows without provenance", prov_bad, prov_bad == 0)

    bad_period = one(c, "SELECT COUNT(*) FROM market_import_stats WHERE scenario_id=? AND (period NOT GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]')", (SCEN,))
    add("invalid period format", bad_period, bad_period == 0)

    passed = sum(1 for x in checks if x["ok"])
    lines = ["# GTI 4.8-A.1 — Data Quality Report", "",
             "Database: `%s`  " % DB,
             "Scenario: `%s`  " % SCEN,
             "Checks: **%d passed / %d total**" % (passed, len(checks)), "",
             "| # | Check | Value | Result | Note |", "|---|---|---|---|---|"]
    for i, ch in enumerate(checks, 1):
        lines.append("| %d | %s | %s | %s | %s |" % (
            i, ch["check"], ch["value"], "PASS" if ch["ok"] else "FAIL", ch["detail"] or ""))
    lines += ["", "## Unresolved / limitations", "",
              "- The demo dataset only contains company entities for VN and CN; named suppliers can therefore",
              "  only be drawn from those two countries. Purchases whose origin is DE/US/JP/KR/TW/IN/TH/MY/ID",
              "  are retained as `unknown_supplier` instead of inventing an entity.",
              "- `exact_product` remains explicitly unavailable (`exact_product_available=false`); peer levels",
              "  start at HS6 and every HS6 code is synthetic.",
              "- Buyer purchases are a procurement sample, so they reconcile against the market total only as",
              "  an upper bound (`sum(purchases) <= market value`), not as a full population."]
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(json.dumps({"checks": len(checks), "passed": passed,
                      "failed": [c["check"] for c in checks if not c["ok"]]}, ensure_ascii=False))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
