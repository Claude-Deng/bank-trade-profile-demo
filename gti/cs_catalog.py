"""Data-dimension catalogue for customer requests.

Every module and field below maps to data the GEI demo database actually holds
(see demo.db). Modules that GEI does not support are not listed. Coverage counts
are computed from the database so the UI can say how many companies have data
for a module instead of promising everything.
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Tuple

from . import db as gti_db

_MODULES: List[Dict[str, Any]] = [
    {
        "key": "basic",
        "label": {"zh": "企业基本信息", "en": "Company profile"},
        "desc": {
            "zh": "企业名称、注册地、行业、成立年份与官网等基础识别信息。",
            "en": "Names, location, industry, founding year and website.",
        },
        "source": "entities + entity_profile_ext",
        "fields": [
            {"key": "legal_name", "label": {"zh": "企业名称", "en": "Legal name"}, "desc": {"zh": "登记名称与英文名", "en": "Registered and English name"}},
            {"key": "location", "label": {"zh": "国家/省市", "en": "Country / province"}, "desc": {"zh": "注册国家与省市", "en": "Country, province and city"}},
            {"key": "industry", "label": {"zh": "行业", "en": "Industry"}, "desc": {"zh": "主行业分类", "en": "Primary industry"}},
            {"key": "established", "label": {"zh": "成立年份", "en": "Founded"}, "desc": {"zh": "成立年份与企业状态", "en": "Founding year and status"}},
            {"key": "contact", "label": {"zh": "公开联系方式", "en": "Public contacts"}, "desc": {"zh": "官网、公开邮箱与电话（有则提供）", "en": "Website, public email and phone when present"}},
            {"key": "scale", "label": {"zh": "规模与员工", "en": "Scale & employees"}, "desc": {"zh": "员工规模与营收区间（部分企业）", "en": "Employees and revenue band where available"}},
        ],
    },
    {
        "key": "registration",
        "label": {"zh": "工商登记信息", "en": "Registration"},
        "desc": {
            "zh": "登记编号、登记机关、注册资本、经营范围与登记状态。",
            "en": "Registration number, authority, capital, scope and status.",
        },
        "source": "entity_registration",
        "fields": [
            {"key": "reg_no", "label": {"zh": "登记编号", "en": "Registration no."}, "desc": {"zh": "统一社会信用代码 / 企业登记号", "en": "Unified credit code or company number"}},
            {"key": "authority", "label": {"zh": "登记机关", "en": "Authority"}, "desc": {"zh": "登记机关与登记日期", "en": "Issuing authority and date"}},
            {"key": "entity_type", "label": {"zh": "企业类型", "en": "Entity type"}, "desc": {"zh": "法律形式与类型", "en": "Legal form"}},
            {"key": "capital", "label": {"zh": "注册资本", "en": "Registered capital"}, "desc": {"zh": "原币金额、币种与折美元", "en": "Amount, currency and USD"}},
            {"key": "scope", "label": {"zh": "经营范围", "en": "Business scope"}, "desc": {"zh": "登记的经营范围", "en": "Registered business scope"}},
            {"key": "address", "label": {"zh": "注册地址", "en": "Registered address"}, "desc": {"zh": "登记地址与状态日期", "en": "Address and status date"}},
        ],
    },
    {
        "key": "ownership",
        "label": {"zh": "股东与股权信息", "en": "Ownership"},
        "desc": {
            "zh": "股东名单、持股比例、认缴出资与入股时间。",
            "en": "Shareholders, stakes, capital contribution and dates.",
        },
        "source": "shareholders + group_members",
        "fields": [
            {"key": "shareholders", "label": {"zh": "股东名单", "en": "Shareholder list"}, "desc": {"zh": "法人/自然人股东名称", "en": "Corporate and individual holders"}},
            {"key": "stakes", "label": {"zh": "持股比例", "en": "Stakes"}, "desc": {"zh": "持股比例与认缴出资", "en": "Share percentage and contribution"}},
            {"key": "control", "label": {"zh": "控制结构", "en": "Control structure"}, "desc": {"zh": "按股权推断的最终控制人", "en": "Ultimate owner inferred from equity"}},
            {"key": "history", "label": {"zh": "股权变更", "en": "Ownership changes"}, "desc": {"zh": "股东变更历史（有记录时）", "en": "Historical changes where recorded"}},
        ],
    },
    {
        "key": "people",
        "label": {"zh": "高管与人员信息", "en": "People"},
        "desc": {
            "zh": "法定代表人、主要管理人员与关键人员背景。",
            "en": "Legal representative, executives and key people.",
        },
        "source": "officers + persons + person_profile_ext",
        "fields": [
            {"key": "legal_rep", "label": {"zh": "法定代表人", "en": "Legal representative"}, "desc": {"zh": "法定代表人姓名", "en": "Name of legal representative"}},
            {"key": "officers", "label": {"zh": "主要管理人员", "en": "Key officers"}, "desc": {"zh": "董事、总经理等职务", "en": "Directors, general manager and roles"}},
            {"key": "background", "label": {"zh": "人员背景", "en": "People background"}, "desc": {"zh": "教育、职业经历与公开简介", "en": "Education, career and public bio"}},
        ],
    },
    {
        "key": "group",
        "label": {"zh": "集团与关联企业", "en": "Group & affiliates"},
        "desc": {
            "zh": "所属集团、母子公司、关联企业与控制关系。",
            "en": "Group membership, parent, subsidiaries and affiliates.",
        },
        "source": "group_members + entity_relations",
        "fields": [
            {"key": "group", "label": {"zh": "所属集团", "en": "Group"}, "desc": {"zh": "集团名称与成员身份", "en": "Group name and membership"}},
            {"key": "parent", "label": {"zh": "母公司/控制方", "en": "Parent / controller"}, "desc": {"zh": "母公司及持股关系", "en": "Parent and its stake"}},
            {"key": "affiliates", "label": {"zh": "关联企业", "en": "Affiliates"}, "desc": {"zh": "子公司、兄弟公司与共同高管", "en": "Subsidiaries, sister companies and shared officers"}},
        ],
    },
    {
        "key": "legal",
        "label": {"zh": "法律与风险信息", "en": "Legal & risk"},
        "desc": {
            "zh": "司法案件、行政处罚、经营异常与风险事件。",
            "en": "Litigation, penalties, abnormal operations and risk events.",
        },
        "source": "legal_cases + penalties + entity_events",
        "fields": [
            {"key": "legal_cases", "label": {"zh": "司法案件", "en": "Legal cases"}, "desc": {"zh": "案号、案由、身份、法院与结果", "en": "Case no., cause, role, court and result"}},
            {"key": "penalties", "label": {"zh": "行政处罚", "en": "Penalties"}, "desc": {"zh": "处罚机关、类型、金额与依据", "en": "Authority, type, amount and basis"}},
            {"key": "risk_events", "label": {"zh": "风险事件", "en": "Risk events"}, "desc": {"zh": "变更、行政、经营异常等事件时间线", "en": "Change, regulatory and operation events"}},
            {"key": "abnormal", "label": {"zh": "经营异常", "en": "Abnormal operations"}, "desc": {"zh": "经营异常与经营风险信号", "en": "Operation risk signals"}},
        ],
    },
    {
        "key": "ip",
        "label": {"zh": "知识产权与经营许可", "en": "IP & licences"},
        "desc": {
            "zh": "专利、商标、软件著作权、外观设计与经营许可证。",
            "en": "Patents, trademarks, software copyright, designs and licences.",
        },
        "source": "ip_assets + licenses",
        "fields": [
            {"key": "patents", "label": {"zh": "专利", "en": "Patents"}, "desc": {"zh": "专利名称、申请号与法律状态", "en": "Titles, application numbers and status"}},
            {"key": "trademarks", "label": {"zh": "商标", "en": "Trademarks"}, "desc": {"zh": "商标名称、类别与状态", "en": "Marks, classes and status"}},
            {"key": "software", "label": {"zh": "软件著作权", "en": "Software copyright"}, "desc": {"zh": "软件名称、登记号与版本", "en": "Names, registration numbers and versions"}},
            {"key": "design", "label": {"zh": "外观设计", "en": "Designs"}, "desc": {"zh": "外观设计名称与登记号", "en": "Design titles and numbers"}},
            {"key": "licences", "label": {"zh": "经营许可", "en": "Licences"}, "desc": {"zh": "许可证类型、编号、机关与有效期", "en": "Type, number, authority and validity"}},
        ],
    },
    {
        "key": "trade",
        "label": {"zh": "贸易与商业活动", "en": "Trade & activity"},
        "desc": {
            "zh": "进出口金额、月度趋势、贸易伙伴、HS 产品与提单记录。",
            "en": "Exports/imports, trends, partners, HS products and bills of lading.",
        },
        "source": "trade_records + bl_records + buyers",
        "fields": [
            {"key": "totals", "label": {"zh": "进出口总额", "en": "Trade totals"}, "desc": {"zh": "统计期内的出口与进口金额", "en": "Export and import values"}},
            {"key": "trend", "label": {"zh": "月度趋势", "en": "Monthly trend"}, "desc": {"zh": "按月的贸易金额序列", "en": "Monthly value series"}},
            {"key": "partners", "label": {"zh": "贸易伙伴", "en": "Partners"}, "desc": {"zh": "伙伴国家及金额占比", "en": "Partner countries and shares"}},
            {"key": "products", "label": {"zh": "HS 产品结构", "en": "HS products"}, "desc": {"zh": "HS 章节与 6 位编码结构", "en": "HS chapters and 6-digit codes"}},
            {"key": "shipments", "label": {"zh": "提单记录", "en": "Bills of lading"}, "desc": {"zh": "提单号、进口商、港口与重量", "en": "B/L numbers, importers, ports and weight"}},
            {"key": "counterparties", "label": {"zh": "买家与供应商", "en": "Buyers & suppliers"}, "desc": {"zh": "具名买家、供应商与交易金额", "en": "Named buyers, suppliers and values"}},
        ],
    },
]

_MODULE_MAP = {m["key"]: m for m in _MODULES}
_CACHE: Dict[str, Any] = {}
_LOCK = threading.Lock()

# coverage probe: module -> SQL returning COUNT(DISTINCT entity id)
_COVERAGE_SQL = {
    "basic": "SELECT COUNT(*) FROM entities WHERE status IS NOT NULL",
    "registration": "SELECT COUNT(DISTINCT entity_id) FROM entity_registration",
    "ownership": "SELECT COUNT(DISTINCT entity_id) FROM shareholders",
    "people": "SELECT COUNT(DISTINCT entity_id) FROM officers",
    "group": "SELECT COUNT(DISTINCT member_uid) FROM group_members",
    "legal": "SELECT COUNT(DISTINCT entity_id) FROM legal_cases",
    "ip": "SELECT COUNT(DISTINCT entity_id) FROM ip_assets",
    "trade": "SELECT COUNT(DISTINCT entity_id) FROM trade_records",
}


def _coverage() -> Dict[str, Any]:
    if _CACHE.get("coverage"):
        return _CACHE["coverage"]
    with _LOCK:
        if _CACHE.get("coverage"):
            return _CACHE["coverage"]
        con = gti_db.connect()
        try:
            total = con.execute("SELECT COUNT(*) FROM entities").fetchone()[0] or 1
            out = {}
            for key, sql in _COVERAGE_SQL.items():
                n = con.execute(sql).fetchone()[0]
                out[key] = {"entities": int(n), "total": int(total),
                            "pct": round(100.0 * n / total, 1)}
        finally:
            con.close()
        _CACHE["coverage"] = out
        return out


def catalogue() -> Dict[str, Any]:
    cov = _coverage()
    modules = []
    for m in _MODULES:
        item = {
            "key": m["key"],
            "label": m["label"],
            "desc": m["desc"],
            "source": m["source"],
            "coverage": cov.get(m["key"], {"entities": 0, "total": 0, "pct": 0.0}),
            "fields": m["fields"],
        }
        modules.append(item)
    return {
        "modules": modules,
        "note": {
            "zh": "不同企业的数据覆盖情况不同，提交需求不代表所有维度都一定有可交付数据；"
                  "标注的覆盖数为演示库中拥有该模块数据的企业数量。",
            "en": "Coverage varies by company. Submitting a request does not guarantee every "
                  "selected dimension has deliverable data; counts show companies with data in the demo database.",
        },
    }


def module_keys() -> List[str]:
    return list(_MODULE_MAP.keys())


def validate_dimensions(raw: Any) -> Tuple[Dict[str, List[str]], str]:
    """Return (normalised, error). Empty selection is invalid."""
    if not isinstance(raw, dict) or not raw:
        return {}, "请至少选择一个数据维度"
    out: Dict[str, List[str]] = {}
    for key, fields in raw.items():
        mod = _MODULE_MAP.get(key)
        if not mod:
            return {}, f"未知的数据模块: {key}"
        valid = {f["key"] for f in mod["fields"]}
        if fields == "*" or fields == ["*"]:
            out[key] = ["*"]
            continue
        if not isinstance(fields, list) or not fields:
            return {}, f"模块 {key} 至少选择一个字段，或选择整个模块"
        cleaned = []
        for f in fields:
            if f not in valid:
                return {}, f"模块 {key} 不包含字段 {f}"
            cleaned.append(f)
        out[key] = sorted(set(cleaned))
    return out, ""


def dimension_summary(dimensions: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """Human-readable lines used by the request detail page."""
    rows = []
    for key, fields in dimensions.items():
        mod = _MODULE_MAP.get(key)
        if not mod:
            continue
        names = (
            ["全部字段"] if fields == ["*"]
            else [next((f["label"] for f in mod["fields"] if f["key"] == fk), fk) for fk in fields]
        )
        rows.append({"module": key, "label": mod["label"], "fields": names})
    return rows
