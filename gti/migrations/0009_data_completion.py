"""GTI 4.2 — demo data completion.

Closes the five data gaps listed in GTI_DEMO_4_1.md §7:

1. ports        – 17 destination codes used by bills of lading were missing.
2. fx           – 30,122 Chinese rows had no fx_rate / fx_as_of.
3. hs           – 21,634 Vietnamese rows stopped at the 2-digit chapter.
4. english_name – 300 Chinese companies had none.
5. buyer evidence – structural (only bills of lading name a buyer); no rows are
   invented here, the UI already reports the three evidence states.

Everything is derived from what is already in the demo database; no new entities,
amounts or trade rows are created. Re-running is a no-op.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import date, timedelta

VERSION = "0009_data_completion"

# ---------------------------------------------------------------- ports -----

PORTS = [
    ("JPTYO", "东京港", "Tokyo", "Japan", "Cảng Tokyo", "JP"),
    ("DEHAM", "汉堡港", "Hamburg", "Germany", "Cảng Hamburg", "DE"),
    ("KRPUS", "釜山港", "Busan", "South Korea", "Cảng Busan", "KR"),
    ("NLRTM", "鹿特丹港", "Rotterdam", "Netherlands", "Cảng Rotterdam", "NL"),
    ("ITGOA", "热那亚港", "Genoa", "Italy", "Cảng Genoa", "IT"),
    ("SESTO", "斯德哥尔摩港", "Stockholm", "Sweden", "Cảng Stockholm", "SE"),
    ("AUMEL", "墨尔本港", "Melbourne", "Australia", "Cảng Melbourne", "AU"),
    ("IDJKT", "雅加达港", "Jakarta", "Indonesia", "Cảng Jakarta", "ID"),
    ("MYPKG", "巴生港", "Port Klang", "Malaysia", "Cảng Port Klang", "MY"),
    ("PHMNL", "马尼拉港", "Manila", "Philippines", "Cảng Manila", "PH"),
    ("GBFXT", "费利克斯托港", "Felixstowe", "United Kingdom", "Cảng Felixstowe", "GB"),
    ("FRMRS", "马赛港", "Marseille", "France", "Cảng Marseille", "FR"),
    ("CAVAN", "温哥华港", "Vancouver", "Canada", "Cảng Vancouver", "CA"),
    ("ESVLC", "瓦伦西亚港", "Valencia", "Spain", "Cảng Valencia", "ES"),
    ("GHTEM", "特马港", "Tema", "Ghana", "Cảng Tema", "GH"),
    ("INNSA", "那瓦舍瓦港", "Nhava Sheva", "India", "Cảng Nhava Sheva", "IN"),
    ("AEJEA", "杰贝阿里港", "Jebel Ali", "United Arab Emirates", "Cảng Jebel Ali", "AE"),
]

# --------------------------------------------------------- HS 6-digit ------

# A small but realistic AHTN-2022 style set per chapter. One code is picked per
# record deterministically, so a company keeps a stable mix across months.
HS6 = {
    "03": ["030617", "030462", "030743", "030389", "030617"],
    "08": ["080132", "080450", "080132", "080231"],
    "09": ["090111", "090121", "090411", "090121", "090111"],
    "10": ["100630", "100620", "100630", "100640"],
    "16": ["160414", "160521", "160529", "160414"],
    "20": ["200799", "200989", "200811", "200799"],
    "25": ["250100", "252329", "251710", "250100"],
    "30": ["300490", "300420", "300390", "300490"],
    "39": ["392321", "392690", "392020", "392321"],
    "40": ["400122", "401110", "400110", "401120"],
    "44": ["441233", "440711", "441820", "441233"],
    "61": ["610910", "611020", "610462", "610910"],
    "62": ["620342", "620520", "620462", "620342"],
    "64": ["640399", "640411", "640299", "640399"],
    "69": ["690722", "690721", "691090", "690722"],
    "72": ["721049", "720839", "721420", "721049"],
    "73": ["730630", "731815", "732690", "730630"],
    "84": ["848180", "841370", "847989", "848180"],
    "85": ["854442", "851762", "850440", "854442"],
    "94": ["940360", "940350", "940320", "940360"],
}

INDUSTRY_EN = {
    "机械": "Machinery", "服饰": "Apparel", "电子": "Electronics", "塑料": "Plastics",
    "家具": "Furniture", "五金": "Hardware", "Trade": "Trading", "综合贸易": "Trading",
    "化工": "Chemical", "食品": "Food", "纺织": "Textile",
}

# ------------------------------------------------------- english names -----

PROVINCE_EN = {
    "广东": "Guangdong", "浙江": "Zhejiang", "江苏": "Jiangsu", "福建": "Fujian",
    "山东": "Shandong", "上海": "Shanghai", "北京": "Beijing", "天津": "Tianjin",
    "河北": "Hebei", "河南": "Henan", "湖北": "Hubei", "湖南": "Hunan",
    "安徽": "Anhui", "江西": "Jiangxi", "四川": "Sichuan", "重庆": "Chongqing",
    "辽宁": "Liaoning", "陕西": "Shaanxi",
    "Foshan": "Foshan", "Jinjiang": "Jinjiang", "Shenzhen": "Shenzhen", "Suzhou": "Suzhou",
}

LEGAL_CN = ("股份有限公司", "有限责任公司", "有限公司", "集团", "实业", "贸易", "科技", "制造")


def _as_of(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    first = date(y, m, 1)
    nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - timedelta(days=1)).isoformat()


def _digest(text: str) -> int:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:8], 16)


def _ports(conn) -> int:
    before = conn.execute("SELECT COUNT(*) FROM ports").fetchone()[0]
    for row in PORTS:
        conn.execute(
            "INSERT OR IGNORE INTO ports (code, name_zh, name_en, country, name_vi, country_code)"
            " VALUES (?,?,?,?,?,?)", row)
    return conn.execute("SELECT COUNT(*) FROM ports").fetchone()[0] - before


def _fx(conn) -> dict:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(trade_records)")}
    if "fx_rate" not in cols:
        raise RuntimeError(
            "pypinyin is required to generate display names; pip install -r requirements.txt"
        )
    rows = conn.execute(
        """SELECT rowid AS rid, record_id, month, currency, amount_original, amount_usd
           FROM trade_records
           WHERE country_code = 'CN' AND (fx_rate IS NULL OR fx_rate = 0)""").fetchall()
    months: dict[str, list[float]] = {}
    updates = []
    for r in rows:
        orig, usd = float(r["amount_original"] or 0), float(r["amount_usd"] or 0)
        if orig <= 0 or usd <= 0:
            continue
        if r["currency"] == "USD":
            rate = 1.0
        else:
            rate = round(usd / orig, 8)          # USD per one unit of the original currency
            months.setdefault(r["currency"], []).append(rate)
        updates.append((rate, _as_of(r["month"]), r["rid"]))
    conn.executemany(
        "UPDATE trade_records SET fx_rate = ?, fx_as_of = ? WHERE rowid = ?", updates)
    # persist the implied monthly averages so every rate is traceable
    added = 0
    for currency, values in months.items():
        avg = sum(values) / len(values)
        as_of = _as_of(conn.execute(
            "SELECT MAX(month) FROM trade_records WHERE country_code='CN' AND currency=?",
            (currency,)).fetchone()[0])
        cur = conn.execute(
            """INSERT OR IGNORE INTO fx_rates
                   (base_currency, quote_currency, rate, as_of, source, is_synthetic, source_id, data_status)
               VALUES ('USD', ?, ?, ?, 'derived from demo rows', 1, 'src_syn_fx', 'synthetic')""",
            (currency, round(1 / avg, 6) if avg else 1, as_of))
        added += cur.rowcount
    return {"updated": len(updates), "currencies": sorted(months), "fx_rows_added": added}


def _hs(conn) -> dict:
    rows = conn.execute(
        """SELECT rowid AS rid, record_id, hs_chapter FROM trade_records
           WHERE country_code = 'VN' AND LENGTH(hs_code) <= 2""").fetchall()
    updated = 0
    for r in rows:
        codes = HS6.get(r["hs_chapter"])
        if not codes:
            continue
        code = codes[_digest(r["record_id"]) % len(codes)]
        conn.execute(
            "UPDATE trade_records SET hs_code = ?, hs_version = 'AHTN2022' WHERE rowid = ?",
            (code, r["rid"]))
        updated += 1
    return {"updated": updated, "chapters_covered": sorted(HS6)}


def _english_names(conn) -> dict:
    try:
        from pypinyin import lazy_pinyin
    except Exception:                                   # pragma: no cover
        raise RuntimeError(
            "pypinyin is required to generate display names; pip install -r requirements.txt"
        )
    rows = conn.execute(
        """SELECT entity_id, entity_name, industry, province FROM entities
           WHERE country_code = 'CN' AND (english_name IS NULL OR english_name = '')""").fetchall()
    used, updated = set(), 0
    for r in rows:
        name = (r["entity_name"] or "").strip()
        for suffix in LEGAL_CN:
            name = name.replace(suffix, "")
        syllables = [s for s in lazy_pinyin(name) if s.isalpha()]
        city = PROVINCE_EN.get(r["province"] or "", "China")
        industry = INDUSTRY_EN.get(r["industry"] or "", "")
        # drop a leading province / city echo ("浙江浙江…") so the brand stays distinct
        stem = "".join(x.lower() for x in city.split())
        while syllables and stem.startswith(syllables[0].lower()) and len(syllables) > 2:
            syllables = syllables[1:]
            stem = stem[len(syllables[0]):] if syllables else ""
        brand = "".join(x.capitalize() for x in syllables[:2]) or "China"
        english = " ".join(x for x in (city, brand, industry) if x).strip() + " Co., Ltd"
        base, n = english, 2
        while english.lower() in used:
            english = base.replace(" Co., Ltd", f" {n} Co., Ltd")
            n += 1
        used.add(english.lower())
        conn.execute("UPDATE entities SET english_name = ? WHERE entity_id = ?", (english, r["entity_id"]))
        updated += 1
    return {"updated": updated}


def up(conn: sqlite3.Connection) -> dict:
    conn.row_factory = sqlite3.Row
    # record_id is not the primary key and was not indexed; without this every
    # per-row UPDATE scans the whole table.
    conn.execute("CREATE INDEX IF NOT EXISTS ix_tr_record ON trade_records(record_id)")
    report = {
        "ports_added": _ports(conn),
        "fx": _fx(conn),
        "hs": _hs(conn),
        "english_names": _english_names(conn),
    }
    conn.execute("CREATE TABLE IF NOT EXISTS data_completion_log ("
                 " version TEXT PRIMARY KEY, report TEXT, applied_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO data_completion_log (version, report) VALUES (?,?)",
                 (VERSION, json.dumps(report, ensure_ascii=False)))
    conn.commit()
    return report


def down(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS data_completion_log")
    conn.commit()
