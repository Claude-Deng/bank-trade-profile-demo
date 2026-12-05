"""Data consistency assertions for GTI Demo 1.2.

Every check reads the database, not the documentation: a claim that the demo makes
on screen must be reproducible from trade_records / bl_records / entities.

Run with the server optional (this file opens demo.db directly):
    python tests/test_core_consistency.py
"""
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from gti.datasets import core_demo, vn_demo  # noqa: E402

DB = os.environ.get("GTI_DB", os.path.join(ROOT, "demo.db"))
# work on a throwaway copy: this suite rebuilds core data, which must never
# touch the live demo database.
import shutil
import tempfile

_TMP = tempfile.mkdtemp(prefix="gti-core-")
_COPY = os.path.join(_TMP, "demo.db")
shutil.copyfile(DB, _COPY)
con = sqlite3.connect(_COPY)
con.row_factory = sqlite3.Row
PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (("  " + str(detail)) if not cond else ""))


def q(sql, *args):
    return con.execute(sql, args).fetchall()


def one(sql, *args):
    return con.execute(sql, args).fetchone()


def exports(eid, start=None, end=None):
    sql = "SELECT month, SUM(amount_usd) v FROM trade_records WHERE entity_id=? AND direction='export'"
    args = [eid]
    if start:
        sql += " AND month>=?"
        args.append(start)
    if end:
        sql += " AND month<=?"
        args.append(end)
    sql += " GROUP BY month ORDER BY month"
    return {r["month"]: r["v"] for r in con.execute(sql, args)}


def imports(eid):
    return {r["month"]: r["v"] for r in con.execute(
        "SELECT month, SUM(amount_usd) v FROM trade_records WHERE entity_id=? AND direction='import' "
        "GROUP BY month", (eid,))}


def share(part, total):
    return part / total if total else 0.0


# ---------------------------------------------------------------- CORE01
x = exports("CORE01")
months = list(x)
first, last = x[months[0]], x[months[-1]]
ratio = last / first if first else 0
check("CORE01 36 months of exports", len(months) == 36, len(months))
check("CORE01 compounds ~3.5%/month", 2.4 <= ratio <= 4.4, round(ratio, 2))
au = {m: v for m, v in x.items() if m >= "2025-07"}
au_rows = one("SELECT COUNT(*) c FROM trade_records WHERE entity_id='CORE01' "
              "AND direction='export' AND partner_country='AU' AND month>='2025-07'")
check("CORE01 Australia appears from Jul 2025", au_rows["c"] >= 6, au_rows["c"])

# ---------------------------------------------------------------- CORE02
x = exports("CORE02")
us = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE02' "
         "AND direction='export' AND partner_country='US'")["v"]
total = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE02' "
            "AND direction='export'")["v"]
check("CORE02 US share ~68%", 0.60 <= share(us, total) <= 0.76, round(share(us, total), 3))
pre, shock = x["2025-05"], x["2025-06"]
drop = 1 - share(shock, pre)
check("CORE02 Jun-2025 tariff month cuts 40-65%", 0.40 <= drop <= 0.65, round(drop, 3))

# ---------------------------------------------------------------- CORE03
eu = ("DE", "NL", "IT")
early = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE03' AND direction='export' "
            "AND partner_country IN ('DE','NL','IT') AND month<='2024-06'")["v"]
early_all = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE03' "
                "AND direction='export' AND month<='2024-06'")["v"]
late = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE03' AND direction='export' "
           "AND partner_country IN ('DE','NL','IT') AND month>='2024-07'")["v"]
late_all = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE03' "
               "AND direction='export' AND month>='2024-07'")["v"]
s1, s2 = share(early, early_all), share(late, late_all)
check("CORE03 EU share rises by >=12pp", s2 - s1 >= 0.12, (round(s1, 3), round(s2, 3)))
check("CORE03 late EU share ~53%", 0.44 <= s2 <= 0.62, round(s2, 3))

# ---------------------------------------------------------------- CORE04
x = exports("CORE04")
drop = 1 - share(x["2025-08"], x["2025-07"])
check("CORE04 Aug-2025 drop 45-65%", 0.45 <= drop <= 0.65, round(drop, 3))
lost = one("""SELECT COUNT(*) c FROM bl_records bl JOIN buyers b ON b.buyer_id=bl.importer_id
              WHERE bl.entity_id='CORE04' AND b.name='Gulf Coast Seafood LLC' AND bl.declaration_date>='2025-08'""")["c"]
check("CORE04 main US buyer stops after the shock", lost == 0, lost)
imp = imports("CORE04")
before = sum(v for m, v in imp.items() if "2025-05" <= m <= "2025-07")
after = sum(v for m, v in imp.items() if "2025-08" <= m <= "2025-10")
check("CORE04 raw-material imports fall with the shock", after < before * 0.75, (round(before), round(after)))

# ---------------------------------------------------------------- CORE05
rows = q("""SELECT b.name, SUM(bl.amount_usd) v FROM bl_records bl
            JOIN buyers b ON b.buyer_id=bl.importer_id
            WHERE bl.entity_id='CORE05' GROUP BY b.name ORDER BY v DESC""")
bl_total = sum(r["v"] for r in rows)
exp_total = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE05' AND direction='export'")["v"]
top = share(rows[0]["v"], bl_total) if rows else 0
top3 = share(sum(r["v"] for r in rows[:3]), bl_total) if rows else 0
check("CORE05 exactly three buyers have B/L", len(rows) == 3, len(rows))
check("CORE05 largest buyer ~46% of exports", 0.40 <= share(rows[0]["v"], exp_total) <= 0.52,
      round(share(rows[0]["v"], exp_total), 3))
check("CORE05 top three ~82% of exports", 0.76 <= share(sum(r["v"] for r in rows[:3]), exp_total) <= 0.88,
      round(share(sum(r["v"] for r in rows[:3]), exp_total), 3))

# ---------------------------------------------------------------- CORE06
x = exports("CORE06")
check("CORE06 first month Jun 2025", list(x)[0] == "2025-06", list(x)[0])
check("CORE06 seven months", len(x) == 7, len(x))
check("CORE06 stays small", max(x.values()) < 500_000, round(max(x.values())))

# ---------------------------------------------------------------- CORE07
imp = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE07' AND direction='import'")["v"]
allv = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE07'")["v"]
check("CORE07 imports ~38% of value", 0.32 <= share(imp, allv) <= 0.44, round(share(imp, allv), 3))
cn = one("SELECT SUM(amount_usd) v FROM trade_records WHERE entity_id='CORE07' AND direction='import' "
         "AND partner_country='CN'")["v"]
check("CORE07 China supplies ~61%", 0.54 <= share(cn, imp) <= 0.68, round(share(cn, imp), 3))

# ---------------------------------------------------------------- CORE08
check("CORE08 has no trade records",
      one("SELECT COUNT(*) c FROM trade_records WHERE entity_id='CORE08'")["c"] == 0)
check("CORE08 has no B/L",
      one("SELECT COUNT(*) c FROM bl_records WHERE entity_id='CORE08'")["c"] == 0)
check("CORE08 still has an identity",
      one("SELECT COUNT(*) c FROM entity_identifiers WHERE entity_uid='vn-core-08'")["c"] >= 1)

# ---------------------------------------------------------------- cross-cutting
cities = {
    "San Jose": "US", "Düsseldorf": "DE", "Tokyo": "JP", "Shenzhen": "CN", "Taipei": "TW",
    "High Point": "US", "Long Beach": "US", "Osaka": "JP", "Foshan": "CN", "Johor": "MY",
    "Hamburg": "DE", "Rotterdam": "NL", "Milan": "IT", "Buon Ma Thuot": "VN", "Bremen": "DE",
    "Houston": "US", "Can Tho": "VN", "Bangkok": "TH", "New York": "US", "Stockholm": "SE",
    "Suzhou": "CN", "Daegu": "KR", "Thu Dau Mot": "VN", "Atlanta": "US", "Munich": "DE",
    "Jinjiang": "CN", "Hai Phong": "VN", "Nagoya": "JP", "Chicago": "US", "Busan": "KR",
}
bad = []
for r in q("SELECT entity_name, city, country_code FROM entities WHERE entity_type='counterparty'"):
    want = cities.get(r["city"])
    if want and want != r["country_code"]:
        bad.append((r["entity_name"], r["city"], r["country_code"], want))
check("counterparty city matches country", not bad, bad[:3])

check("Taiwan supplier stored as TW",
      one("SELECT COUNT(*) c FROM entities WHERE entity_name LIKE 'Taiwan Chip%' AND country_code='TW'")["c"] == 1)
check("TW and SE reference rows exist",
      one("SELECT COUNT(*) c FROM countries WHERE code IN ('TW','SE')")["c"] == 2)

over = one("""SELECT COUNT(*) c FROM bl_records bl WHERE bl.origin_country='VN' AND bl.amount_usd >
              (SELECT COALESCE(SUM(t.amount_usd),0) FROM trade_records t
               WHERE t.entity_id=bl.entity_id AND t.direction='export'
                 AND t.month=substr(bl.declaration_date,1,7) AND t.partner_country=bl.dest_country) * 1.15""")["c"]
check("no B/L exceeds its month's export value", over == 0, over)

check("VN direction vocabulary is lowercase",
      one("SELECT COUNT(*) c FROM trade_records WHERE country_code='VN' "
          "AND direction NOT IN ('export','import')")["c"] == 0)

# ---------------------------------------------------------------- background rules
rows = q("""SELECT e.industry, t.hs_chapter, COUNT(*) n FROM trade_records t
            JOIN entities e ON e.entity_id=t.entity_id
            WHERE e.country_code='VN' AND e.entity_id NOT LIKE 'CORE%' AND t.direction='export'
            GROUP BY e.industry, t.hs_chapter""")
off = [(r["industry"], r["hs_chapter"]) for r in rows
       if r["hs_chapter"] not in vn_demo.INDUSTRY_HS.get(vn_demo.INDUSTRY_ALIASES.get(r["industry"], r["industry"]), [])]
check("background HS chapters fit the industry", not off, off[:5])

rows = q("""SELECT e.industry, t.partner_country, COUNT(*) n FROM trade_records t
            JOIN entities e ON e.entity_id=t.entity_id
            WHERE e.country_code='VN' AND e.entity_id NOT LIKE 'CORE%' AND t.direction='export'
            GROUP BY e.industry, t.partner_country""")
off = []
for r in rows:
    key = vn_demo.INDUSTRY_ALIASES.get(r["industry"], r["industry"])
    allowed = {c for c, _w in vn_demo.INDUSTRY_MARKETS.get(key, [])}
    if allowed and r["partner_country"] not in allowed:
        off.append((r["industry"], r["partner_country"]))
check("background markets fit the industry", not off, off[:5])

bad_import = q("""SELECT e.industry, COUNT(*) n FROM trade_records t
                  JOIN entities e ON e.entity_id=t.entity_id
                  WHERE e.country_code='VN' AND e.entity_id NOT LIKE 'CORE%' AND t.direction='import'
                  GROUP BY e.industry""")
off = [(r["industry"], r["n"]) for r in bad_import
       if vn_demo.INDUSTRY_ALIASES.get(r["industry"], r["industry"]) not in vn_demo.IMPORT_HS]
check("only importing industries import", not off, off[:5])

provs = {r["name_native"] for r in q("SELECT name_native FROM ref_geographies WHERE country_code='VN'")}
named = [r["entity_name"] for r in q("SELECT entity_name FROM entities WHERE country_code='VN' "
                                     "AND entity_id NOT LIKE 'CORE%'")]
clash = [n for n in named if any(p in n for p in provs if p not in ("Hà Nội", "Hải Phòng"))]
check("company names avoid province names", len(clash) == 0, clash[:3])

# ---------------------------------------------------------------- idempotency
before = (one("SELECT COUNT(*) c FROM trade_records")["c"], one("SELECT COUNT(*) c FROM bl_records")["c"])
core_demo.build(con)
after = (one("SELECT COUNT(*) c FROM trade_records")["c"], one("SELECT COUNT(*) c FROM bl_records")["c"])
check("rebuilding core data adds no duplicate rows", before == after, (before, after))

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
