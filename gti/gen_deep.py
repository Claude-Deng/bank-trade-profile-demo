"""GTI 6.0 — deep content generator.

Fills the detail tables created by migration 0029 with deterministic,
clearly-labelled synthetic content so that every clickable row in the
company profile resolves to a substantive detail view.

Run:  python scripts/gen_deep.py      (honours GTI_DB)
"""
from __future__ import annotations

import hashlib, re
import json
import sqlite3
from datetime import datetime, timedelta

PROVENANCE = "synthetic_generated"
AS_OF = "2025-12-31"

CN_SURNAMES = "王李张刘陈杨黄赵吴周徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾"
CN_GIVEN = "伟芳娜敏静丽强磊军洋勇艳杰娟涛明超秀霞平刚桂英"
VN_GIVEN = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
VN_LAST = ["Văn An", "Thị Hoa", "Minh Tuấn", "Thị Lan", "Quốc Bảo", "Thị Mai", "Hữu Phúc", "Thị Thu"]

UNIVERSITIES = {
    "VN": ["Đại học Bách khoa Hà Nội", "Đại học Kinh tế Quốc dân", "Đại học Ngoại thương", "Đại học Quốc gia TP.HCM"],
    "CN": ["复旦大学", "上海交通大学", "浙江大学", "中山大学", "武汉大学", "厦门大学"],
}

IPC_BY_INDUSTRY = {
    "电子": ["H05K", "H01L", "G06F"], "机械": ["B23Q", "F16H", "B65G"],
    "塑料": ["B29C", "C08L", "B32B"], "家具": ["A47B", "A47C", "B27M"],
    "纺织": ["D03D", "D06B", "A41D"], "服装": ["A41D", "A41F", "D06M"],
    "水产": ["A23L", "A22C", "B65B"], "咖啡": ["A23F", "B65D", "A23N"],
    "农产品": ["A01D", "A23B", "B65D"], "钢铁": ["C21D", "B21B", "C22C"],
    "化工": ["C07C", "C08F", "B01J"], "汽车": ["B60R", "F02D", "B62D"],
}

CASE_JUDGES = ["陈志远", "Nguyễn Thị Hồng", "Trần Quốc Hưng", "李明华", "Lê Văn Sơn", "黄文斌"]

PENALTY_BASIS = {
    "海关": "《海关法》第八十六条、《海关行政处罚实施条例》第十五条",
    "税务": "《税收征收管理法》第六十四条",
    "环保": "《环境保护法》第六十条、《大气污染防治法》第九十九条",
    "市场监管": "《反不正当竞争法》第二十条、《产品质量法》第五十条",
    "安全生产": "《安全生产法》第一百一十四条",
    "劳动": "《劳动合同法》第八十五条",
}

LICENSE_CONDITIONS = {
    "进出口经营权": "在核准范围内从事货物及技术进出口，按规定办理报关与退税。",
    "排污许可证": "排放浓度与总量不得超过许可限值，按季度提交执行报告。",
    "食品生产许可证": "生产场所、设备与人员须持续符合审查细则，变更前须报批。",
    "危险化学品经营许可证": "不得超范围经营，须建立流向登记与应急预案。",
    "ISO9001": "质量管理体系覆盖设计、采购、生产与售后服务，每年接受监督审核。",
}


def _h(seed: str) -> int:
    return int(hashlib.md5(seed.encode("utf-8")).hexdigest()[:12], 16)


def _pick(seq, seed, n=0):
    return seq[(_h(seed) + n) % len(seq)]


def _slug(text: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in (text or ""))
    return "-".join(p for p in out.split("-") if p)[:28] or "demo-company"


def _top_chapters(con, entity_id, limit=3):
    rows = con.execute(
        """SELECT h.label, SUM(t.amount_usd) v FROM trade_records t
           JOIN hs_chapters h ON h.chapter = t.hs_chapter
           WHERE t.entity_id=? AND t.amount_usd>0 AND t.transit_flag=0
           GROUP BY h.label ORDER BY v DESC LIMIT ?""",
        (entity_id, limit),
    ).fetchall()
    return [r[0] for r in rows]


def _markets(con, entity_id, limit=3):
    rows = con.execute(
        "SELECT market FROM v_entity_market WHERE entity_id=? ORDER BY export_usd DESC LIMIT ?",
        (entity_id, limit),
    ).fetchall()
    return [r[0] for r in rows]


def _company(con):
    ent = con.execute(
        """SELECT e.entity_id, e.entity_name, e.english_name, e.display_name_en, e.industry,
                  e.province, e.city, e.country_code, e.established_year,
                  r.business_scope, r.capital_usd, r.reg_date
           FROM entities e LEFT JOIN entity_registration r ON r.entity_id=e.entity_id
           WHERE e.entity_type='company'"""
    ).fetchall()
    n = 0
    for e in ent:
        eid = e["entity_id"]
        seed = "company|" + eid
        year = e["established_year"] or int(str(e["reg_date"] or "2010")[:4] or 2010)
        chapters = _top_chapters(con, eid) or [e["industry"] or "工业品"]
        markets = _markets(con, eid) or ["美国", "日本", "德国"]
        employees = 40 + _h(seed + "emp") % 4200
        size = "大型" if employees > 1500 else ("中型" if employees > 200 else "中小型")
        name = e["entity_name"]
        en_name = e["english_name"] or e["display_name_en"] or name
        products = "、".join(chapters)
        loc = "".join(dict.fromkeys([e["province"] or "", e["city"] or ""]))
        intro_zh = (
            f"{name}成立于{year}年，注册地 {loc}，"
            f"是一家以{products}为主的{size}{e['industry'] or ''}企业，现有员工约{employees}人。"
            f"经营范围覆盖研发、生产与销售，主要客户分布在{'、'.join(markets)}，出口业务是主要收入来源之一。"
        )
        intro_en = (
            f"{en_name} was established in {year} in {e['province'] or e['country_code']}, "
            f"a {size.lower()}-sized {e['industry'] or 'manufacturing'} company focused on {products}. "
            f"It employs about {employees} people and sells mainly to {', '.join(markets)}."
        )
        model_zh = _pick([
            "以直接出口与海外经销商为主，辅以 OEM/ODM 代工。",
            "以自有品牌出口为主，国内配套销售为辅。",
            "以大宗贸易为主，配套加工与仓储服务。",
        ], seed + "model")
        certs = "ISO 9001、ISO 14001" + ("、IATF 16949" if e["industry"] == "汽车" else "")
        milestones = [
            {"year": year, "zh": f"{name}注册成立", "en": "Company incorporated"},
            {"year": year + 3, "zh": "首条产线投产并取得 ISO 9001", "en": "First line commissioned, ISO 9001 certified"},
            {"year": year + 6, "zh": f"首次向{markets[0]}出口", "en": f"First export shipment to {markets[0]}"},
            {"year": year + 9, "zh": "产能扩建，员工规模突破 500 人", "en": "Capacity expansion, headcount above 500"},
            {"year": year + 12, "zh": "设立海外办事处并引入 ERP", "en": "Overseas office and ERP rollout"},
        ][: 4 + _h(seed + "ms") % 2]
        con.execute(
            """INSERT OR REPLACE INTO entity_profile_ext
               (entity_id,intro_zh,intro_en,business_model_zh,business_model_en,
                main_products_zh,main_products_en,customers_zh,certifications_zh,
                website,email,phone,employees,revenue_band,facility_zh,milestones,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, intro_zh, intro_en, model_zh, "Direct export plus distributors, with OEM/ODM support.",
                products, ", ".join(chapters), "、".join(markets), certs,
                f"https://www.{_slug(en_name)}.example",
                f"contact@{_slug(en_name)}.example", f"+{'84' if e['country_code']=='VN' else '86'}-{_h(seed+'tel') % 90000000 + 10000000}",
                employees, _pick(["1,000 万–5,000 万美元", "5,000 万–2 亿美元", "2 亿–10 亿美元"], seed + "rev"),
                f"厂房面积约 {3000 + _h(seed+'fac') % 60000} 平方米，{('自有' if _h(seed+'own') % 2 else '租赁')}物业。",
                json.dumps(milestones, ensure_ascii=False),
                "src_syn_demo", PROVENANCE, AS_OF,
            ),
        )
        n += 1
    return n


def _ip(con):
    rows = con.execute(
        """SELECT i.ip_id, i.entity_id, i.ip_type, i.title, i.reg_no, i.filed_at, i.granted_at,
                  i.status, i.class_no, e.industry, e.entity_name, e.country_code
           FROM ip_assets i JOIN entities e ON e.entity_id=i.entity_id"""
    ).fetchall()
    for r in rows:
        seed = "ip|" + r["ip_id"]
        year = int(str(r["filed_at"] or "2020")[:4] or 2020)
        inventors = []
        offs = con.execute(
            "SELECT p.name_zh FROM officers o JOIN persons p ON p.person_uid=o.person_uid WHERE o.entity_id=? LIMIT 3",
            (r["entity_id"],),
        ).fetchall()
        inventors = [o[0] for o in offs] or [
            _pick(CN_SURNAMES, seed + "inv") + _pick(CN_GIVEN, seed + "giv", 1)
        ]
        ipc = _pick(IPC_BY_INDUSTRY.get(r["industry"] or "", ["B65D", "G06Q", "B29C"]), seed + "ipc")
        if r["ip_type"] == "patent":
            abstract = (
                f"本发明公开了一种{r['title']}，涉及{r['industry'] or '制造'}技术领域。"
                f"通过优化结构设计与工艺参数，解决了现有方案中效率偏低、稳定性不足的问题，"
                f"可应用于批量生产场景并降低单位能耗。"
            )
            claim1 = (
                f"1. 一种{r['title']}，其特征在于，包括主体结构、连接组件与控制单元；"
                f"所述连接组件设置于主体结构两侧，所述控制单元与连接组件电性连接，用于调节工作参数。"
            )
            detail = dict(abstract_zh=abstract, abstract_en=f"A {r['title']} is disclosed, improving efficiency and stability in {r['industry'] or 'manufacturing'}.",
                          claims_n=6 + _h(seed + "cl") % 12, claim_1_zh=claim1,
                          inventors="、".join(inventors), ipc_class=ipc,
                          app_no=f"{r['country_code']}{year}{_h(seed+'app') % 90000 + 10000}",
                          pub_no=f"{r['reg_no']}", pub_date=r["granted_at"] or r["filed_at"],
                          expire_date=f"{year + 20}-12-31", trademark_classes=None, goods_zh=None,
                          design_desc_zh=None, software_version=None,
                          legal_status_zh="有效" if r["status"] in ("granted", "valid", "active") else "审查中")
        elif r["ip_type"] == "trademark":
            classes = [8 + _h(seed + "c") % 30, 35, 39]
            detail = dict(abstract_zh=f"商标「{r['title']}」用于第{'、'.join(map(str, classes))}类商品与服务，已在主要出口市场完成布局。",
                          abstract_en=f"Trademark {r['title']} registered in classes {', '.join(map(str, classes))}.",
                          claims_n=None, claim_1_zh=None, inventors=None, ipc_class=None,
                          app_no=f"TM{year}{_h(seed+'tm') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"], expire_date=f"{year + 10}-12-31",
                          trademark_classes="、".join(map(str, classes)),
                          goods_zh=f"第{classes[0]}类：{r['industry'] or '工业'}制品；第35类：进出口代理、广告；第39类：运输与仓储。",
                          design_desc_zh=None, software_version=None, legal_status_zh="已注册")
        elif r["ip_type"] == "design":
            detail = dict(abstract_zh=f"外观设计「{r['title']}」用于{r['industry'] or '产品'}的外观造型，重点在轮廓与按键布局。",
                          abstract_en=None, claims_n=None, claim_1_zh=None, inventors="、".join(inventors),
                          ipc_class=None, app_no=f"DS{year}{_h(seed+'ds') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"], expire_date=f"{year + 15}-12-31",
                          trademark_classes=None, goods_zh=None,
                          design_desc_zh="整体造型圆角矩形，正面为一体化面板，背面为三段式纹理。",
                          software_version=None, legal_status_zh="有效")
        else:  # copyright / software
            detail = dict(abstract_zh=f"软件「{r['title']}」用于{r['industry'] or '业务'}数据采集与流程管理，含权限、报表与接口模块。",
                          abstract_en=None, claims_n=None, claim_1_zh=None, inventors="、".join(inventors),
                          ipc_class=None, app_no=f"CR{year}{_h(seed+'cr') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"] or r["filed_at"], expire_date=f"{year + 50}-12-31",
                          trademark_classes=None, goods_zh=None, design_desc_zh=None,
                          software_version=f"V{1 + _h(seed+'ver') % 3}.{_h(seed+'ver2') % 9}",
                          legal_status_zh="已登记")
        con.execute(
            """INSERT OR REPLACE INTO ip_detail
               (ip_id,abstract_zh,abstract_en,claims_n,claim_1_zh,inventors,ipc_class,app_no,pub_no,pub_date,
                expire_date,trademark_classes,goods_zh,design_desc_zh,software_version,legal_status_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["ip_id"], detail["abstract_zh"], detail["abstract_en"], detail["claims_n"], detail["claim_1_zh"],
             detail["inventors"], detail["ipc_class"], detail["app_no"], detail["pub_no"], detail["pub_date"],
             detail["expire_date"], detail["trademark_classes"], detail["goods_zh"], detail["design_desc_zh"],
             detail["software_version"], detail["legal_status_zh"], "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _persons(con):
    rows = con.execute(
        """SELECT p.person_uid, p.name_zh, p.name_en, p.gender, p.birth_year, p.country_code,
                  p.province, p.bio FROM persons p"""
    ).fetchall()
    for p in rows:
        seed = "person|" + p["person_uid"]
        edu = _pick(UNIVERSITIES.get(p["country_code"] or "CN", UNIVERSITIES["CN"]), seed + "edu")
        major = _pick(["工商管理", "机械工程", "国际贸易", "会计学", "电子信息工程", "法学"], seed + "major")
        positions = con.execute(
            """SELECT o.role, o.since, e.entity_name FROM officers o JOIN entities e ON e.entity_id=o.entity_id
               WHERE o.person_uid=? ORDER BY o.since LIMIT 4""",
            (p["person_uid"],),
        ).fetchall()
        career = [
            {"from": str(o["since"] or "2015")[:4], "to": "", "org": o["entity_name"], "role": o["role"]}
            for o in positions
        ] or [{"from": "2014", "to": "2018", "org": "本地制造企业", "role": "部门经理"}]
        career.insert(0, {"from": str((p["birth_year"] or 1980) + 22), "to": str((p["birth_year"] or 1980) + 26),
                          "org": edu, "role": f"{major} 本科"})
        summary = (
            f"{p['name_zh']}，{p['birth_year'] or 1980} 年生，{p['province'] or ''}人，"
            f"毕业于{edu}{major}专业，现任{career[-1]['org']}{career[-1]['role']}，"
            f"在{('制造业与国际贸易' if p['country_code']=='CN' else '贸易与供应链')}领域有十余年经验。"
        )
        con.execute(
            """INSERT OR REPLACE INTO person_profile_ext
               (person_uid,summary_zh,summary_en,education_zh,career_json,birth_place,nationality,id_masked,risk_note_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (p["person_uid"], summary,
             f"{p['name_en'] or p['name_zh']} graduated from {edu} and has over ten years of experience in manufacturing and trade.",
             f"{edu} · {major} · 本科", json.dumps(career, ensure_ascii=False),
             f"{p['province'] or ''}", "中国" if p["country_code"] == "CN" else "Việt Nam",
             f"•••• •••• {1000 + _h(seed+'id') % 9000}", "", "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _cases(con):
    rows = con.execute(
        """SELECT c.case_id, c.entity_id, c.case_no, c.cause, c.role, c.court, c.filed_at,
                  c.closed_at, c.amount_usd, c.status, c.result, e.entity_name
           FROM legal_cases c JOIN entities e ON e.entity_id=c.entity_id"""
    ).fetchall()
    for c in rows:
        seed = "case|" + c["case_id"]
        parties = con.execute("SELECT party_role, party_name FROM case_parties WHERE case_id=?", (c["case_id"],)).fetchall()
        facts = (
            f"{c['entity_name']}与相对方因{c['cause']}发生争议。原告主张被告未按约履行义务，"
            f"造成直接经济损失；被告抗辩称履行障碍由外部因素导致。案件由{c['court']}受理，"
            f"标的额约 {int(c['amount_usd'] or 0):,} 美元。"
        )
        claim = f"请求判令被告支付货款及违约金合计 {int(c['amount_usd'] or 0):,} 美元，并承担诉讼费用。"
        judgment = (
            f"法院经审理认为，双方合同关系成立，被告未完全履行交付义务，应承担相应责任。"
            f"判决被告向原告支付 {int((c['amount_usd'] or 0) * 0.82):,} 美元及利息，驳回其余诉讼请求。"
            if c["status"] in ("closed", "已结案")
            else "案件仍在审理中，尚未作出生效判决。"
        )
        filed = c["filed_at"] or "2024-01-01"
        try:
            hearing = (datetime.strptime(str(filed)[:10], "%Y-%m-%d") + timedelta(days=45 + _h(seed + "h") % 60)).strftime("%Y-%m-%d")
        except ValueError:
            hearing = str(filed)[:10]
        con.execute(
            """INSERT OR REPLACE INTO legal_case_detail
               (case_id,facts_zh,claim_zh,judgment_zh,judge,hearing_date,appeal_status,parties_json,evidence_json,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (c["case_id"], facts, claim, judgment, _pick(CASE_JUDGES, seed + "judge"), hearing,
             "未上诉" if c["status"] in ("closed", "已结案") else "待定",
             json.dumps([{"role": p["party_role"], "name": p["party_name"]} for p in parties], ensure_ascii=False),
             json.dumps(["合同原件", "往来函件", "付款凭证", "鉴定意见"], ensure_ascii=False),
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _penalties(con):
    rows = con.execute("SELECT penalty_id, penalty_type, reason, amount_usd, decided_at, status FROM penalties").fetchall()
    for p in rows:
        seed = "pen|" + p["penalty_id"]
        con.execute(
            """INSERT OR REPLACE INTO penalty_detail
               (penalty_id,legal_basis_zh,rectification_zh,payment_status,authority_level,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?)""",
            (p["penalty_id"], PENALTY_BASIS.get(p["penalty_type"], "《行政处罚法》相关规定"),
             f"责令限期整改：{p['reason']}相关问题须在 30 日内完成整改并提交书面报告。",
             _pick(["已缴纳", "已缴纳", "分期缴纳", "整改中"], seed + "pay"),
             _pick(["市级", "省级", "区县级"], seed + "lvl"),
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _licenses(con):
    rows = con.execute("SELECT license_id, license_type, authority, issued_at, expires_at, status, scope FROM licenses").fetchall()
    for l in rows:
        seed = "lic|" + l["license_id"]
        con.execute(
            """INSERT OR REPLACE INTO license_detail
               (license_id,scope_detail_zh,conditions_zh,issuing_level,renewal_note_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?)""",
            (l["license_id"], (l["scope"] or l["license_type"] or "许可事项") + "；许可范围以证书载明为准。",
             LICENSE_CONDITIONS.get(l["license_type"], "须持续符合许可条件，变更事项应事先报批。"),
             _pick(["国家级", "省级", "市级"], seed + "lvl"),
             "到期前 90 日提交延续申请" if l["status"] == "valid" else "已过期，需重新申请",
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


TYPE_ZH = {"patent": "发明专利", "trademark": "注册商标", "design": "外观设计", "software": "软件著作权"}


def _title_fix(conn):
    rows = conn.execute("SELECT ip_id, entity_id, ip_type, title FROM ip_assets").fetchall()
    n = 0
    for r in rows:
        d = conn.execute("SELECT abstract_zh, design_desc_zh, goods_zh, software_version, claim_1_zh FROM ip_detail WHERE ip_id=?", (r["ip_id"],)).fetchone()
        if not d:
            continue
        ent = conn.execute("SELECT industry, entity_name FROM entities WHERE entity_id=?", (r["entity_id"],)).fetchone()
        ind = (ent["industry"] if ent else "") or ""
        ent_name = (ent["entity_name"] if ent else "") or ""
        kind = TYPE_ZH.get(r["ip_type"], r["ip_type"])
        base = (d["abstract_zh"] or d["design_desc_zh"] or d["goods_zh"] or d["software_version"] or "")
        pat = r"^(本发明公开了一种|本发明公开了|外观设计|发明专利|实用新型|商标注册|软件著作权|软件|商标)+"
        def clean(x):
            if not x:
                return x
            t = x
            for _ in range(8):
                t = re.sub(pat, "", t).strip()
            t = re.sub(r"(\s*·\s*(外观设计|发明专利|实用新型|商标|软件著作权))+$", "", t)
            return re.sub(r"\s+", " ", t).strip()
        clean_title = ((ent_name or ind or "企业")[:20] + " · " + kind)
        if r["title"] != clean_title:
            conn.execute("UPDATE ip_assets SET title=? WHERE ip_id=?", (clean_title, r["ip_id"]))
            n += 1
        if not clean(d["abstract_zh"]) and r["ip_type"] not in ("trademark",):
            conn.execute("UPDATE ip_detail SET abstract_zh=? WHERE ip_id=?",
                         ("%s相关技术方案（模拟生成）。" % kind, r["ip_id"]))
        for col in ("abstract_zh", "design_desc_zh", "goods_zh"):
            v = clean(d[col])
            if v != d[col]:
                conn.execute("UPDATE ip_detail SET %s=? WHERE ip_id=?" % col, (v, r["ip_id"]))
        base = clean(base)
        head = re.split(r"用于", base)[0].replace("「", "").replace("」", "").strip()
        head = head[:24].strip(" ·-")
        ent_name = (conn.execute("SELECT entity_name FROM entities WHERE entity_id=?", (r["entity_id"],)).fetchone() or [""])[0] or ""
        title = ("%s · %s" % ((head or ent_name)[:26], kind)).strip(" ·")
        conn.execute("UPDATE ip_assets SET title=? WHERE ip_id=?", (title, r["ip_id"]))
        if r["ip_type"] == "patent":
            abstract = (
                f"本发明公开了一种{r['title']}，涉及{r['industry'] or '制造'}技术领域。"
                f"通过优化结构设计与工艺参数，解决了现有方案中效率偏低、稳定性不足的问题，"
                f"可应用于批量生产场景并降低单位能耗。"
            )
            claim1 = (
                f"1. 一种{r['title']}，其特征在于，包括主体结构、连接组件与控制单元；"
                f"所述连接组件设置于主体结构两侧，所述控制单元与连接组件电性连接，用于调节工作参数。"
            )
            detail = dict(abstract_zh=abstract, abstract_en=f"A {r['title']} is disclosed, improving efficiency and stability in {r['industry'] or 'manufacturing'}.",
                          claims_n=6 + _h(seed + "cl") % 12, claim_1_zh=claim1,
                          inventors="、".join(inventors), ipc_class=ipc,
                          app_no=f"{r['country_code']}{year}{_h(seed+'app') % 90000 + 10000}",
                          pub_no=f"{r['reg_no']}", pub_date=r["granted_at"] or r["filed_at"],
                          expire_date=f"{year + 20}-12-31", trademark_classes=None, goods_zh=None,
                          design_desc_zh=None, software_version=None,
                          legal_status_zh="有效" if r["status"] in ("granted", "valid", "active") else "审查中")
        elif r["ip_type"] == "trademark":
            classes = [8 + _h(seed + "c") % 30, 35, 39]
            detail = dict(abstract_zh=f"商标「{r['title']}」用于第{'、'.join(map(str, classes))}类商品与服务，已在主要出口市场完成布局。",
                          abstract_en=f"Trademark {r['title']} registered in classes {', '.join(map(str, classes))}.",
                          claims_n=None, claim_1_zh=None, inventors=None, ipc_class=None,
                          app_no=f"TM{year}{_h(seed+'tm') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"], expire_date=f"{year + 10}-12-31",
                          trademark_classes="、".join(map(str, classes)),
                          goods_zh=f"第{classes[0]}类：{r['industry'] or '工业'}制品；第35类：进出口代理、广告；第39类：运输与仓储。",
                          design_desc_zh=None, software_version=None, legal_status_zh="已注册")
        elif r["ip_type"] == "design":
            detail = dict(abstract_zh=f"外观设计「{r['title']}」用于{r['industry'] or '产品'}的外观造型，重点在轮廓与按键布局。",
                          abstract_en=None, claims_n=None, claim_1_zh=None, inventors="、".join(inventors),
                          ipc_class=None, app_no=f"DS{year}{_h(seed+'ds') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"], expire_date=f"{year + 15}-12-31",
                          trademark_classes=None, goods_zh=None,
                          design_desc_zh="整体造型圆角矩形，正面为一体化面板，背面为三段式纹理。",
                          software_version=None, legal_status_zh="有效")
        else:  # copyright / software
            detail = dict(abstract_zh=f"软件「{r['title']}」用于{r['industry'] or '业务'}数据采集与流程管理，含权限、报表与接口模块。",
                          abstract_en=None, claims_n=None, claim_1_zh=None, inventors="、".join(inventors),
                          ipc_class=None, app_no=f"CR{year}{_h(seed+'cr') % 90000 + 10000}", pub_no=r["reg_no"],
                          pub_date=r["granted_at"] or r["filed_at"], expire_date=f"{year + 50}-12-31",
                          trademark_classes=None, goods_zh=None, design_desc_zh=None,
                          software_version=f"V{1 + _h(seed+'ver') % 3}.{_h(seed+'ver2') % 9}",
                          legal_status_zh="已登记")
        con.execute(
            """INSERT OR REPLACE INTO ip_detail
               (ip_id,abstract_zh,abstract_en,claims_n,claim_1_zh,inventors,ipc_class,app_no,pub_no,pub_date,
                expire_date,trademark_classes,goods_zh,design_desc_zh,software_version,legal_status_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["ip_id"], detail["abstract_zh"], detail["abstract_en"], detail["claims_n"], detail["claim_1_zh"],
             detail["inventors"], detail["ipc_class"], detail["app_no"], detail["pub_no"], detail["pub_date"],
             detail["expire_date"], detail["trademark_classes"], detail["goods_zh"], detail["design_desc_zh"],
             detail["software_version"], detail["legal_status_zh"], "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _persons(con):
    rows = con.execute(
        """SELECT p.person_uid, p.name_zh, p.name_en, p.gender, p.birth_year, p.country_code,
                  p.province, p.bio FROM persons p"""
    ).fetchall()
    for p in rows:
        seed = "person|" + p["person_uid"]
        edu = _pick(UNIVERSITIES.get(p["country_code"] or "CN", UNIVERSITIES["CN"]), seed + "edu")
        major = _pick(["工商管理", "机械工程", "国际贸易", "会计学", "电子信息工程", "法学"], seed + "major")
        positions = con.execute(
            """SELECT o.role, o.since, e.entity_name FROM officers o JOIN entities e ON e.entity_id=o.entity_id
               WHERE o.person_uid=? ORDER BY o.since LIMIT 4""",
            (p["person_uid"],),
        ).fetchall()
        career = [
            {"from": str(o["since"] or "2015")[:4], "to": "", "org": o["entity_name"], "role": o["role"]}
            for o in positions
        ] or [{"from": "2014", "to": "2018", "org": "本地制造企业", "role": "部门经理"}]
        career.insert(0, {"from": str((p["birth_year"] or 1980) + 22), "to": str((p["birth_year"] or 1980) + 26),
                          "org": edu, "role": f"{major} 本科"})
        summary = (
            f"{p['name_zh']}，{p['birth_year'] or 1980} 年生，{p['province'] or ''}人，"
            f"毕业于{edu}{major}专业，现任{career[-1]['org']}{career[-1]['role']}，"
            f"在{('制造业与国际贸易' if p['country_code']=='CN' else '贸易与供应链')}领域有十余年经验。"
        )
        con.execute(
            """INSERT OR REPLACE INTO person_profile_ext
               (person_uid,summary_zh,summary_en,education_zh,career_json,birth_place,nationality,id_masked,risk_note_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (p["person_uid"], summary,
             f"{p['name_en'] or p['name_zh']} graduated from {edu} and has over ten years of experience in manufacturing and trade.",
             f"{edu} · {major} · 本科", json.dumps(career, ensure_ascii=False),
             f"{p['province'] or ''}", "中国" if p["country_code"] == "CN" else "Việt Nam",
             f"•••• •••• {1000 + _h(seed+'id') % 9000}", "", "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _cases(con):
    rows = con.execute(
        """SELECT c.case_id, c.entity_id, c.case_no, c.cause, c.role, c.court, c.filed_at,
                  c.closed_at, c.amount_usd, c.status, c.result, e.entity_name
           FROM legal_cases c JOIN entities e ON e.entity_id=c.entity_id"""
    ).fetchall()
    for c in rows:
        seed = "case|" + c["case_id"]
        parties = con.execute("SELECT party_role, party_name FROM case_parties WHERE case_id=?", (c["case_id"],)).fetchall()
        facts = (
            f"{c['entity_name']}与相对方因{c['cause']}发生争议。原告主张被告未按约履行义务，"
            f"造成直接经济损失；被告抗辩称履行障碍由外部因素导致。案件由{c['court']}受理，"
            f"标的额约 {int(c['amount_usd'] or 0):,} 美元。"
        )
        claim = f"请求判令被告支付货款及违约金合计 {int(c['amount_usd'] or 0):,} 美元，并承担诉讼费用。"
        judgment = (
            f"法院经审理认为，双方合同关系成立，被告未完全履行交付义务，应承担相应责任。"
            f"判决被告向原告支付 {int((c['amount_usd'] or 0) * 0.82):,} 美元及利息，驳回其余诉讼请求。"
            if c["status"] in ("closed", "已结案")
            else "案件仍在审理中，尚未作出生效判决。"
        )
        filed = c["filed_at"] or "2024-01-01"
        try:
            hearing = (datetime.strptime(str(filed)[:10], "%Y-%m-%d") + timedelta(days=45 + _h(seed + "h") % 60)).strftime("%Y-%m-%d")
        except ValueError:
            hearing = str(filed)[:10]
        con.execute(
            """INSERT OR REPLACE INTO legal_case_detail
               (case_id,facts_zh,claim_zh,judgment_zh,judge,hearing_date,appeal_status,parties_json,evidence_json,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (c["case_id"], facts, claim, judgment, _pick(CASE_JUDGES, seed + "judge"), hearing,
             "未上诉" if c["status"] in ("closed", "已结案") else "待定",
             json.dumps([{"role": p["party_role"], "name": p["party_name"]} for p in parties], ensure_ascii=False),
             json.dumps(["合同原件", "往来函件", "付款凭证", "鉴定意见"], ensure_ascii=False),
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _penalties(con):
    rows = con.execute("SELECT penalty_id, penalty_type, reason, amount_usd, decided_at, status FROM penalties").fetchall()
    for p in rows:
        seed = "pen|" + p["penalty_id"]
        con.execute(
            """INSERT OR REPLACE INTO penalty_detail
               (penalty_id,legal_basis_zh,rectification_zh,payment_status,authority_level,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?)""",
            (p["penalty_id"], PENALTY_BASIS.get(p["penalty_type"], "《行政处罚法》相关规定"),
             f"责令限期整改：{p['reason']}相关问题须在 30 日内完成整改并提交书面报告。",
             _pick(["已缴纳", "已缴纳", "分期缴纳", "整改中"], seed + "pay"),
             _pick(["市级", "省级", "区县级"], seed + "lvl"),
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


def _licenses(con):
    rows = con.execute("SELECT license_id, license_type, authority, issued_at, expires_at, status, scope FROM licenses").fetchall()
    for l in rows:
        seed = "lic|" + l["license_id"]
        con.execute(
            """INSERT OR REPLACE INTO license_detail
               (license_id,scope_detail_zh,conditions_zh,issuing_level,renewal_note_zh,
                source_id,provenance,as_of)
               VALUES (?,?,?,?,?,?,?,?)""",
            (l["license_id"], (l["scope"] or l["license_type"] or "许可事项") + "；许可范围以证书载明为准。",
             LICENSE_CONDITIONS.get(l["license_type"], "须持续符合许可条件，变更事项应事先报批。"),
             _pick(["国家级", "省级", "市级"], seed + "lvl"),
             "到期前 90 日提交延续申请" if l["status"] == "valid" else "已过期，需重新申请",
             "src_syn_demo", PROVENANCE, AS_OF),
        )
    return len(rows)


TYPE_ZH = {"patent": "发明专利", "trademark": "注册商标", "design": "外观设计", "software": "软件著作权"}


def _title_fix(conn):
    rows = conn.execute("SELECT ip_id, entity_id, ip_type, title FROM ip_assets").fetchall()
    n = 0
    for r in rows:
        d = conn.execute("SELECT abstract_zh, design_desc_zh, goods_zh, software_version, claim_1_zh FROM ip_detail WHERE ip_id=?", (r["ip_id"],)).fetchone()
        if not d:
            continue
        ent = conn.execute("SELECT industry, entity_name FROM entities WHERE entity_id=?", (r["entity_id"],)).fetchone()
        ind = (ent["industry"] if ent else "") or ""
        ent_name = (ent["entity_name"] if ent else "") or ""
        kind = TYPE_ZH.get(r["ip_type"], r["ip_type"])
        base = (d["abstract_zh"] or d["design_desc_zh"] or d["goods_zh"] or d["software_version"] or "")
        head = base.split("用于")[0].replace("「", "").replace("」", "").strip()
        pat = r"^(外观设计|发明专利|实用新型|商标|软件著作权)+"
        for _ in range(6):
            head = re.sub(pat, "", head).strip()
        head = re.sub(r"\s+", " ", head)[:24].strip(" ·-")
        title = ("%s · %s" % (head or ind, kind)).strip(" ·")
        conn.execute("UPDATE ip_assets SET title=? WHERE ip_id=?", (title, r["ip_id"]))
        if r["ip_type"] == "patent" and not d["claim_1_zh"]:
            conn.execute("UPDATE ip_detail SET claims_n=COALESCE(claims_n, 8), claim_1_zh=? WHERE ip_id=?",
                         ("一种用于%s的控制方法，其特征在于包括以下步骤：采集运行参数；依据参数生成控制指令；按指令执行并回传状态。" % (ind or "设备"), r["ip_id"]))
        n += 1
    return {"titles": n}



def _final_titles(conn):
    """Authoritative, rebuild-safe titles: entity name + type label."""
    conn.execute("""
        UPDATE ip_assets SET title = COALESCE((
            SELECT substr(e.entity_name, 1, 20) FROM entities e WHERE e.entity_id = ip_assets.entity_id
        ), '企业') || ' · ' || CASE ip_type
            WHEN 'patent' THEN '发明专利'
            WHEN 'trademark' THEN '商标'
            WHEN 'software' THEN '软件著作权'
            WHEN 'design' THEN '外观设计'
            ELSE ip_type END
    """)
    return conn.total_changes

def build(conn: sqlite3.Connection) -> dict:
    return {
        "companies": _company(conn),
        "ip": _ip(conn),
        "persons": _persons(conn),
        "cases": _cases(conn),
        "penalties": _penalties(conn),
        "licenses": _licenses(conn),
        "title_fix": _title_fix(conn),
        "title_fix": _title_fix(conn),
    }
