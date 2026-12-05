"""GTI 4.8-C/W2 data quality checks (P1+P2 scope)."""

import sqlite3
import sys

DB = sys.argv[1] if len(sys.argv) > 1 else "demo.db"
con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
checks = []


def check(name, ok, detail=""):
    checks.append((name, ok, detail))


def one(sql, args=()):
    r = con.execute(sql, args).fetchone()
    return r[0] if r else None


n_companies = one("SELECT COUNT(*) FROM entities WHERE entity_type='company'") or 0
check("companies", n_companies > 1000, n_companies)

n_reg = one("SELECT COUNT(*) FROM entity_registration")
check("registration covers companies", n_reg >= n_companies, f"{n_reg}/{n_companies}")

dup_reg = one("SELECT COUNT(*) FROM (SELECT entity_id FROM entity_registration GROUP BY entity_id HAVING COUNT(*)>1)")
check("no duplicate registration", dup_reg == 0, dup_reg)

bad_cap = one("SELECT COUNT(*) FROM entity_registration WHERE capital_usd IS NULL OR capital_usd<=0")
check("capital positive", bad_cap == 0, bad_cap)

sum_bad = one("""
  SELECT COUNT(*) FROM (
    SELECT entity_id FROM shareholders GROUP BY entity_id HAVING ABS(SUM(share_pct)-100)>0.6
  )""")
check("shareholders sum to 100", sum_bad == 0, sum_bad)

self_hold = one("SELECT COUNT(*) FROM shareholders WHERE holder_uid = entity_id")
check("no self holding", self_hold == 0, self_hold)

neg_share = one("SELECT COUNT(*) FROM shareholders WHERE share_pct<=0 OR share_pct>100")
check("share range", neg_share == 0, neg_share)

cap_bad = one("SELECT COUNT(*) FROM shareholders WHERE capital_usd IS NULL")
check("holder capital present", cap_bad == 0, cap_bad)

n_persons = one("SELECT COUNT(*) FROM persons")
check("persons generated", n_persons >= 3000, n_persons)

orp_off = one("SELECT COUNT(*) FROM officers o LEFT JOIN persons p ON p.person_uid=o.person_uid WHERE p.person_uid IS NULL")
check("officers link persons", orp_off == 0, orp_off)

legal_multi = one("""
  SELECT COUNT(*) FROM (
    SELECT entity_id FROM officers WHERE role='legal_rep' GROUP BY entity_id HAVING COUNT(*)>1
  )""")
check("one legal rep per company", legal_multi == 0, legal_multi)

no_legal = one("""
  SELECT COUNT(*) FROM entities e WHERE e.entity_type='company' AND e.entity_id NOT IN (
    SELECT entity_id FROM officers WHERE role='legal_rep') AND e.entity_id LIKE 'CORE%'
  """)
check("core companies have legal rep", no_legal == 0, no_legal)

n_groups = one("SELECT COUNT(DISTINCT group_id) FROM group_members")
check("groups generated", n_groups >= 120, n_groups)

orph_group = one("SELECT COUNT(*) FROM group_members m LEFT JOIN entities e ON e.uid=m.member_uid WHERE e.uid IS NULL")
check("group members resolve", orph_group == 0, orph_group)

core_group = one("SELECT COUNT(*) FROM group_members WHERE member_uid LIKE 'vn-core%'")
check("core companies in groups", core_group >= 8, core_group)

n_lic = one("SELECT COUNT(*) FROM licenses")
check("licenses generated", n_lic >= 1500, n_lic)

bad_lic = one("SELECT COUNT(*) FROM licenses WHERE license_no IS NULL OR license_type IS NULL")
check("license numbers", bad_lic == 0, bad_lic)

expired_flag = one("SELECT COUNT(*) FROM licenses WHERE expires_at IS NOT NULL AND expires_at < '2025-12-31' AND status='expired'")
expired_total = one("SELECT COUNT(*) FROM licenses WHERE expires_at IS NOT NULL AND expires_at < '2025-12-31'")
check("expired status consistent", expired_flag == expired_total, f"{expired_flag}/{expired_total}")

n_changes = one("SELECT COUNT(*) FROM entity_reg_changes")
check("registration changes", n_changes > 5000, n_changes)

bad_change = one("SELECT COUNT(*) FROM entity_reg_changes WHERE change_date IS NULL")
check("change dates", bad_change == 0, bad_change)

failed = [c for c in checks if not c[1]]
for name, ok, detail in checks:
    print(("PASS" if ok else "FAIL"), name, "" if ok else detail)
print(f"\n{len(checks) - len(failed)}/{len(checks)} passed")
sys.exit(1 if failed else 0)
