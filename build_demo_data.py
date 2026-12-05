# -*- coding: utf-8 -*-
"""生成银行授信 demo 用的合成进出口数据（虚构，仅供演示）。

输出：
  entities.csv / entity_aliases.csv / trade_records.csv / hs_chapters.csv / countries.csv
  demo.db  (SQLite，含 5 个指标视图)
  demo_cases.csv (预置演示剧本)

用法：python build_demo_data.py
"""
import csv
import math
import os
import random
import sqlite3
import datetime as dt

random.seed(20261203)
BASE = os.path.dirname(os.path.abspath(__file__))
MONTHS = []
y, m = 2025, 1
while (y, m) <= (2026, 9):
    MONTHS.append("%04d-%02d" % (y, m))
    m += 1
    if m == 13:
        y, m = y + 1, 1

PROVINCES = {
    "广东": ["深圳", "东莞", "佛山", "广州", "中山"],
    "浙江": ["宁波", "杭州", "义乌", "温州", "绍兴"],
    "江苏": ["苏州", "无锡", "南通", "常州"],
    "山东": ["青岛", "烟台", "潍坊"],
    "福建": ["厦门", "泉州", "福州"],
    "上海": ["上海"],
    "北京": ["北京"],
    "天津": ["天津"],
    "四川": ["成都"],
    "湖北": ["武汉"],
    "河南": ["郑州"],
    "河北": ["石家庄"],
    "辽宁": ["沈阳", "大连"],
    "安徽": ["合肥"],
    "江西": ["南昌"],
    "湖南": ["长沙"],
    "重庆": ["重庆"],
    "陕西": ["西安"],
}
ZIHao = "恒晟 瑞霖 嘉禾 泰昌 宏炬 明远 博深 海纳 新程 卓远 联恒 鑫源 万隆 弘毅 建丰 华灿 中启 天骥 迅驰 屹立 锦程 润泽 立本 尚品 优可 汇通 盛世 德昌 安泰 达成 正泰 恒信 广源 永泰 隆昌 兴发 金鹏 华美 立信 三和 四方 百川 千帆 万向 东升 南方 北方 东海 长江 黄河 珠江 泰山 华山 嵩山 衡山 昆仑 天山".split()
SUFFIX = ["电子科技", "精密制造", "家具", "服饰", "纺织", "五金制品", "机械", "塑料制品", "实业", "进出口贸易", "供应链管理"]

INDUSTRY_HS = {
    "电子": [84, 85],
    "家具": [94, 95],
    "服饰": [61, 62],
    "五金": [73, 76],
    "机械": [84, 87],
    "塑料": [39, 84],
    "综合贸易": [39, 48, 61, 62, 73, 76, 84, 85, 87, 94, 95],
}
INDUSTRY_COUNTRY = {
    "电子": {"US": 22, "DE": 12, "JP": 10, "KR": 9, "VN": 9, "MY": 8, "NL": 6, "IN": 6, "TH": 5, "SG": 5, "AU": 4, "BR": 2, "AE": 2},
    "家具": {"US": 24, "DE": 10, "AU": 10, "MY": 10, "GB": 7, "NL": 6, "FR": 5, "SG": 6, "JP": 6, "AE": 5, "CA": 6, "KR": 5},
    "服饰": {"US": 26, "DE": 10, "JP": 12, "GB": 8, "AU": 7, "FR": 6, "ES": 5, "NL": 5, "KR": 6, "CA": 6, "AE": 5, "BR": 4},
    "五金": {"US": 18, "DE": 12, "VN": 10, "TH": 9, "IN": 9, "ID": 8, "MY": 8, "BR": 6, "MX": 6, "TR": 5, "AE": 5, "PL": 4},
    "机械": {"US": 20, "DE": 14, "IN": 10, "RU": 8, "BR": 8, "AE": 7, "ID": 7, "TH": 7, "VN": 7, "MX": 6, "SA": 4, "ZA": 2},
    "塑料": {"US": 16, "VN": 12, "TH": 10, "ID": 9, "IN": 9, "MY": 9, "PH": 6, "DE": 8, "NL": 5, "MX": 6, "TR": 5, "EG": 5},
    "综合贸易": {"US": 18, "DE": 10, "MY": 9, "VN": 9, "TH": 8, "SG": 7, "ID": 7, "JP": 8, "KR": 7, "AU": 6, "NL": 5, "IN": 6},
}
HS = {
    39: ("塑料及其制品", [3907, 3923, 3926, 3917]),
    48: ("纸及纸板", [4802, 4819, 4821]),
    61: ("针织服装", [6109, 6110, 6104, 6112]),
    62: ("非针织服装", [6203, 6204, 6205, 6206]),
    73: ("钢铁制品", [7308, 7318, 7326, 7310]),
    76: ("铝及其制品", [7604, 7616, 7606]),
    84: ("机械器具", [8471, 8481, 8413, 8450]),
    85: ("电机电气", [8517, 8544, 8528, 8536]),
    87: ("车辆及零件", [8708, 8703, 8714]),
    94: ("家具寝具", [9403, 9401, 9405]),
    95: ("玩具运动用品", [9503, 9506, 9504]),
}
COUNTRIES = {
    "MY": "马来西亚", "VN": "越南", "TH": "泰国", "SG": "新加坡", "ID": "印度尼西亚", "PH": "菲律宾",
    "US": "美国", "DE": "德国", "NL": "荷兰", "GB": "英国", "FR": "法国", "ES": "西班牙", "PL": "波兰",
    "JP": "日本", "KR": "韩国", "IN": "印度", "AU": "澳大利亚", "CA": "加拿大", "MX": "墨西哥",
    "BR": "巴西", "RU": "俄罗斯", "AE": "阿联酋", "SA": "沙特阿拉伯", "ZA": "南非", "TR": "土耳其",
    "EG": "埃及",
}
RATES = {"USD": 1.0, "EUR": 1.08, "CNY": 0.139, "MYR": 0.223, "JPY": 0.0066}


def uscc(region_code):
    body = "91" + region_code + "".join(random.choice("0123456789ABCDEFGHJKLMNPQRTUWXY") for _ in range(9))
    return body + random.choice("0123456789ABCDEFGHJKLMNPQRTUWXY")


def season(month_idx, month_no):
    # 1-2 月春节回落，9-11 月出口旺季
    base = {1: 0.62, 2: 0.55, 3: 1.02, 4: 1.05, 5: 1.0, 6: 1.03, 7: 1.0, 8: 1.06, 9: 1.12, 10: 1.15, 11: 1.12, 12: 1.02}[month_no]
    return base


def make_entities():
    rows, aliases = [], []
    used = set()
    industries = ["电子", "家具", "服饰", "五金", "机械", "塑料", "综合贸易"]
    weights = [22, 14, 16, 12, 14, 10, 12]
    provs = list(PROVINCES.keys())
    for i in range(300):
        for _ in range(40):
            z = random.choice(ZIHao) + random.choice(SUFFIX) + "有限公司"
            if z not in used:
                used.add(z)
                break
        prov = random.choice(provs)
        city = random.choice(PROVINCES[prov])
        ind = random.choices(industries, weights=weights)[0]
        for kw, forced in (("服饰", "服饰"), ("纺织", "服饰"), ("服装", "服饰"),
                           ("电子", "电子"), ("科技", "电子"), ("半导体", "电子"),
                           ("家具", "家具"), ("家居", "家具"), ("木业", "家具"),
                           ("机械", "机械"), ("装备", "机械"), ("精密", "机械"),
                           ("塑料", "塑料"), ("化工", "塑料"), ("新材料", "塑料"),
                           ("五金", "五金"), ("金属", "五金")):
            if kw in z:
                ind = forced
                break
        scale = math.exp(random.gauss(13.4, 0.95))  # 月均出口额 USD
        eid = "E%04d" % (i + 1)
        rows.append({
            "entity_id": eid,
            "entity_name": z,
            "uscc": uscc("4403" if prov == "广东" else "3302"),
            "province": prov,
            "city": city,
            "industry": ind,
            "established_year": random.randint(1998, 2021),
            "scale_factor": round(scale, 2),
            "credit_rating_hint": random.choice(["A", "A-", "BBB+", "BBB", "BB+"]),
            "status": "active",
            "note": "",
        })
    # 同名不同主体（消歧演示）
    rows[10]["entity_name"] = rows[11]["entity_name"]
    rows[10]["industry"] = rows[11]["industry"]
    rows[10]["note"] = "同名不同主体"
    rows[11]["note"] = "同名不同主体"
    # 曾用名 / 简称
    rows[20]["note"] = "含曾用名"
    aliases += [
        {"entity_id": rows[20]["entity_id"], "alias": rows[20]["entity_name"].replace("有限公司", ""), "alias_type": "简称"},
        {"entity_id": rows[20]["entity_id"], "alias": "原" + rows[20]["entity_name"][:4] + "贸易有限公司", "alias_type": "曾用名"},
        {"entity_id": rows[21]["entity_id"], "alias": rows[21]["entity_name"].replace("有限公司", "（深圳）有限公司"), "alias_type": "分支表述"},
    ]
    return rows, aliases


def build_records(entities):
    recs = []
    special = {
        3: "shock", 7: "shock", 15: "shock",
        30: "growth", 31: "growth",
        40: "decline", 41: "decline",
        50: "new",
        60: "gap", 61: "gap",
        70: "nodata",
    }
    for idx, e in enumerate(entities):
        kind = special.get(idx, "")
        if kind == "nodata":
            continue
        chapters = INDUSTRY_HS[e["industry"]]
        cw = {c: random.uniform(1, 6) for c in chapters}
        tot_cw = sum(cw.values())
        cw = {k: v / tot_cw for k, v in cw.items()}
        cnt_w = INDUSTRY_COUNTRY[e["industry"]]
        tot_cnt = sum(cnt_w.values())
        cnt_w = {k: v / tot_cnt for k, v in cnt_w.items()}
        for mi, mo in enumerate(MONTHS):
            yr, mn = int(mo[:4]), int(mo[5:])
            if kind == "new" and mo < "2026-03":
                continue
            if kind == "gap" and "2025-07" <= mo <= "2025-09":
                continue
            trend = 1.0
            if kind == "growth":
                trend = 1.055 ** mi
            elif kind == "decline":
                trend = 0.972 ** mi
            total = e["scale_factor"] * season(mi, mn) * trend * random.gauss(1.0, 0.16)
            if kind == "shock" and mo == "2026-08":
                total *= 0.42
            total = max(total, 5000)
            n = random.choices([2, 3, 4, 5, 6, 7, 8], weights=[8, 16, 22, 20, 16, 10, 8])[0]
            use = cw
            if kind == "shock" and mo == "2026-08":
                top = max(cw, key=cw.get)
                use = {k: v for k, v in cw.items() if k != top}
                s = sum(use.values())
                use = {k: v / s for k, v in use.items()}
                n = max(n, 3)
            w = [random.uniform(0.6, 1.6) for _ in range(n)]
            sw = sum(w)
            month_rows = []
            for k in range(n):
                amt = total * w[k] / sw
                ch = random.choices(list(use.keys()), weights=list(use.values()))[0]
                hd = random.choice(HS[ch][1])
                ctry = random.choices(list(cnt_w.keys()), weights=list(cnt_w.values()))[0]
                direction = "E" if random.random() < 0.72 else "I"
                cur = random.choices(["USD", "EUR", "CNY", "MYR", "JPY"], weights=[70, 12, 10, 5, 3])[0]
                amt_usd = round(amt, 2)
                orig = round(amt_usd / RATES[cur], 2)
                month_rows.append({
                    "record_id": "",
                    "entity_id": e["entity_id"],
                    "month": mo,
                    "direction": direction,
                    "hs_code": "%04d" % hd,
                    "hs_chapter": "%02d" % ch,
                    "partner_country": ctry,
                    "currency": cur,
                    "amount_original": orig,
                    "amount_usd": amt_usd,
                    "quantity": round(random.uniform(10, 4000), 1),
                    "unit": random.choice(["KG", "PCS", "SET", "M2"]),
                    "transit_flag": 0,
                    "source": "synthetic",
                })
            # 转口只标在小额记录上，避免一条大额被标成转口就把整月打空
            small = [r for r in month_rows if r["amount_usd"] <= 0.25 * total]
            if small and random.random() < 0.12:
                random.choice(small)["transit_flag"] = 1
            for r in month_rows:
                r["record_id"] = "T%06d" % (len(recs) + 1)
                recs.append(r)
    # 脏数据注入
    for r in random.sample(recs, 8):
        r["hs_code"] = ""
        r["source"] = "synthetic_dirty_missing_hs"
    for r in random.sample(recs, 5):
        r["amount_usd"] = 0.0
        r["source"] = "synthetic_dirty_zero_amount"
    for r in random.sample(recs, 3):
        r["amount_usd"] = -abs(r["amount_usd"])
        r["source"] = "synthetic_dirty_return"
    for r, v in zip(random.sample(recs, 10), ["MALAYSIA", "VN ", "united states", "MY", "TH", "Germany", "ID ", "SG", "jp", "AE"]):
        r["partner_country"] = v
        r["source"] = "synthetic_dirty_country_text"
    for r in random.sample(recs, 2):
        d = dict(r)
        d["record_id"] = "T%06d" % (len(recs) + 1)
        d["source"] = "synthetic_duplicate"
        recs.append(d)
    return recs


SCHEMA = """
DROP VIEW IF EXISTS v_entity_month;
DROP VIEW IF EXISTS v_entity_profile;
DROP VIEW IF EXISTS v_hs_structure;
DROP VIEW IF EXISTS v_partner_mix;
DROP VIEW IF EXISTS v_coverage;
DROP VIEW IF EXISTS v_anomaly;
DROP TABLE IF EXISTS trade_records;
DROP TABLE IF EXISTS entities;
DROP TABLE IF EXISTS entity_aliases;
DROP TABLE IF EXISTS hs_chapters;
DROP TABLE IF EXISTS countries;
DROP TABLE IF EXISTS country_aliases;
DROP TABLE IF EXISTS metric_catalog;

CREATE TABLE entities (
  entity_id TEXT PRIMARY KEY, entity_name TEXT, uscc TEXT, province TEXT, city TEXT,
  industry TEXT, established_year INT, scale_factor REAL, credit_rating_hint TEXT, status TEXT, note TEXT
);
CREATE TABLE entity_aliases (entity_id TEXT, alias TEXT, alias_type TEXT);
CREATE TABLE trade_records (
  record_id TEXT, entity_id TEXT, month TEXT, direction TEXT,
  hs_code TEXT, hs_chapter TEXT, partner_country TEXT, currency TEXT,
  amount_original REAL, amount_usd REAL, quantity REAL, unit TEXT, transit_flag INT, source TEXT
);
CREATE TABLE hs_chapters (chapter TEXT PRIMARY KEY, label TEXT);
CREATE TABLE countries (code TEXT PRIMARY KEY, label TEXT);
-- 采购数据里的国别写法千奇百怪，这一层做归一（演示：MALAYSIA/united states 等）
CREATE TABLE country_aliases (raw TEXT PRIMARY KEY, code TEXT);
-- 指标目录（L1 的核心资产，银行评审会逐条看）
CREATE TABLE metric_catalog (
  metric_id TEXT PRIMARY KEY, label TEXT, definition TEXT, unit TEXT, grain TEXT, source_view TEXT, owner TEXT
);

CREATE INDEX ix_tr_entity_month ON trade_records(entity_id, month);
CREATE INDEX ix_tr_month ON trade_records(month);

-- 口径：申报月、USD、transit_flag=1 为转口（默认不计入本口径）
CREATE VIEW v_entity_month AS
SELECT entity_id, month,
       SUM(CASE WHEN direction='E' AND amount_usd>0 THEN amount_usd ELSE 0 END) AS export_usd,
       SUM(CASE WHEN direction='I' AND amount_usd>0 THEN amount_usd ELSE 0 END) AS import_usd,
       SUM(CASE WHEN amount_usd>0 THEN amount_usd ELSE 0 END) AS total_usd,
       COUNT(*) AS records
FROM trade_records
WHERE transit_flag=0 AND amount_usd>0
GROUP BY entity_id, month;

CREATE VIEW v_coverage AS
SELECT e.entity_id,
       COUNT(DISTINCT m.month) AS months_present,
       MIN(m.month) AS first_month,
       MAX(m.month) AS last_month,
       (SELECT COUNT(*) FROM (SELECT DISTINCT month FROM v_entity_month)) AS months_in_dataset
FROM entities e LEFT JOIN v_entity_month m ON m.entity_id=e.entity_id
GROUP BY e.entity_id;

CREATE VIEW v_entity_profile AS
WITH base AS (
  SELECT entity_id, MONTH AS m, export_usd, import_usd, total_usd FROM v_entity_month
),
last12 AS (
  SELECT entity_id, SUM(export_usd) e12, SUM(import_usd) i12, SUM(total_usd) t12
  FROM base WHERE m > '2025-09' GROUP BY entity_id
),
-- 同比用等长窗口：2026 年 1-9 月 vs 2025 年 1-9 月（21 个月数据只能这样比，README 已写明口径）
ytd26 AS (SELECT entity_id, SUM(total_usd) v FROM base WHERE m BETWEEN '2026-01' AND '2026-09' GROUP BY entity_id),
ytd25 AS (SELECT entity_id, SUM(total_usd) v FROM base WHERE m BETWEEN '2025-01' AND '2025-09' GROUP BY entity_id)
SELECT e.entity_id, e.entity_name, e.industry, e.province,
       c.months_present, c.first_month, c.last_month,
       ROUND(COALESCE(l.e12,0),2) AS export_12m,
       ROUND(COALESCE(l.i12,0),2) AS import_12m,
       ROUND(COALESCE(l.t12,0),2) AS total_12m,
       ROUND(COALESCE(y26.v,0),2) AS ytd26_usd,
       ROUND(COALESCE(y25.v,0),2) AS ytd25_usd,
       ROUND((COALESCE(y26.v,0)-COALESCE(y25.v,0)) / NULLIF(y25.v,0) * 100, 1) AS yoy_ytd_pct
FROM entities e
JOIN v_coverage c ON c.entity_id=e.entity_id
LEFT JOIN last12 l ON l.entity_id=e.entity_id
LEFT JOIN ytd26 y26 ON y26.entity_id=e.entity_id
LEFT JOIN ytd25 y25 ON y25.entity_id=e.entity_id;

CREATE VIEW v_hs_structure AS
SELECT t.entity_id, t.hs_chapter, COALESCE(h.label,'') AS label,
       ROUND(SUM(t.amount_usd),2) AS usd,
       ROUND(SUM(t.amount_usd) * 100.0 / SUM(SUM(t.amount_usd)) OVER (PARTITION BY t.entity_id), 1) AS share_pct
FROM trade_records t LEFT JOIN hs_chapters h ON h.chapter=t.hs_chapter
WHERE t.transit_flag=0 AND t.amount_usd>0 AND t.hs_code<>''
GROUP BY t.entity_id, t.hs_chapter;

CREATE VIEW v_partner_mix AS
SELECT t.entity_id, COALESCE(a.code, UPPER(TRIM(t.partner_country))) AS country,
       ROUND(SUM(t.amount_usd),2) AS usd,
       ROUND(SUM(t.amount_usd) * 100.0 / SUM(SUM(t.amount_usd)) OVER (PARTITION BY t.entity_id), 1) AS share_pct
FROM trade_records t
LEFT JOIN country_aliases a ON LOWER(TRIM(t.partner_country)) = LOWER(a.raw)
WHERE t.transit_flag=0 AND t.amount_usd>0
GROUP BY t.entity_id, COALESCE(a.code, UPPER(TRIM(t.partner_country)));

-- 环比异常：只比“相邻月”，且两侧金额都要够大，否则小基数会放大成几万倍
CREATE VIEW v_anomaly AS
WITH m AS (
  SELECT entity_id, month, total_usd FROM v_entity_month WHERE total_usd >= 20000
)
SELECT cur.entity_id, cur.month, ROUND(cur.total_usd) AS total_usd,
       ROUND((cur.total_usd - prev.total_usd) * 100.0 / prev.total_usd, 1) AS mom_pct
FROM m cur
JOIN m prev
  ON prev.entity_id = cur.entity_id
 AND prev.month = strftime('%Y-%m', date(cur.month || '-01', '-1 month'))
WHERE prev.total_usd >= 100000 AND ABS((cur.total_usd - prev.total_usd) / prev.total_usd) > 0.30;

-- 重复报关候选（银行最在意重复计算；这里只给候选，人工或规则再判）
CREATE VIEW v_duplicate_candidates AS
SELECT entity_id, month, hs_code, ROUND(amount_usd, 2) AS amount_usd, COUNT(*) AS n,
       GROUP_CONCAT(record_id) AS record_ids
FROM trade_records
WHERE amount_usd > 0
GROUP BY entity_id, month, hs_code, ROUND(amount_usd, 2)
HAVING COUNT(*) > 1;
"""


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    entities, aliases = make_entities()
    recs = build_records(entities)
    write_csv(os.path.join(BASE, "entities.csv"), entities, list(entities[0].keys()))
    write_csv(os.path.join(BASE, "entity_aliases.csv"), aliases, ["entity_id", "alias", "alias_type"])
    write_csv(os.path.join(BASE, "trade_records.csv"), recs, list(recs[0].keys()))
    write_csv(os.path.join(BASE, "hs_chapters.csv"),
              [{"chapter": "%02d" % k, "label": v[0]} for k, v in sorted(HS.items())], ["chapter", "label"])
    write_csv(os.path.join(BASE, "countries.csv"),
              [{"code": k, "label": v} for k, v in sorted(COUNTRIES.items())], ["code", "label"])

    db = os.path.join(BASE, "demo.db")
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO entities VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    [(e["entity_id"], e["entity_name"], e["uscc"], e["province"], e["city"], e["industry"],
                      e["established_year"], e["scale_factor"], e["credit_rating_hint"], e["status"], e["note"])
                     for e in entities])
    con.executemany("INSERT INTO entity_aliases VALUES (?,?,?)",
                    [(a["entity_id"], a["alias"], a["alias_type"]) for a in aliases])
    con.executemany("INSERT INTO trade_records VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(r["record_id"], r["entity_id"], r["month"], r["direction"], r["hs_code"], r["hs_chapter"],
                      r["partner_country"], r["currency"], r["amount_original"], r["amount_usd"], r["quantity"],
                      r["unit"], r["transit_flag"], r["source"]) for r in recs])
    con.executemany("INSERT INTO hs_chapters VALUES (?,?)", [("%02d" % k, v[0]) for k, v in HS.items()])
    con.executemany("INSERT INTO countries VALUES (?,?)", [(k, v) for k, v in COUNTRIES.items()])
    con.executemany("INSERT INTO country_aliases VALUES (?,?)", [
        ("malaysia", "MY"), ("united states", "US"), ("usa", "US"), ("germany", "DE"),
        ("jp", "JP"), ("vn", "VN"), ("th", "TH"), ("sg", "SG"),
    ])
    con.executemany("INSERT INTO metric_catalog VALUES (?,?,?,?,?,?,?)", [
        ("trade_monthly", "月度进出口额",
         "按申报月汇总；金额为报关金额，USD；排除转口(transit_flag=1)与退货(金额<=0)", "USD", "企业×月", "v_entity_month", "数据组"),
        ("trade_ytd_yoy", "年初至今同比",
         "2026年1-9月 vs 2025年1-9月，等长窗口；基数为 0 时返回 NULL，不显示百分比", "%", "企业", "v_entity_profile", "数据组"),
        ("hs_structure", "HS 章节结构",
         "近 12 个月按 HS 二位章节的金额与占比；HS 缺失的记录不进章节视图，单独计入「未分类」", "%", "企业×章节", "v_hs_structure", "数据组"),
        ("partner_mix", "贸易伙伴占比",
         "近 12 个月按伙伴国占比，国别经 country_aliases 归一；无法归一的保留原文并标黄", "%", "企业×国别", "v_partner_mix", "数据组"),
        ("data_coverage", "数据覆盖度",
         "有报关记录的月份数 / 数据集中月份数(21)；缺失月份清单随卡片返回，用于提示「数据不足」", "月", "企业", "v_coverage", "数据组"),
        ("anomaly_mom", "环比异常",
         "相邻月环比绝对值 >30%、当月 >=2 万美元且上月 >=10 万美元；仅提示，不判定原因", "%", "企业×月", "v_anomaly", "数据组"),
        ("duplicate_candidates", "重复报关候选",
         "同企业+同月+同HS+同金额的记录组，供人工复核，不自动剔除", "组", "企业×月×HS", "v_duplicate_candidates", "数据组"),
    ])
    con.commit()

    # 演示剧本
    cases = [
        ("C1", entities[3]["entity_id"], "单月暴跌", "2026-08 环比 -58%，主因主力章节消失，可下钻"),
        ("C2", entities[30]["entity_id"], "高增长", "连续 18 个月上行，同比 +90% 以上"),
        ("C3", entities[40]["entity_id"], "持续下滑", "同比 -30% 左右，需人工解释"),
        ("C4", entities[50]["entity_id"], "新主体", "只有 2026-03 起的数据，覆盖度告警"),
        ("C5", entities[60]["entity_id"], "数据缺口", "2025-07~09 缺失，页面须显式提示"),
        ("C6", entities[70]["entity_id"], "查无数据", "主体存在但无报关记录，应答“未覆盖”"),
        ("C7", entities[10]["entity_id"], "同名消歧", "与 %s 同名，需按统一社会信用代码区分" % entities[11]["entity_id"]),
        ("C8", entities[20]["entity_id"], "曾用名", "可用别名命中，展示匹配置信度"),
    ]
    write_csv(os.path.join(BASE, "demo_cases.csv"), [
        {"case_id": c[0], "entity_id": c[1], "scenario": c[2], "expect": c[3]} for c in cases],
        ["case_id", "entity_id", "scenario", "expect"])

    cur = con.execute("SELECT COUNT(*), SUM(amount_usd>0), MIN(month), MAX(month) FROM trade_records").fetchone()
    print("entities=%d records=%d months=%s~%s" % (len(entities), cur[0], cur[2], cur[3]))
    print("total_usd=%.0f" % con.execute("SELECT SUM(amount_usd) FROM trade_records WHERE amount_usd>0 AND transit_flag=0").fetchone()[0])
    for eid in [cases[0][1], cases[1][1], cases[5][1]]:
        row = con.execute("SELECT entity_name, months_present, total_12m, yoy_ytd_pct FROM v_entity_profile WHERE entity_id=?", (eid,)).fetchone()
        print("sample:", eid, row)
    con.close()
    print("done ->", BASE)


if __name__ == "__main__":
    main()
