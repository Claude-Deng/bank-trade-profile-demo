"""Deliverable catalog for customer service requests.

Every field is traceable to the GEI database: the table, the column and the
exact SQL used to count coverage.  A field that cannot be proven is not offered.

Coverage is computed from the synthetic demo database and is labelled as such.
It describes this dataset, never the real market.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parents[1]
DEMO_DB = BASE_DIR / "demo.db"

_CACHE: Dict[str, Any] = {"mtime": None, "modules": None}


def _tri(zh: str, en: str, vi: str) -> Dict[str, str]:
    return {"zh": zh, "en": en, "vi": vi}


# (module_key, label, description, [(field_key, label, table, column, sql, capability)])
_MODULES_SPEC = [
    (
        "company_basic",
        _tri("企业基本资料", "Company profile", "Hồ sơ doanh nghiệp"),
        _tri("名称、注册地、成立时间与统一标识。", "Name, registration, founding year and identifiers.",
             "Tên, đăng ký, năm thành lập và mã định danh."),
        [
            ("company_name", _tri("企业名称", "Company name", "Tên doanh nghiệp"), "entities", "entity_name",
             "SELECT entity_id FROM entities WHERE entity_name IS NOT NULL AND entity_name <> ''"),
            ("english_name", _tri("英文名称", "English name", "Tên tiếng Anh"), "entities", "display_name_en",
             "SELECT entity_id FROM entities WHERE display_name_en IS NOT NULL AND display_name_en <> ''"),
            ("entity_type", _tri("企业类型", "Entity type", "Loại hình"), "entities", "entity_type",
             "SELECT entity_id FROM entities WHERE entity_type IS NOT NULL AND entity_type <> ''"),
            ("country", _tri("国家或地区", "Country / region", "Quốc gia / khu vực"), "entities", "country_code",
             "SELECT entity_id FROM entities WHERE country_code IS NOT NULL"),
            ("province", _tri("省/州", "Province", "Tỉnh / bang"), "entities", "province",
             "SELECT entity_id FROM entities WHERE province IS NOT NULL AND province <> ''"),
            ("city", _tri("城市", "City", "Thành phố"), "entities", "city",
             "SELECT entity_id FROM entities WHERE city IS NOT NULL AND city <> ''"),
            ("founded_year", _tri("成立年份", "Founded year", "Năm thành lập"), "entities", "established_year",
             "SELECT entity_id FROM entities WHERE established_year IS NOT NULL"),
            ("registration_status", _tri("登记状态", "Registration status", "Trạng thái đăng ký"),
             "entity_registration", "status",
             "SELECT DISTINCT entity_id FROM entity_registration WHERE status IS NOT NULL AND status <> ''"),
            ("uscc", _tri("统一社会信用代码", "Unified social credit code", "Mã tín dụng xã hội thống nhất"),
             "entity_identifiers", "identifier_value",
             "SELECT DISTINCT entity_uid FROM entity_identifiers WHERE identifier_type = 'USCC'"),
        ],
    ),
    (
        "ownership",
        _tri("股权与控制人", "Ownership & controllers", "Sở hữu & người kiểm soát"),
        _tri("股东、持股比例与控股方。", "Shareholders, stakes and controlling parties.",
             "Cổ đông, tỷ lệ và bên kiểm soát."),
        [
            ("shareholder", _tri("股东名称", "Shareholder name", "Tên cổ đông"), "shareholders", "holder_name",
             "SELECT DISTINCT entity_id FROM shareholders WHERE holder_name IS NOT NULL"),
            ("share_pct", _tri("持股比例", "Stake %", "Tỷ lệ sở hữu"), "shareholders", "share_pct",
             "SELECT DISTINCT entity_id FROM shareholders WHERE share_pct IS NOT NULL"),
            ("holder_type", _tri("股东类型", "Shareholder type", "Loại cổ đông"), "shareholders", "holder_type",
             "SELECT DISTINCT entity_id FROM shareholders WHERE holder_type IS NOT NULL"),
            ("controlling_holder", _tri("控股股东（持股≥50%）", "Controlling holder (stake >= 50%)",
                                       "Cổ đông kiểm soát (>=50%)"), "shareholders", "share_pct",
             "SELECT DISTINCT entity_id FROM shareholders WHERE share_pct >= 50"),
        ],
    ),
    (
        "people",
        _tri("人员与管理团队", "People & management", "Nhân sự & ban lãnh đạo"),
        _tri("法定代表人、董事、高管与履历。", "Legal representative, directors, executives and profiles.",
             "Người đại diện, giám đốc, điều hành và lý lịch."),
        [
            ("person_name", _tri("人员姓名", "Person name", "Họ tên"), "officers", "person_uid",
             "SELECT DISTINCT o.entity_id FROM officers o JOIN persons p ON p.person_uid = o.person_uid"),
            ("role", _tri("职务", "Role", "Chức vụ"), "officers", "role",
             "SELECT DISTINCT entity_id FROM officers WHERE role IS NOT NULL AND role <> ''"),
            ("education", _tri("教育背景", "Education", "Học vấn"), "person_profile_ext", "education_zh",
             "SELECT DISTINCT o.entity_id FROM officers o JOIN person_profile_ext x ON x.person_uid = o.person_uid"
             " WHERE x.education_zh IS NOT NULL AND x.education_zh <> ''"),
            ("birth_year", _tri("出生年份", "Birth year", "Năm sinh"), "persons", "birth_year",
             "SELECT DISTINCT o.entity_id FROM officers o JOIN persons p ON p.person_uid = o.person_uid"
             " WHERE p.birth_year IS NOT NULL"),
            ("id_masked", _tri("证件号（脱敏）", "ID number (masked)", "Số giấy tờ (ẩn)"), "person_profile_ext",
             "id_masked",
             "SELECT DISTINCT o.entity_id FROM officers o JOIN person_profile_ext x ON x.person_uid = o.person_uid"
             " WHERE x.id_masked IS NOT NULL AND x.id_masked <> ''"),
        ],
    ),
    (
        "group",
        _tri("集团与关联企业", "Group & related entities", "Tập đoàn & bên liên quan"),
        _tri("集团归属、成员与持股关系。", "Group membership and related entities.",
             "Thành viên tập đoàn và quan hệ sở hữu."),
        [
            ("group_name", _tri("集团名称", "Group name", "Tên tập đoàn"), "group_members", "group_name",
             "SELECT DISTINCT member_uid FROM group_members WHERE group_name IS NOT NULL AND group_name <> ''"),
            ("relation", _tri("关联类型", "Relation type", "Loại quan hệ"), "group_members", "relation",
             "SELECT DISTINCT member_uid FROM group_members WHERE relation IS NOT NULL AND relation <> ''"),
            ("group_share_pct", _tri("集团持股", "Group stake %", "Tỷ lệ sở hữu"), "group_members", "share_pct",
             "SELECT DISTINCT member_uid FROM group_members WHERE share_pct IS NOT NULL"),
            ("member_count", _tri("成员数量", "Member count", "Số thành viên"), "group_members", "group_id",
             "SELECT DISTINCT member_uid FROM group_members"),
        ],
    ),
    (
        "legal",
        _tri("司法与法律事件", "Legal cases", "Vụ việc pháp lý"),
        _tri("诉讼案件、判决与执行信息。", "Litigation, judgments and enforcement.",
             "Tố tụng, phán quyết và thi hành."),
        [
            ("case_no", _tri("案号", "Case number", "Số vụ án"), "legal_cases", "case_no",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE case_no IS NOT NULL"),
            ("cause", _tri("案由", "Cause", "Lý do"), "legal_cases", "cause",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE cause IS NOT NULL AND cause <> ''"),
            ("court", _tri("法院", "Court", "Tòa án"), "legal_cases", "court",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE court IS NOT NULL AND court <> ''"),
            ("filed_at", _tri("立案日期", "Filed date", "Ngày thụ lý"), "legal_cases", "filed_at",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE filed_at IS NOT NULL AND filed_at <> ''"),
            ("amount_usd", _tri("标的金额（USD）", "Amount (USD)", "Số tiền (USD)"), "legal_cases", "amount_usd",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE amount_usd IS NOT NULL"),
            ("status", _tri("状态", "Status", "Trạng thái"), "legal_cases", "status",
             "SELECT DISTINCT entity_id FROM legal_cases WHERE status IS NOT NULL AND status <> ''"),
        ],
    ),
    (
        "regulatory",
        _tri("监管与处罚", "Regulatory actions", "Quản lý & xử phạt"),
        _tri("行政处罚与监管措施。", "Administrative penalties and regulatory actions.",
             "Xử phạt hành chính và biện pháp quản lý."),
        [
            ("penalty_type", _tri("处罚类型", "Penalty type", "Loại xử phạt"), "penalties", "penalty_type",
             "SELECT DISTINCT entity_id FROM penalties WHERE penalty_type IS NOT NULL AND penalty_type <> ''"),
            ("reason", _tri("处罚事由", "Reason", "Lý do xử phạt"), "penalties", "reason",
             "SELECT DISTINCT entity_id FROM penalties WHERE reason IS NOT NULL AND reason <> ''"),
            ("amount_usd", _tri("罚款金额（USD）", "Fine (USD)", "Số tiền phạt (USD)"), "penalties", "amount_usd",
             "SELECT DISTINCT entity_id FROM penalties WHERE amount_usd IS NOT NULL"),
            ("decided_at", _tri("处罚日期", "Decision date", "Ngày quyết định"), "penalties", "decided_at",
             "SELECT DISTINCT entity_id FROM penalties WHERE decided_at IS NOT NULL AND decided_at <> ''"),
            ("authority", _tri("处罚机关", "Authority", "Cơ quan xử phạt"), "penalties", "authority",
             "SELECT DISTINCT entity_id FROM penalties WHERE authority IS NOT NULL AND authority <> ''"),
        ],
    ),
    (
        "ip",
        _tri("知识产权", "Intellectual property", "Sở hữu trí tuệ"),
        _tri("专利、商标、软件著作权与外观设计。", "Patents, trademarks, software copyrights and designs.",
             "Sáng chế, nhãn hiệu, phần mềm và kiểu dáng."),
        [
            ("ip_type", _tri("类型", "Type", "Loại"), "ip_assets", "ip_type",
             "SELECT DISTINCT entity_id FROM ip_assets WHERE ip_type IS NOT NULL AND ip_type <> ''"),
            ("title", _tri("名称", "Title", "Tên"), "ip_assets", "title",
             "SELECT DISTINCT entity_id FROM ip_assets WHERE title IS NOT NULL AND title <> ''"),
            ("reg_no", _tri("登记号", "Registration number", "Số đăng ký"), "ip_assets", "reg_no",
             "SELECT DISTINCT entity_id FROM ip_assets WHERE reg_no IS NOT NULL AND reg_no <> ''"),
            ("granted_at", _tri("授权日", "Granted date", "Ngày cấp"), "ip_assets", "granted_at",
             "SELECT DISTINCT entity_id FROM ip_assets WHERE granted_at IS NOT NULL AND granted_at <> ''"),
            ("status", _tri("状态", "Status", "Trạng thái"), "ip_assets", "status",
             "SELECT DISTINCT entity_id FROM ip_assets WHERE status IS NOT NULL AND status <> ''"),
        ],
    ),
    (
        "licence",
        _tri("经营许可", "Licences", "Giấy phép"),
        _tri("行政许可、资质与有效期。", "Administrative licences, qualifications and validity.",
             "Giấy phép, chứng nhận và hiệu lực."),
        [
            ("licence_type", _tri("许可类型", "Licence type", "Loại giấy phép"), "licenses", "license_type",
             "SELECT DISTINCT entity_id FROM licenses WHERE license_type IS NOT NULL AND license_type <> ''"),
            ("licence_no", _tri("许可证号", "Licence number", "Số giấy phép"), "licenses", "license_no",
             "SELECT DISTINCT entity_id FROM licenses WHERE license_no IS NOT NULL AND license_no <> ''"),
            ("authority", _tri("发证机关", "Issuing authority", "Cơ quan cấp"), "licenses", "authority",
             "SELECT DISTINCT entity_id FROM licenses WHERE authority IS NOT NULL AND authority <> ''"),
            ("issued_at", _tri("生效日期", "Valid from", "Hiệu lực từ"), "licenses", "issued_at",
             "SELECT DISTINCT entity_id FROM licenses WHERE issued_at IS NOT NULL AND issued_at <> ''"),
            ("expires_at", _tri("有效期至", "Valid to", "Hiệu lực đến"), "licenses", "expires_at",
             "SELECT DISTINCT entity_id FROM licenses WHERE expires_at IS NOT NULL AND expires_at <> ''"),
        ],
    ),
]

MODULES: List[Dict[str, Any]] = [
    {
        "module": key,
        "label": label,
        "desc": desc,
        "fields": [
            {
                "key": fkey,
                "label": flabel,
                "source": {"table": table, "column": column, "sql": sql},
                "capability": "shown",
            }
            for (fkey, flabel, table, column, sql) in fields
        ],
    }
    for (key, label, desc, fields) in _MODULES_SPEC
]

_BY_KEY = {m["module"]: m for m in MODULES}


def module_keys() -> List[str]:
    return [m["module"] for m in MODULES]


def _connect() -> Optional[sqlite3.Connection]:
    if not DEMO_DB.exists():
        return None
    con = sqlite3.connect(f"file:{DEMO_DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _coverage(con, sql: str) -> Tuple[int, List[str]]:
    try:
        ids = [r[0] for r in con.execute(sql).fetchall() if r[0]]
    except sqlite3.Error:
        return 0, []
    if not ids:
        return 0, []
    counts: Dict[str, int] = {}
    for i in range(0, len(ids), 400):
        chunk = ids[i:i + 400]
        marks = ",".join("?" for _ in chunk)
        try:
            rows = con.execute(
                f"SELECT country_code, COUNT(*) FROM entities WHERE entity_id IN ({marks})"
                f" OR uid IN ({marks}) GROUP BY country_code",
                chunk + chunk,
            ).fetchall()
        except sqlite3.Error:
            break
        for code, n in rows:
            if code:
                counts[code] = counts.get(code, 0) + int(n)
    ordered = [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])]
    return len(ids), ordered


def _build() -> List[Dict[str, Any]]:
    con = _connect()
    if con is None:
        return []
    out: List[Dict[str, Any]] = []
    try:
        for m in MODULES:
            fields = []
            best = 0
            countries: Dict[str, int] = {}
            for f in m["fields"]:
                count, cc = _coverage(con, f["source"]["sql"])
                fields.append({**f, "coverage": count, "countries": cc})
                best = max(best, count)
                for c in cc:
                    countries[c] = countries.get(c, 0) + 1
            out.append({
                "module": m["module"],
                "key": m["module"],
                "label": m["label"],
                "desc": m["desc"],
                "coverage": best,
                "countries": [c for c, _ in sorted(countries.items(), key=lambda kv: -kv[1])],
                "fields": fields,
            })
    finally:
        con.close()
    return out


def catalog() -> Dict[str, Any]:
    mtime = DEMO_DB.stat().st_mtime if DEMO_DB.exists() else None
    if _CACHE["modules"] is None or _CACHE["mtime"] != mtime:
        _CACHE["modules"] = _build()
        _CACHE["mtime"] = mtime
    return {
        "modules": _CACHE["modules"],
        "synthetic": True,
        "coverage_note": _tri(
            "覆盖数为演示库可计算记录数（合成数据），不代表真实市场覆盖率。",
            "Coverage counts are computable records in the synthetic demo database, not real market coverage.",
            "Số liệu là bản ghi tính được trong cơ sở dữ liệu tổng hợp, không phải độ phủ thị trường thực.",
        ),
    }


def catalogue() -> Dict[str, Any]:
    return catalog()


def dimension_summary(dimensions: Any) -> List[Dict[str, Any]]:
    """Resolve stored dimension keys into trilingual labels for the UI."""
    if not isinstance(dimensions, dict):
        return []
    out: List[Dict[str, Any]] = []
    for module_key, fields in dimensions.items():
        m = _BY_KEY.get(module_key)
        if not m:
            out.append({"module": module_key, "key": module_key,
                        "label": _tri(module_key, module_key, module_key),
                        "fields": []})
            continue
        if fields == "*" or fields == ["*"]:
            fl = [{"key": "*", "label": _tri("整个模块", "Whole module", "Toàn bộ mô-đun")}]
        else:
            fl = []
            for fkey in (fields if isinstance(fields, list) else []):
                label = _tri(fkey, fkey, fkey)
                for f in m["fields"]:
                    if f["key"] == fkey:
                        label = f["label"]
                        break
                fl.append({"key": fkey, "label": label})
        out.append({"module": module_key, "key": module_key, "label": m["label"], "fields": fl})
    return out


def validate_dimensions(value: Any) -> Tuple[Dict[str, List[str]], Optional[str]]:
    if not isinstance(value, dict) or not value:
        return {}, "请至少选择一个数据维度"
    normalised: Dict[str, List[str]] = {}
    for key, fields in value.items():
        if key not in _BY_KEY:
            return {}, f"未知数据模块: {key}"
        allowed = [f["key"] for f in _BY_KEY[key]["fields"]]
        if fields == "*" or fields == ["*"]:
            normalised[key] = ["*"]
            continue
        if not isinstance(fields, list) or not fields:
            return {}, f"模块 {key} 的字段不能为空"
        picked = []
        for f in fields:
            if f not in allowed:
                return {}, f"模块 {key} 中不存在字段: {f}"
            picked.append(f)
        normalised[key] = sorted(set(picked))
    return normalised, None


def labels(module_key: str, field_key: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    m = _BY_KEY.get(module_key)
    if not m:
        return _tri(module_key, module_key, module_key), _tri(field_key, field_key, field_key)
    for f in m["fields"]:
        if f["key"] == field_key:
            return m["label"], f["label"]
    return m["label"], _tri(field_key, field_key, field_key)
