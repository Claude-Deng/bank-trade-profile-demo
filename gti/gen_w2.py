"""Deterministic W2 profile generator (persons, registration, ownership, people, groups, licences)."""

from __future__ import annotations

import hashlib
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

AS_OF = "2025-12-31"
SEED = "gti-w2-2026"

FX = {"VND": 1 / 25_200, "CNY": 0.139, "USD": 1.0, "MYR": 0.223, "THB": 0.029}

LEGAL_FORM = {
    "VN": ("Công ty TNHH", "Công ty Cổ phần", "Công ty TNHH MTV", "Doanh nghiệp tư nhân"),
    "CN": ("有限责任公司", "股份有限公司", "个人独资企业", "合伙企业"),
    "MY": ("Sdn Bhd", "Bhd", "Enterprise", "LLP"),
    "TH": ("Co., Ltd", "Public Co., Ltd", "Partnership", "Sole Proprietorship"),
}

AUTHORITY = {
    "VN": ("Sở Kế hoạch và Đầu tư {p}", "Phòng Đăng ký kinh doanh {p}"),
    "CN": ("{p}市场监督管理局", "{p}行政审批服务局"),
    "MY": ("Suruhanjaya Syarikat Malaysia ({p})", "SSM {p}"),
    "TH": ("Department of Business Development ({p})", "DBD {p}"),
}

SCOPE = {
    "电子": ("生产、销售电子元器件与通信设备；货物进出口", "Manufacture and sale of electronic components and communication equipment; import and export"),
    "机械": ("机械设备及零部件的研发、制造与销售；进出口贸易", "R&D, manufacturing and sale of machinery and parts; trading"),
    "家具": ("家具设计、生产与销售；木材加工；出口贸易", "Furniture design, manufacturing and sale; wood processing; export"),
    "纺织": ("纺织品、服装的生产与销售；面辅料贸易", "Textile and garment manufacturing; fabrics trading"),
    "服装": ("服装设计、生产与销售；品牌运营", "Garment design, manufacturing and sale; brand operations"),
    "食品": ("食品生产、加工与销售；农产品收购", "Food production, processing and sale; agricultural procurement"),
    "水产": ("水产品养殖、加工与出口", "Aquaculture, seafood processing and export"),
    "咖啡": ("咖啡种植、加工与出口；农产品贸易", "Coffee growing, processing and export; agri trading"),
    "塑料": ("塑料制品生产与销售；化工原料贸易", "Plastic products manufacturing; chemical materials trading"),
    "钢铁": ("钢材加工、销售；金属材料贸易", "Steel processing and sale; metal materials trading"),
    "建材": ("建筑材料生产与销售；工程配套", "Building materials production and sale"),
    "农业": ("农产品种植、收购与出口", "Agricultural planting, procurement and export"),
    "化工": ("化工产品生产与销售；危险品经营", "Chemical production and sale; hazardous materials"),
    "医药": ("药品研发、生产与销售；医疗器械经营", "Pharmaceutical R&D, production and sale"),
    "汽车": ("汽车零部件制造与销售；整车贸易", "Auto parts manufacturing; vehicle trading"),
}

LICENSE_TYPES = (
    ("import_export", "进出口经营权", "Import/export licence"),
    ("aeo", "海关高级认证企业", "AEO certificate"),
    ("iso9001", "ISO 9001 质量管理体系", "ISO 9001"),
    ("iso14001", "ISO 14001 环境管理体系", "ISO 14001"),
    ("industry_specific", "行业经营许可", "Industry licence"),
    ("food_safety", "食品生产许可", "Food production licence"),
    ("hazardous", "危险化学品经营许可", "Hazardous chemicals licence"),
)

INDUSTRY_LICENSES = {
    "食品": ("food_safety", "iso9001", "import_export"),
    "水产": ("food_safety", "import_export", "iso9001"),
    "咖啡": ("food_safety", "import_export", "iso14001"),
    "农业": ("import_export", "iso9001"),
    "化工": ("hazardous", "iso14001", "iso9001"),
    "医药": ("industry_specific", "iso9001", "import_export"),
    "电子": ("iso9001", "import_export", "aeo"),
    "机械": ("iso9001", "import_export"),
    "家具": ("iso9001", "import_export", "iso14001"),
    "纺织": ("iso9001", "import_export"),
    "服装": ("iso9001", "import_export"),
    "塑料": ("iso14001", "iso9001", "import_export"),
    "钢铁": ("iso9001", "iso14001", "import_export"),
    "建材": ("iso9001", "iso14001"),
    "汽车": ("iso9001", "import_export", "aeo"),
}

SURNAME = {
    "VN": ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Ngô"),
    "CN": ("王", "李", "张", "刘", "陈", "杨", "黄", "赵", "周", "吴"),
    "MY": ("Tan", "Lim", "Wong", "Chong", "Lee", "Ng", "Ong", "Goh"),
    "TH": ("Somchai", "Somsak", "Prasert", "Wichai", "Anan", "Chai", "Krit"),
}
GIVEN = {
    "VN": ("Văn", "Thị", "Minh", "Hùng", "Lan", "Tuấn", "Hương", "Dũng", "Mai", "Quang"),
    "CN": ("建国", "海燕", "志强", "秀英", "伟", "敏", "磊", "静", "军", "丽"),
    "MY": ("Ah Kow", "Mei Ling", "Wei Sheng", "Siew Lan", "Kumar", "Aisha"),
    "TH": ("Pornchai", "Siriporn", "Nattapong", "Kanya", "Rattana"),
}


def _h(*parts: Any) -> int:
    return int(hashlib.sha256(("|".join(str(p) for p in parts) + SEED).encode("utf-8")).hexdigest(), 16)


def _pick(seq, *parts):
    return seq[_h(*parts) % len(seq)]


def _date(year: int, month: int, day: int) -> str:
    return "%04d-%02d-%02d" % (year, month, min(day, 28))


def _months_between(a: str, b: str) -> int:
    ya, ma = int(a[:4]), int(a[5:7])
    yb, mb = int(b[:4]), int(b[5:7])
    return max(0, (yb - ya) * 12 + (mb - ma))


def _person_name(cc: str, idx: int) -> Tuple[str, str, str]:
    cc = cc if cc in SURNAME else "CN"
    s = SURNAME[cc][_h("surname", cc, idx) % len(SURNAME[cc])]
    g = GIVEN[cc][_h("given", cc, idx) % len(GIVEN[cc])]
    if cc == "CN":
        return s + g, "%s %s" % (g, s), s + g
    if cc in ("MY", "TH"):
        return "%s %s" % (s, g), "%s %s" % (s, g), s + g
    return "%s %s" % (s, g), "%s %s" % (s, g), s


def _ensure_persons(conn: sqlite3.Connection, n: int = 3500) -> int:
    have = conn.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
    if have >= n:
        return 0
    rows = []
    countries = [r[0] for r in conn.execute(
        "SELECT country_code FROM entities WHERE entity_type='company' GROUP BY country_code"
    )]
    weights = {"VN": 0.55, "CN": 0.35, "MY": 0.06, "TH": 0.04}
    pool = []
    for cc in countries:
        pool += [cc] * max(1, int(round(weights.get(cc, 0.05) * 100)))
    for i in range(n - have):
        cc = pool[_h("pcc", i) % len(pool)]
        zh, en, _ = _person_name(cc, i)
        uid = "p-%s-%04d" % (cc.lower(), i + 1)
        gender = "F" if _h("g", i) % 2 else "M"
        rows.append((
            uid, zh, en, gender, 1955 + _h("by", i) % 45, cc,
            _pick(("Hà Nội", "TP. Hồ Chí Minh", "Bắc Ninh", "Đồng Nai") if cc == "VN" else ("广东", "江苏", "浙江", "山东") if cc == "CN" else ("Selangor", "Johor") if cc == "MY" else ("Bangkok", "Chonburi")),
            "行业经验 %d 年，现任 %d 家企业职务" % (5 + _h("exp", i) % 25, 1 + _h("pos", i) % 4),
            "synthetic_generated", AS_OF,
        ))
    conn.executemany("INSERT OR REPLACE INTO persons (person_uid,name_zh,name_en,gender,birth_year,country_code,province,bio,provenance,as_of) VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def _companies(conn) -> List[Dict[str, Any]]:
    return [dict(r) for r in conn.execute(
        """SELECT entity_id, uid, entity_name, display_name_en, english_name, country_code,
                  industry, province, city, established_year
           FROM entities WHERE entity_type='company' ORDER BY entity_id"""
    ).fetchall()]


def _registration(conn, comps) -> int:
    rows = []
    for e in comps:
        cc = e["country_code"] or "CN"
        seed = _h("reg", e["entity_id"])
        year = int(e["established_year"] or (2000 + seed % 20))
        form = LEGAL_FORM.get(cc, LEGAL_FORM["CN"])[seed % len(LEGAL_FORM.get(cc, LEGAL_FORM["CN"]))]
        cur = {"VN": "VND", "CN": "CNY", "MY": "MYR", "TH": "THB"}.get(cc, "USD")
        if cur == "VND":
            amount = float((5 + seed % 495) * 1_000_000_000)
        elif cur == "CNY":
            amount = float((1 + seed % 499) * 1_000_000)
        else:
            amount = float((1 + seed % 99) * 1_000_000)
        usd = round(amount * FX.get(cur, 1.0), 2)
        prov = e["province"] or e["city"] or ""
        auth = _pick(AUTHORITY.get(cc, AUTHORITY["CN"]), "auth", e["entity_id"]).format(p=prov)
        scope = SCOPE.get(e["industry"], SCOPE["机械"])
        status = "active"
        r = seed % 100
        if r < 4:
            status = "revoked"
        elif r < 8:
            status = "cancelled"
        rows.append((
            e["entity_id"], e["uid"].replace("-", "").upper() if False else (e["entity_id"] + "-REG"),
            auth, _date(year, 1 + seed % 12, 1 + seed % 27), "company", form,
            amount, cur, usd, round(0.55 + (seed % 46) / 100, 2),
            scope[0] + " / " + scope[1], "%s, %s" % (e["city"] or prov, cc), status,
            _date(2025, 1 + seed % 12, 1 + seed % 27) if status != "active" else None,
            "src_syn_%s" % cc.lower(), "synthetic_generated", AS_OF,
        ))
    conn.executemany(
        "INSERT OR REPLACE INTO entity_registration (entity_id,reg_no,reg_authority,reg_date,entity_type,legal_form,capital_amount,capital_currency,capital_usd,paid_in_ratio,business_scope,address,status,status_date,source_id,provenance,as_of) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def _shareholders(conn, comps) -> int:
    by_ind: Dict[str, List[Dict[str, Any]]] = {}
    for e in comps:
        by_ind.setdefault(e["industry"] or "", []).append(e)
    persons = [r[0] for r in conn.execute("SELECT person_uid FROM persons ORDER BY person_uid")]
    regs = {r[0]: r[1] for r in conn.execute("SELECT entity_id, capital_usd FROM entity_registration")}
    rows = []
    for e in comps:
        seed = _h("sh", e["entity_id"])
        n = 2 + seed % 5
        if seed % 10 == 0:
            n = 1
        shares = []
        if n == 1:
            shares = [100.0]
        else:
            major = 35 + seed % 36
            rest = 100.0 - major
            others = [round(rest / (n - 1), 2)] * (n - 1)
            others[0] = round(others[0] + (100.0 - major - sum(others)), 2)
            shares = [float(major)] + others
        for i, pct in enumerate(shares):
            is_person = (seed + i) % 10 < 6
            if is_person:
                uid = persons[(seed + i * 7) % len(persons)]
                name = conn.execute("SELECT name_zh FROM persons WHERE person_uid=?", (uid,)).fetchone()[0]
                htype = "person"
            else:
                pool = [x for x in (by_ind.get(e["industry"] or "") or comps) if x["entity_id"] != e["entity_id"]]
                if not pool:
                    uid = persons[(seed + i * 7) % len(persons)]
                    name = conn.execute("SELECT name_zh FROM persons WHERE person_uid=?", (uid,)).fetchone()[0]
                    htype = "person"
                else:
                    cand = pool[(seed + i * 13) % len(pool)]
                    uid, name, htype = cand["uid"], cand["entity_name"], "entity"
            rows.append((
                "sh-%s-%02d" % (e["entity_id"], i + 1), e["entity_id"], htype, uid, name,
                round(pct, 2), round((regs.get(e["entity_id"]) or 0) * pct / 100.0, 2),
                _date(2018 + (seed + i) % 7, 1 + (seed + i) % 12, 1 + (seed + i) % 27),
                None, "src_syn", "synthetic_generated",
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO shareholders (id,entity_id,holder_type,holder_uid,holder_name,share_pct,capital_usd,since,until,source_id,provenance) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def _officers(conn, comps) -> int:
    persons = [r[0] for r in conn.execute("SELECT person_uid FROM persons ORDER BY person_uid")]
    roles = ("legal_rep", "chair", "director", "supervisor", "gm", "cfo")
    rows = []
    for e in comps:
        seed = _h("off", e["entity_id"])
        n = 3 + seed % 5
        for i in range(n):
            role = roles[0] if i == 0 else roles[1 + (seed + i) % 5]
            uid = persons[(seed * 3 + i * 11) % len(persons)]
            rows.append((
                "of-%s-%02d" % (e["entity_id"], i + 1), e["entity_id"], uid, role,
                _date(2017 + (seed + i) % 8, 1 + (seed + i) % 12, 1 + (seed + i) % 27), None,
                "src_syn", "synthetic_generated",
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO officers (id,entity_id,person_uid,role,since,until,source_id,provenance) VALUES (?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def _groups(conn, comps) -> int:
    regs = {r[0]: r[1] for r in conn.execute("SELECT entity_id, capital_usd FROM entity_registration")}
    ordered = sorted(comps, key=lambda e: -(regs.get(e["entity_id"]) or 0))
    parents = ordered[:120]
    rows = []
    for gi, p in enumerate(parents):
        gid = "g-%03d" % (gi + 1)
        gname = (p["entity_name"] or "").replace("有限公司", "集团").replace("Co., Ltd", "Group")
        size = 3 + _h("gsz", gid) % 38
        pool = [e for e in comps if e["industry"] == p["industry"] and e["entity_id"] != p["entity_id"]]
        if len(pool) < 3:
            pool = [e for e in comps if e["entity_id"] != p["entity_id"]]
        chosen = [pool[(_h("gm", gid) + k * 17) % len(pool)] for k in range(min(size, len(pool)))]
        rows.append((gid, gname, p["uid"], p["uid"], "parent", 100.0, _date(2015, 1, 1), "src_syn", "synthetic_generated"))
        for k, m in enumerate(chosen):
            rows.append((
                gid, gname, p["uid"], m["uid"], "subsidiary" if k % 5 else "affiliate",
                round(51 + (_h("gsh", gid, m["uid"]) % 49), 2), _date(2016 + k % 8, 1 + k % 12, 1 + k % 27),
                "src_syn", "synthetic_generated",
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO group_members (group_id,group_name,parent_uid,member_uid,relation,share_pct,since,source_id,provenance) VALUES (?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)



CORE_GROUPS = {
    "g-core-01": ("北方电子科技集团", "vn-core-01", [("vn-core-02", "subsidiary", 72.0), ("vn-core-06", "affiliate", 35.0), ("vn-core-07", "affiliate", 18.0)]),
    "g-core-02": ("南部食品与水产集团", "vn-core-04", [("vn-core-03", "affiliate", 41.0), ("vn-core-08", "subsidiary", 88.0)]),
    "g-core-03": ("纺织服装控股集团", "vn-core-05", [("vn-core-01", "affiliate", 12.0)]),
}


def _core_groups(conn) -> int:
    n = 0
    for gid, (gname, parent, members) in CORE_GROUPS.items():
        rows = [(parent, "parent", 100.0)]
        rows += [(muid, rel, pct) for muid, rel, pct in members]
        for muid, rel, pct in rows:
            conn.execute(
                "INSERT OR REPLACE INTO group_members (group_id, group_name, parent_uid, member_uid, relation, share_pct, since, source_id, provenance) "
                "VALUES (?,?,?,?,?,?,?, 'src_syn', 'synthetic_generated')",
                (gid, gname, parent, muid, rel, pct, "2018-01-01"),
            )
            n += 1
    return n


def _licenses(conn, comps) -> int:
    rows = []
    for e in comps:
        seed = _h("lic", e["entity_id"])
        types = INDUSTRY_LICENSES.get(e["industry"], ("iso9001", "import_export"))
        for i, t in enumerate(types):
            if (seed + i) % 7 == 0:
                continue
            issued_y = 2018 + (seed + i) % 7
            years = 3 + (seed + i) % 3
            expired = (seed + i) % 20 == 0
            rows.append((
                "lic-%s-%d" % (e["entity_id"], i + 1), e["entity_id"], t,
                "%s-%s-%04d" % (t[:3].upper(), (e["country_code"] or "CN"), (seed + i) % 9999),
                _pick(AUTHORITY.get(e["country_code"] or "CN", AUTHORITY["CN"]), "la", e["entity_id"], i).format(p=e["province"] or ""),
                _date(issued_y, 1 + (seed + i) % 12, 1 + (seed + i) % 27),
                _date(issued_y + years, 1 + (seed + i) % 12, 1 + (seed + i) % 27),
                "expired" if expired else "valid",
                "许可范围：%s" % (SCOPE.get(e["industry"], SCOPE["机械"])[0][:40]),
                "src_syn", "synthetic_generated",
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO licenses (license_id,entity_id,license_type,license_no,authority,issued_at,expires_at,status,scope,source_id,provenance) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def _changes(conn, comps) -> int:
    fields = ("capital_change", "shareholder_change", "legal_rep_change", "address_change", "scope_change")
    rows = []
    for e in comps:
        seed = _h("chg", e["entity_id"])
        n = 3 + seed % 7
        for i in range(n):
            f = fields[(seed + i) % len(fields)]
            rows.append((
                "chg-%s-%02d" % (e["entity_id"], i + 1), e["entity_id"], f,
                "—" if i == 0 else "历史值 %d" % i, "变更后 %d" % (i + 1),
                _date(2019 + (seed + i) % 7, 1 + (seed + i) % 12, 1 + (seed + i) % 27), None,
                "src_syn", "synthetic_generated",
            ))
    conn.executemany(
        "INSERT OR REPLACE INTO entity_reg_changes (change_id,entity_id,field,old_value,new_value,change_date,event_ref,source_id,provenance) VALUES (?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def _fix_license_status(conn) -> int:
    cur = conn.execute(
        "UPDATE licenses SET status = CASE WHEN expires_at IS NOT NULL AND expires_at < '2025-12-31' THEN 'expired' ELSE 'valid' END"
    )
    return cur.rowcount


def _core_licenses(conn) -> int:
    rows = 0
    extra = [("iso9001", "quality"), ("export", "export"), ("customs", "customs"), ("trademark", "trademark")]
    for r in conn.execute("SELECT entity_id FROM entities WHERE entity_id LIKE 'CORE%'").fetchall():
        eid = r["entity_id"]
        have = {x[0] for x in conn.execute("SELECT license_type FROM licenses WHERE entity_id=?", (eid,))}
        for i, (ltype, kind) in enumerate(extra):
            if ltype in have:
                continue
            conn.execute(
                "INSERT OR REPLACE INTO licenses (license_id, entity_id, license_type, license_no, authority, issued_at, expires_at, status, scope, source_id, provenance) "
                "VALUES (?,?,?,?,?,?,?,?,?, 'src_syn', 'synthetic_generated')",
                (f"lic-{eid}-x{i}", eid, ltype, f"{ltype.upper()}-{eid}", "Sở Kế hoạch và Đầu tư", "2022-01-01", "2027-12-31", "valid", ""),
            )
            rows += 1
    return rows


def build(conn: sqlite3.Connection) -> Dict[str, int]:
    conn.row_factory = sqlite3.Row
    comps = _companies(conn)
    if not comps:
        return {"persons": 0, "companies": 0}
    out = {"persons": _ensure_persons(conn)}
    out["registration"] = _registration(conn, comps)
    out["shareholders"] = _shareholders(conn, comps)
    out["officers"] = _officers(conn, comps)
    out["groups"] = _groups(conn, comps)
    out["licenses"] = _licenses(conn, comps)
    out["changes"] = _changes(conn, comps)
    out["core_groups"] = _core_groups(conn)
    out["core_licenses"] = _core_licenses(conn)
    out["license_status_fixed"] = _fix_license_status(conn)
    out["companies"] = len(comps)
    return out
