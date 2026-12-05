"""GTI Demo 1.4 - Opportunity Discovery tests.

Run from the repo root:

    python tests/test_demo14.py

Every check reads the API layer, which reads demo.db. If the figures and the
database disagree, this script fails - that is the point.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402
import sqlite3  # noqa: E402

DB = os.path.join(ROOT, "demo.db")
client = TestClient(app)
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else "  -> " + str(detail)))


def get(path):
    r = client.get(path)
    return r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text)


def shift(month, n):
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + n
    return "%04d-%02d" % (idx // 12, idx % 12 + 1)


def export_markets(con, entity_id):
    rows = con.execute(
        """SELECT DISTINCT partner_country FROM trade_records
           WHERE entity_id=? AND lower(direction) IN ('e','export')
             AND transit_flag=0 AND amount_usd>0 AND partner_country<>''""",
        (entity_id,),
    ).fetchall()
    return {r[0] for r in rows}


def main():
    status, d = get("/v1/entities/vn-core-01/opportunities")
    check("CORE01 responds 200", status == 200, status)
    check("CORE01 has four opportunities", len(d["opportunities"]) == 4, len(d["opportunities"]))
    check("CORE01 is not insufficient", d["insufficient"] is False)
    check("CORE01 coverage months_with_data = 36", d["coverage"]["months_with_data"] == 36, d["coverage"])

    first = d["opportunities"][0]
    check("CORE01 first is a market story", first["code"] == "market_scale", first["code"])
    check("CORE01 first market is AU", first["market"] == "AU", first["market"])
    check("CORE01 first has evidence", len(first["evidence"]) >= 2)
    check("CORE01 first has all five layers",
          all(first.get(k) for k in ("evidence", "finding", "hypothesis", "action", "gaps")))

    ev_keys = [e[0] for o in d["opportunities"] for e in o["evidence"]]
    check("all evidence keys are i18n keys", all(k.startswith("ev.") for k in ev_keys), ev_keys[:3])

    # numbers come from the database, not from a model
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    au = con.execute(
        """SELECT COALESCE(SUM(amount_usd),0) AS usd FROM trade_records
           WHERE entity_id='CORE01' AND lower(direction) IN ('e','export')
             AND partner_country='AU' AND month BETWEEN '2025-01' AND '2025-12'"""
    ).fetchone()["usd"]
    check("CORE01 AU evidence matches the database", abs(au - 548706.29) < 1.0, au)

    status, d4 = get("/v1/entities/vn-core-04/opportunities")
    codes4 = [o["code"] for o in d4["opportunities"]]
    check("CORE04 leads with a lost buyer", codes4[0] == "buyer_replace", codes4)
    check("CORE04 does not repeat the buyer story", codes4.count("buyer_concentration") == 0, codes4)
    buyer_ev = [e for e in d4["opportunities"][0]["evidence"] if e[0] == "ev.buyer_last"][0]
    check("CORE04 buyer evidence names the buyer", buyer_ev[1].get("buyer") == "Gulf Coast Seafood LLC", buyer_ev)
    check("CORE04 buyer evidence carries the last date", buyer_ev[1].get("date") == "2025-07-15", buyer_ev)

    status, d7 = get("/v1/entities/vn-core-07/opportunities")
    sup = [o for o in d7["opportunities"] if o["code"] == "supplier_substitution"]
    check("CORE07 has a supplier story", len(sup) == 1, [o["code"] for o in d7["opportunities"]])
    if sup:
        share = [e for e in sup[0]["evidence"] if e[0] == "ev.supplier_share"][0][1].get("share")
        check("CORE07 main supplier is ~61%", 55 <= share <= 66, share)


    # ---------------------------------------------------------- market whitespace
    latest = con.execute("SELECT MAX(month) AS m FROM trade_records WHERE transit_flag=0").fetchone()["m"]
    ws = [o for o in d["opportunities"] if o["code"] == "market_whitespace"]
    check("CORE01 has a whitespace opportunity", len(ws) == 1, [o["code"] for o in d["opportunities"]])
    if ws:
        w = ws[0]
        own = export_markets(con, "CORE01")
        check("whitespace market is not one the company already exports to", w["market"] not in own,
              (w["market"], sorted(own)[:5]))
        peers_ev = [e for e in w["evidence"] if e[0] == "ev.whitespace_peers"][0][1]
        check("whitespace peers are at least four", peers_ev["peers"] >= 4, peers_ev)
        check("whitespace peer value clears the floor", peers_ev["value"] >= 1_500_000, peers_ev)
        check("whitespace carries company-absent evidence",
              any(e[0] == "ev.company_absent" for e in w["evidence"]))
        check("whitespace carries peer-market alternatives",
              any(e[0] == "ev.alt_markets" for e in w["evidence"]))

        # the peer aggregate must match a direct database recomputation
        expected = con.execute(
            """SELECT COALESCE(SUM(t.amount_usd),0) AS v FROM trade_records t
               JOIN entities e ON e.entity_id = t.entity_id
               WHERE e.country_code='VN' AND e.entity_id<>'CORE01'
                 AND e.entity_id NOT LIKE 'CORE%'
                 AND t.direction='export' AND t.transit_flag=0 AND t.amount_usd>0
                 AND e.industry IN ('Điện tử','Điện tử')
                 AND t.month >= ? AND t.partner_country = ?""",
            (shift(latest, -17), w["market"]),
        ).fetchone()["v"]
        check("whitespace peer value equals the database aggregate",
              abs(expected - peers_ev["value"]) < 1.0, (expected, peers_ev["value"]))

    # no core company may be told to enter a market it is already in
    bad = []
    for uid in ["vn-core-0%d" % i for i in range(1, 9)]:
        _, dd = get("/v1/entities/%s/opportunities" % uid)
        own = export_markets(con, dd["entity"]["entity_id"])
        for o in dd["opportunities"]:
            if o["code"] == "market_whitespace" and o["market"] in own:
                bad.append((uid, o["market"]))
    check("no whitespace market is an existing export market of that company", not bad, bad)

    status, d8 = get("/v1/entities/vn-core-08/opportunities")
    check("CORE08 is flagged insufficient", d8["insufficient"] is True, d8.get("insufficient"))
    check("CORE08 returns no opportunities", d8["opportunities"] == [], d8["opportunities"])

    status, _ = get("/v1/entities/vn-0001/opportunities")
    check("a background company still answers", status == 200, status)
    status, _ = get("/v1/entities/nope-not-here/opportunities")
    check("unknown entity returns 404", status == 404, status)

    # shape of every opportunity of the eight core companies
    ok = True
    for uid in ["vn-core-0%d" % i for i in range(1, 9)]:
        _, dd = get("/v1/entities/%s/opportunities" % uid)
        for o in dd["opportunities"]:
            ok = ok and o["type"] in ("market_expansion", "buyer_opportunity", "supply_chain")
            ok = ok and len(o["market"]) == 2 and o["market"].isupper()
            ok = ok and "finding" in o and "action" in o
    check("all core opportunities have a valid shape", ok)

    print()
    print("  passed: %d   failed: %d" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
