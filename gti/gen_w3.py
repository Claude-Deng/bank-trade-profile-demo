"""Deterministic W3 generator: legal cases, penalties, IP assets, relation edges."""

import hashlib
import sqlite3
from typing import Dict

AS_OF = "2025-12-31"

CAUSES = [
    ("买卖合同纠纷", "sales contract dispute"),
    ("运输合同纠纷", "carriage contract dispute"),
    ("劳动争议", "labour dispute"),
    ("借款合同纠纷", "loan contract dispute"),
    ("知识产权侵权", "IP infringement"),
    ("产品责任纠纷", "product liability"),
]
COURTS = {
    "VN": ["Tòa án Nhân dân Hà Nội", "Tòa án Nhân dân TP HCM", "Tòa án Nhân dân Đà Nẵng"],
    "CN": ["上海市第一中级人民法院", "深圳市中级人民法院", "杭州市中级人民法院"],
    "MY": ["Kuala Lumpur High Court", "Penang Sessions Court"],
    "TH": ["Bangkok Civil Court", "Chiang Mai Provincial Court"],
}
PENALTY = [
    ("税务", "tax", "逾期申报", "late filing"),
    ("海关", "customs", "申报不实", "misdeclaration"),
    ("环保", "environment", "排放超标", "emission exceedance"),
    ("市场监管", "market", "广告违规", "advertising violation"),
    ("安全生产", "safety", "隐患未整改", "unremediated hazard"),
]
IP = [
    ("trademark", "商标", "trademark"),
    ("patent", "专利", "patent"),
    ("software", "软件著作权", "software copyright"),
    ("design", "外观设计", "design patent"),
]


def _h(seed: str) -> int:
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12], 16)


def _pick(seq, seed, n=2):
    h = _h(seed)
    return seq[h % len(seq)]


def _companies(conn):
    return [dict(r) for r in conn.execute(
        "SELECT e.entity_id, e.uid, e.country_code, e.entity_name, e.established_year, r.capital_usd "
        "FROM entities e LEFT JOIN entity_registration r ON r.entity_id=e.entity_id "
        "WHERE e.entity_type='company'"
    ).fetchall()]


def _case(conn, c) -> int:
    h = _h("case" + c["entity_id"])
    if h % 100 >= 42:
        return 0
    n = 1 + (h >> 8) % 2
    rows = 0
    for i in range(n):
        eid = c["entity_id"]
        cid = f"lc-{eid}-{i}"
        cause_zh, cause_en = CAUSES[(h >> (4 * i)) % len(CAUSES)]
        role = ["plaintiff", "defendant", "third"][(h >> (3 * i)) % 3]
        court = COURTS.get(c["country_code"], COURTS["VN"])[(h >> (5 * i)) % len(COURTS.get(c["country_code"], COURTS["VN"]))]
        filed = f"{2020 + (h >> (2 * i)) % 5}-{(h >> (7 * i)) % 12 + 1:02d}-{15 + (h >> 3) % 10}"
        closed = None if (h >> (6 * i)) % 3 else f"{2023 + (h >> 9) % 3}-{(h >> 11) % 12 + 1:02d}-10"
        amount = None if (h >> (8 * i)) % 4 == 0 else round((0.2 + (h % 90) / 10) * 10000, 2)
        status = "closed" if closed else "hearing"
        result = None
        if closed:
            result = ["胜诉", "部分胜诉", "调解", "撤诉"][(h >> 12) % 4]
        conn.execute(
            "INSERT OR REPLACE INTO legal_cases (case_id, entity_id, case_no, cause, role, court, filed_at, closed_at, amount_usd, status, result, source_id, provenance) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (cid, eid, f"({2020 + (h >> 2) % 5}){c['country_code']}{1000 + h % 8000}号", cause_zh, role, court, filed, closed, amount, status, result, "src_syn", "synthetic_generated"),
        )
        rows += 1
        other = ("交易对手", "counterparty")
        conn.execute(
            "INSERT OR REPLACE INTO case_parties (case_id, party_role, party_name, party_uid) VALUES (?,?,?,?)",
            (cid, "opponent", f"{c['country_code']} Counterparty {100 + (h + i) % 900}", None),
        )
    return rows


def _penalty(conn, c) -> int:
    h = _h("pen" + c["entity_id"])
    if h % 100 >= 26:
        return 0
    kind_zh, kind_en, reason_zh, reason_en = PENALTY[h % len(PENALTY)]
    pid = f"pen-{c['entity_id']}"
    conn.execute(
        "INSERT OR REPLACE INTO penalties (penalty_id, entity_id, authority, penalty_type, reason, amount_usd, decided_at, status, source_id, provenance) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (pid, c["entity_id"], kind_zh + "部门", kind_zh, reason_zh, round((1 + h % 40) * 2500.0, 2),
         f"{2021 + h % 5}-{(h >> 4) % 12 + 1:02d}-{(h >> 8) % 27 + 1:02d}", "effective", "src_syn", "synthetic_generated"),
    )
    return 1


def _ip(conn, c) -> int:
    h = _h("ip" + c["entity_id"])
    n = 2 + h % 3
    if c["entity_id"].startswith("CORE"):
        n += 3
    rows = 0
    for i in range(n):
        t_zh, kind_zh, kind_en = IP[(h >> (2 * i)) % len(IP)]
        iid = f"ip-{c['entity_id']}-{i}"
        title = f"{c['entity_name'][:8]}{t_zh}{i + 1}"
        filed = f"{2019 + (h >> (3 * i)) % 6}-{(h >> (5 * i)) % 12 + 1:02d}-0{(h >> 7) % 9 + 1}"
        granted = None if (h >> (6 * i)) % 4 == 0 else f"{2020 + (h >> (3 * i)) % 6}-{(h >> (9 * i)) % 12 + 1:02d}-15"
        status = "granted" if granted else "pending"
        conn.execute(
            "INSERT OR REPLACE INTO ip_assets (ip_id, entity_id, ip_type, title, reg_no, filed_at, granted_at, status, class_no, source_id, provenance) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (iid, c["entity_id"], t_zh, title, f"{t_zh[:1].upper()}{100000 + (h + i) % 800000}", filed, granted, status,
             str((h >> 2) % 45 + 1) if t_zh == "商标" else f"G{(h >> 3) % 20 + 1:02d}", "src_syn", "synthetic_generated"),
        )
        rows += 1
    return rows


def _relations(conn, comps) -> int:
    rows = 0
    for c in comps:
        eid, uid = c["entity_id"], c["uid"]
        for sh in conn.execute(
            "SELECT holder_uid, holder_name, share_pct, since FROM shareholders WHERE entity_id=? AND holder_uid IS NOT NULL AND holder_type='entity'",
            (eid,),
        ).fetchall():
            rid = f"rel-sh-{eid}-{sh['holder_uid']}"
            conn.execute(
                "INSERT OR REPLACE INTO entity_relations (rel_id, src_uid, dst_uid, relation_type, weight, evidence, since, provenance) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (rid, sh["holder_uid"], uid, "shareholder", round(sh["share_pct"] / 100.0, 4), "shareholders", sh["since"], "synthetic_generated"),
            )
            rows += 1
        for off in conn.execute(
            "SELECT person_uid, role, since FROM officers WHERE entity_id=? AND role IN ('chair','legal_rep','gm')", (eid,)
        ).fetchall():
            rid = f"rel-of-{eid}-{off['person_uid']}"
            conn.execute(
                "INSERT OR REPLACE INTO entity_relations (rel_id, src_uid, dst_uid, relation_type, weight, evidence, since, provenance) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (rid, off["person_uid"], uid, "executive", None, off["role"], off["since"], "synthetic_generated"),
            )
            rows += 1
    for gm in conn.execute("SELECT member_uid, parent_uid, relation, share_pct FROM group_members").fetchall():
        if gm["member_uid"] == gm["parent_uid"]:
            continue
        rid = f"rel-gr-{gm['parent_uid']}-{gm['member_uid']}"
        conn.execute(
            "INSERT OR REPLACE INTO entity_relations (rel_id, src_uid, dst_uid, relation_type, weight, evidence, since, provenance) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (rid, gm["parent_uid"], gm["member_uid"], "subsidiary", round((gm["share_pct"] or 0) / 100.0, 4), "group_members", None, "synthetic_generated"),
        )
        rows += 1
    return rows


FORCE_CASES = [
    ("CORE04", "defendant", "买卖合同纠纷", None, None, 386000.0),
    ("CORE01", "plaintiff", "知识产权侵权", "closed", "部分胜诉", 120000.0),
    ("CORE07", "defendant", "运输合同纠纷", "closed", "调解", 54000.0),
]


def _force_cases(conn) -> int:
    n = 0
    for eid, role, cause, closed, result, amount in FORCE_CASES:
        row = conn.execute("SELECT uid, country_code FROM entities WHERE entity_id=?", (eid,)).fetchone()
        if not row:
            continue
        cid = f"lc-{eid}-x"
        conn.execute(
            "INSERT OR REPLACE INTO legal_cases (case_id, entity_id, case_no, cause, role, court, filed_at, closed_at, amount_usd, status, result, source_id, provenance) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (cid, eid, f"(2024){row['country_code']}{2000 + n}号", cause, role, "Tòa án Nhân dân Hà Nội" if row["country_code"] == "VN" else "上海市第一中级人民法院",
             "2024-03-12", "2024-11-20" if closed else None, amount, closed or "hearing", result, "src_syn", "synthetic_generated"),
        )
        n += 1
    return n


def build(conn: sqlite3.Connection = None) -> Dict[str, int]:
    own = conn is None
    if own:
        conn = sqlite3.connect("demo.db")
    conn.row_factory = sqlite3.Row
    comps = _companies(conn)
    cases = sum(_case(conn, c) for c in comps)
    pens = sum(_penalty(conn, c) for c in comps)
    _force_cases(conn)
    ips = sum(_ip(conn, c) for c in comps)
    rels = _relations(conn, comps)
    conn.commit()
    out = {"companies": len(comps), "cases": cases, "penalties": pens, "ip": ips, "relations": rels}
    if own:
        conn.close()
    return out
