#!/usr/bin/env python
"""Phase 1.1 — data integrity tests.

    python tests/test_phase1_1.py              # fresh DB + demo.db, no service needed
    GTI_BASE=http://127.0.0.1:8000 python tests/test_phase1_1.py   # adds HTTP cases

The fresh database is built by the real migration runner in a temp directory, so
the first section also proves the schema can be created from nothing. The identity
cases run against small, purpose-built rows rather than the demo dataset: the point
is the rule, not the sample.

Exit code is 1 if any case FAILs (NOT TESTED does not fail the run).
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from gti import db, geo, repo  # noqa: E402

BASE = os.environ.get("GTI_BASE")
DEMO = os.path.join(ROOT, "demo.db")
RESULTS = []

TRUSTED_SRC = ("src_test_registry", "Test business registry", "VN", "registry",
               "company", 0, "identity_verified")
SYN_SRC = ("src_test_synthetic", "Test synthetic feed", "VN", "synthetic",
           "trade", 1, "synthetic")


def case(name, ok, detail=""):
    RESULTS.append((name, ok, detail))


def note(name, detail):
    RESULTS.append((name, None, detail))


# --------------------------------------------------------------------------- db
def make_fresh(tmp):
    path = os.path.join(tmp, "fresh.db")
    env = dict(os.environ, GTI_DB=path, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "migrate.py")],
                          cwd=ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    return path, proc


def seed_source(conn, spec):
    (sid, name, country, stype, cat, synthetic, trust) = spec
    conn.execute("""INSERT INTO data_sources
        (source_id, source_name, source_country, source_type, data_category,
         coverage_period, permission_scope, reliability_status, created_at,
         is_synthetic, trust_level, license_scope, identity_evidence)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (sid, name, country, stype, cat, "2023-01..2025-12",
                  "internal_use_only", "verified" if trust != "synthetic" else "synthetic",
                  "2026-12-05", synthetic, trust, "internal_use_only",
                  "company register extract" if trust != "synthetic" else None))


def seed_entity(conn, uid, name, native, country, source_id, status="synthetic"):
    conn.execute("""INSERT INTO entities
        (entity_id, entity_name, uid, country_code, legal_name, native_name,
         english_name, industry, province, city, source_id, data_status, identity_status)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                 (uid.upper(), name, uid, country, name, native, name,
                  "Manufacturing", "Hanoi", "Hanoi", source_id, status, "none"))


def seed_identifier(conn, uid, country, value, source_id, verified=True, synthetic=0,
                    kind="MST"):
    conn.execute("""INSERT INTO entity_identifiers
        (entity_uid, country_code, identifier_type, identifier_value,
         verification_status, source_id, created_at, synthetic)
        VALUES (?,?,?,?,?,?,?,?)""",
                 (uid, country, kind, value, "verified" if verified else "unverified",
                  source_id, "2026-12-05", synthetic))


def build_scenario(conn):
    """Four entities: synthetic, unverified, trusted, and a same-number neighbour."""
    seed_source(conn, TRUSTED_SRC)
    seed_source(conn, SYN_SRC)
    seed_entity(conn, "t-syn", "Cong ty TNHH Ca phe Phuong Nam",
                "Công ty TNHH Cà phê Phương Nam", "VN", "src_test_synthetic")
    seed_identifier(conn, "t-syn", "VN", "0101234567", "src_test_synthetic", synthetic=1)
    seed_entity(conn, "t-unv", "Cong ty TNHH Ca phe Phuong Bac",
                "Công ty TNHH Cà phê Phương Bắc", "VN", "src_test_synthetic")
    seed_identifier(conn, "t-unv", "VN", "0107654321", "src_test_synthetic",
                    verified=False, synthetic=1)
    seed_entity(conn, "t-ver", "Cong ty TNHH Ca phe Phuong Dong",
                "Công ty TNHH Cà phê Phương Đông", "VN", "src_test_registry")
    seed_identifier(conn, "t-ver", "VN", "0109998887", "src_test_registry", synthetic=0)
    # the same ten digits issued in another country must never resolve to VN
    seed_entity(conn, "t-my", "Phuong Nam Trading Sdn Bhd",
                "Phuong Nam Trading Sdn Bhd", "MY", "src_test_synthetic")
    seed_identifier(conn, "t-my", "MY", "0109998887", "src_test_synthetic", synthetic=1,
                    kind="SSM")
    conn.execute("""INSERT INTO trade_records
        (record_id, entity_id, month, direction, hs_code, partner_country,
         currency, amount_original, amount_usd, source_id, data_status)
        VALUES ('T-1','t-ver','2025-01','export','8471','US','USD',1000,1000,
                'src_test_registry','source_verified')""")
    conn.commit()


def test_fresh(tmp):
    path, proc = make_fresh(tmp)
    ok = proc.returncode == 0 and os.path.getsize(path) > 0
    case("P1.1-00 全新库可由迁移建成", ok, (proc.stdout or proc.stderr).strip().splitlines()[-1:] or "")
    conn = db.connect(path)
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(entities)")}
    case("P1.1-01 entities 有 data_status/identity_status",
         {"data_status", "identity_status"} <= cols)
    src = {r["name"] for r in conn.execute("PRAGMA table_info(data_sources)")}
    case("P1.1-02 data_sources 有 is_synthetic/trust_level/license_scope",
         {"is_synthetic", "trust_level", "license_scope", "identity_evidence"} <= src)
    build_scenario(conn)
    return conn


def search(conn, q, **kw):
    return repo.search(conn, q, **kw)


def test_identity(conn):
    r = search(conn, "0101234567", country="VN")
    top = r["items"][0] if r["items"] else {}
    case("P1.1-03 合成 MST 只能到 synthetic_exact_match",
         top.get("match_type") == "synthetic_exact_match"
         and top["explain_match"]["is_synthetic"] is True
         and top["explain_match"]["identifier_verified"] is False,
         top.get("match_type", "none"))

    r = search(conn, "0107654321", country="VN")
    types = [i["match_type"] for i in r["items"]]
    case("P1.1-04 未验证 MST 不产生任何 exact 档",
         "verified_exact" not in types and "synthetic_exact_match" not in types,
         ",".join(types) or "no rows")

    r = search(conn, "0109998887", country="VN")
    top = r["items"][0] if r["items"] else {}
    case("P1.1-05 可信来源的已验证 MST 才给 verified_exact",
         top.get("uid") == "t-ver" and top.get("match_type") == "verified_exact"
         and top["explain_match"]["identifier_verified"] is True,
         "%s/%s" % (top.get("uid"), top.get("match_type")))

    r = search(conn, "0109998887", country="MY")
    uids = [i["uid"] for i in r["items"]]
    case("P1.1-06 跨国同号不误配", "t-ver" not in uids, ",".join(uids) or "no rows")

    r = search(conn, "Phuong Nam", country="VN")
    types = {i["match_type"] for i in r["items"]}
    case("P1.1-07 名称相似不产生 exact 档",
         "verified_exact" not in types and "synthetic_exact_match" not in types,
         ",".join(sorted(types)) or "no rows")

    r = search(conn, "Ca phe Phuong", country="VN")
    uids = [i["uid"] for i in r["items"]]
    case("P1.1-08 同名/近名不自动合并",
         len(uids) == len(set(uids)) and len(uids) >= 2, ",".join(uids))

    prof = repo.entity(conn, "t-ver")
    case("P1.1-09 画像带来源与可信度",
         bool(prof["sources"]) and prof["sources"][0]["source_id"] == "src_test_registry"
         and prof["sources"][0]["trust_level"] == "identity_verified",
         json.dumps(prof["sources"][0], ensure_ascii=False)[:120])
    case("P1.1-10 画像带 data_status 与 identity_status",
         prof["data_status"] == "synthetic" and prof["identity_status"] in
         ("verified", "synthetic_match", "unverified", "none"),
         "%s/%s" % (prof["data_status"], prof["identity_status"]))

    prof = repo.entity(conn, "t-syn")
    case("P1.1-11 合成主体的标识符标记 synthetic",
         any(i["synthetic"] for i in prof["identifiers"]),
         str([i["synthetic"] for i in prof["identifiers"]]))


def test_demo():
    if not os.path.exists(DEMO):
        note("P1.1-12 demo.db 分页", "NOT TESTED (no demo.db)")
        return
    conn = db.connect(DEMO)
    conn.execute("SELECT 1")
    r = search(conn, "ca phe", country="VN", limit=2, offset=2)
    ok = len(r["items"]) <= 2 and r["limit"] == 2 and r["offset"] == 2 and r["total"] > 2
    case("P1.1-12 搜索分页 limit/offset/total", ok,
         "total=%s got=%s" % (r["total"], len(r["items"])))

    r = search(conn, "ca phe", country="VN", limit=5, match_type="verified_exact")
    case("P1.1-13 合成库不存在 verified_exact",
         r["total"] == 0, "total=%s" % r["total"])

    ent = repo.entity(conn, "vn-0001")
    case("P1.1-14 演示主体标注 synthetic 且身份为 synthetic_match",
         ent["data_status"] == "synthetic" and ent["identity_status"] == "synthetic_match",
         "%s/%s" % (ent["data_status"], ent["identity_status"]))

    fx = repo.fx(conn, "USD", "VND")
    case("P1.1-15 合成汇率标注 synthetic", fx["synthetic"] is True and len(fx["rates"]) > 0,
         str(len(fx["rates"])))

    cov = repo.coverage(conn)
    by = {row["country_code"]: row for row in cov}
    case("P1.1-16 覆盖度按国家统计且未接入国家无行",
         "MY" not in by or by["MY"]["with_trade"] == 0,
         "MY=%s" % (by.get("MY", {}).get("with_trade")))


def http(path, expect=200):
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except ValueError:
            return exc.code, None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def test_http():
    if not BASE:
        note("P1.1-17 接口分页与 explain", "NOT TESTED (set GTI_BASE to run HTTP cases)")
        note("P1.1-18 V1 回归", "NOT TESTED (set GTI_BASE to run HTTP cases)")
        return
    st, data = http("/v1/entities/search?q=9772327883&country=VN")
    ok = (st == 200 and data["total"] >= 1 and "explain_match" in data["items"][0]
          and data["items"][0]["match_type"] == "synthetic_exact_match"
          and data["limit"] == 10 and data["offset"] == 0)
    case("P1.1-17 接口分页与 explain_match 齐全", ok, "status=%s" % st)

    st1, meta = http("/api/meta")
    st2, ents = http("/api/entities?limit=5")
    st3, _ = http("/api/entities/vn-0001", expect=404)
    st4, _ = http("/api/resolve?q=%E9%95%BF%E6%B1%9F")
    ok = (st1 == 200 and meta["dataset"]["entities"] == 300
          and st2 == 200 and ents["total"] == 300
          and st3 == 404 and st4 == 200)
    case("P1.1-18 V1 回归（CN 计数/名录/越企 404/解析）", ok,
         "meta=%s entities=%s vn=%s resolve=%s" % (
             meta["dataset"]["entities"] if st1 == 200 else st1,
             ents["total"] if st2 == 200 else st2, st3, st4))


def main():
    tmp = tempfile.mkdtemp(prefix="gti-test-")
    try:
        conn = test_fresh(tmp)
        test_identity(conn)
        conn.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    test_demo()
    test_http()

    passed = sum(1 for _, ok, _ in RESULTS if ok is True)
    failed = sum(1 for _, ok, _ in RESULTS if ok is False)
    skipped = sum(1 for _, ok, _ in RESULTS if ok is None)
    for name, ok, detail in RESULTS:
        label = "PASS" if ok is True else "FAIL" if ok is False else "NOT TESTED"
        print("%-4s %-46s %s" % (label, name, detail))
    print("\n%d passed, %d failed, %d not tested" % (passed, failed, skipped))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
