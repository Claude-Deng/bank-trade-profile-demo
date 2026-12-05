"""Core Vietnam-first presentation dataset for GTI Demo 1.1.

Eight hand-shaped companies, each telling one different intelligence story, plus the
foreign counterparties (buyers, suppliers, intermediaries) that make the relationship
network meaningful. Everything is synthetic and must stay labelled as such.

Run:  python -m gti.datasets.core_demo
Idempotent: rows are replaced by their deterministic ids (CORE01..08, CP01..CP14).
"""
from __future__ import annotations

import random
from datetime import date

from .. import data_tables, db

SEED = 20261205

# Story keys: growth, dependence, expansion, shock, concentration, newcomer, supplier, identity_only
STORIES = [
    {
        "key": "growth", "code": "CORE01", "uid": "vn-core-01",
        "name": "Công ty Cổ phần Điện tử Sao Mai", "en": "Sao Mai Electronics JSC",
        "mst": "0101234501", "province": "Bắc Ninh", "industry": "Điện tử",
        "founded": 2011, "hs": "85", "hs_label": "Electrical machinery",
        "story": "Export value compounds about 3.5% a month; Australia is added as a new market from Jul 2025.",
        "base": 480_000, "growth": 0.035, "currency": "USD",
        "markets": [("US", 0.34, "export"), ("DE", 0.22, "export"), ("JP", 0.16, "export"),
                    ("KR", 0.10, "export"), ("MY", 0.10, "export"), ("NL", 0.08, "export")],
        "buyers": [("Northstar Devices Inc", "San Jose", "CA", "US"),
                   ("Rhein Elektronik GmbH", "Düsseldorf", None, "DE"),
                   ("Kanto Components KK", "Tokyo", None, "JP")],
        "suppliers": [("Shenzhen Micro Parts Co", "Shenzhen", "CN", 0.46),
                      ("Taiwan Chip Supply Ltd", "Taipei", "TW", 0.24),
                      ("Kanto Components KK", "Tokyo", "JP", 0.30)],
        "new_markets": [("AU", 0.06, "export")],
    },
    {
        "key": "dependence", "code": "CORE02", "uid": "vn-core-02",
        "name": "Công ty TNHH Nội thất Gỗ Việt Thành", "en": "Viet Thanh Wood Furniture Co., Ltd",
        "mst": "3702345602", "province": "Bình Dương", "industry": "Nội thất",
        "founded": 2009, "hs": "94", "hs_label": "Furniture",
        "story": "68% of exports go to the United States; a single tariff month cuts the curve.",
        "base": 1_250_000, "growth": 0.004, "currency": "USD",
        "markets": [("US", 0.68, "export"), ("JP", 0.12, "export"), ("AU", 0.10, "export"),
                    ("KR", 0.10, "export")],
        "buyers": [("Harbor Home Furnishings LLC", "High Point", "NC", "US"),
                   ("Pacific Living Inc", "Long Beach", "CA", "US"),
                   ("Sakura Interiors KK", "Osaka", None, "JP")],
        "suppliers": [("Guangdong Timber Trading", "Foshan", "CN", 0.55),
                      ("Malaysia Wood Works Sdn Bhd", "Johor", "MY", 0.45)],
        "shock": ("2025-06", 0.42),
    },
    {
        "key": "expansion", "code": "CORE03", "uid": "vn-core-03",
        "name": "Công ty Cổ phần Cà phê Đắk Lắk Xanh", "en": "Dak Lak Green Coffee JSC",
        "mst": "6003456703", "province": "Đắk Lắk", "industry": "Cà phê",
        "founded": 2014, "hs": "09", "hs_label": "Coffee, tea, spices",
        "story": "EU share climbs from roughly 29% to 53% after Jul 2024; Germany and the Netherlands lead.",
        "base": 620_000, "growth": 0.02, "currency": "VND",
        "markets": [("DE", 0.24, "export"), ("NL", 0.13, "export"), ("IT", 0.08, "export"),
                    ("US", 0.18, "export"), ("JP", 0.12, "export"), ("KR", 0.10, "export"),
                    ("CN", 0.15, "export")],
        "buyers": [("Hanseatic Coffee Import GmbH", "Hamburg", None, "DE"),
                   ("Amsterdam Bean Traders BV", "Rotterdam", None, "NL"),
                   ("Milano Caffè Import SRL", "Milan", None, "IT")],
        "suppliers": [("Highland Farm Supply Co", "Buon Ma Thuot", "VN", 0.6),
                      ("Rhein Verpackung GmbH", "Bremen", "DE", 0.4)],
        "eu_expansion": True,
    },
    {
        "key": "shock", "code": "CORE04", "uid": "vn-core-04",
        "name": "Công ty TNHH Thủy sản Cà Mau Biển Đông", "en": "Ca Mau East Sea Seafood Co., Ltd",
        "mst": "2004567804", "province": "Cà Mau", "industry": "Thủy sản",
        "founded": 2007, "hs": "03", "hs_label": "Fish, crustaceans",
        "story": "A 55% drop in Aug 2025 after losing the main US buyer; raw-material imports fall too.",
        "base": 940_000, "growth": 0.006, "currency": "USD",
        "markets": [("US", 0.52, "export"), ("JP", 0.20, "export"), ("KR", 0.14, "export"),
                    ("CN", 0.14, "export")],
        "buyers": [("Gulf Coast Seafood LLC", "Houston", "TX", "US"),
                   ("Tokyo Fresh Foods KK", "Tokyo", None, "JP")],
        "suppliers": [("Mekong Feed & Ice Co", "Can Tho", "VN", 0.5),
                      ("Thai Cold Chain Supply", "Bangkok", "TH", 0.5)],
        "shock": ("2025-08", 0.55),
        "buyer_loss": ("Gulf Coast Seafood LLC", "2025-08"),
        "import_drop": ("2025-08", 0.5),
    },
    {
        "key": "concentration", "code": "CORE05", "uid": "vn-core-05",
        "name": "Công ty Cổ phần Dệt may Hưng Yên", "en": "Hung Yen Textile & Garment JSC",
        "mst": "0905678905", "province": "Hưng Yên", "industry": "May mặc",
        "founded": 2012, "hs": "61", "hs_label": "Knitted apparel",
        "story": "Three buyers carry 82% of revenue; the largest alone is 46%.",
        "base": 1_050_000, "growth": 0.012, "currency": "USD",
        "markets": [("US", 0.46, "export"), ("SE", 0.20, "export"), ("JP", 0.16, "export"),
                    ("KR", 0.18, "export")],
        "buyers": [("Evergreen Apparel Group", "New York", "NY", "US"),
                   ("Nordic Fashion AB", "Stockholm", None, "SE"),
                   ("Osaka Textile Trading KK", "Osaka", None, "JP")],
        "suppliers": [("Jiangsu Fabric Mill", "Suzhou", "CN", 0.48),
                      ("Daegu Yarn Co", "Daegu", "KR", 0.32),
                      ("Binh Duong Dyeing Co", "Thu Dau Mot", "VN", 0.20)],
        "buyer_concentration": True,
    },
    {
        "key": "newcomer", "code": "CORE06", "uid": "vn-core-06",
        "name": "Công ty TNHH Giày dép Hải Phòng Star", "en": "Hai Phong Star Footwear Co., Ltd",
        "mst": "0206789006", "province": "Hải Phòng", "industry": "Giày dép",
        "founded": 2021, "hs": "64", "hs_label": "Footwear",
        "story": "First export record in Jun 2025; seven months of shipments, still small.",
        "base": 210_000, "growth": 0.05, "currency": "USD",
        "start_month": "2025-06",
        "markets": [("US", 0.55, "export"), ("DE", 0.25, "export"), ("JP", 0.20, "export")],
        "buyers": [("Walkline Distribution LLC", "Atlanta", "GA", "US"),
                   ("Schuh Import GmbH", "Munich", None, "DE")],
        "suppliers": [("Fujian Sole Materials Co", "Jinjiang", "CN", 0.7),
                      ("Local Leather Supply", "Hai Phong", "VN", 0.3)],
    },
    {
        "key": "supplier", "code": "CORE07", "uid": "vn-core-07",
        "name": "Công ty Cổ phần Cơ khí Chính xác An Phát", "en": "An Phat Precision Mechanics JSC",
        "mst": "0107890107", "province": "Hà Nội", "industry": "Cơ khí",
        "founded": 2010, "hs": "84", "hs_label": "Machinery",
        "story": "Imports precision parts from CN/JP/KR and exports assembled modules; CN supplies 61%.",
        "base": 480_000, "growth": 0.03, "currency": "USD",
        "markets": [("JP", 0.34, "export"), ("US", 0.26, "export"), ("DE", 0.18, "export"),
                    ("CN", 0.22, "import")],
        "buyers": [("Nippon Machinery Trading KK", "Nagoya", None, "JP"),
                   ("Midwest Automation LLC", "Chicago", "IL", "US")],
        "suppliers": [("Shenzhen Precision Parts", "Shenzhen", "CN", 0.61),
                      ("Osaka Bearing Co", "Osaka", "JP", 0.22),
                      ("Busan Metal Works", "Busan", "KR", 0.17)],
        "import_share": 0.38,
    },
    {
        "key": "identity_only", "code": "CORE08", "uid": "vn-core-08",
        "name": "Công ty TNHH Nông sản Đồng Tháp Xanh", "en": "Dong Thap Green Agri Co., Ltd",
        "mst": "1408901208", "province": "Đồng Tháp", "industry": "Nông sản",
        "founded": 2018, "hs": "10", "hs_label": "Cereals",
        "story": "Registry identity is complete but there are no trade records and no B/L evidence.",
        "base": 0, "growth": 0, "currency": "USD",
        "markets": [], "buyers": [], "suppliers": [], "no_trade": True,
    },
]

MONTHS = []
y, m = 2023, 1
while (y, m) <= (2025, 12):
    MONTHS.append("%04d-%02d" % (y, m))
    m += 1
    if m == 13:
        y, m = y + 1, 1

COUNTRIES = {"US": "United States", "DE": "Germany", "JP": "Japan", "KR": "South Korea",
             "CN": "China", "MY": "Malaysia", "NL": "Netherlands", "AU": "Australia",
             "IT": "Italy", "TH": "Thailand", "VN": "Vietnam",
             "TW": "Taiwan", "SE": "Sweden"}

COUNTRIES_VI = {"TW": "Đài Loan", "SE": "Thụy Điển"}


def _usd(amount_vnd, rate):
    return round(amount_vnd * rate, 2) if rate else amount_vnd


def _fx(conn, month):
    row = conn.execute("SELECT rate FROM fx_rates WHERE base_currency='USD' AND quote_currency='VND' AND as_of LIKE ?",
                       (month + "%",)).fetchone()
    return float(row["rate"]) if row else 25_000.0


def _counterparties(conn, rng):
    """Create / refresh foreign buyers, suppliers and intermediaries."""
    made = {}
    for story in STORIES:
        for kind, items in (("buyer", story.get("buyers", [])), ("supplier", story.get("suppliers", []))):
            for i, item in enumerate(items):
                if kind == "buyer":
                    name, city, state, cc = item
                else:
                    name, city, cc, _share = item
                    state = None
                key = (name, cc)
                if key in made:
                    continue
                n = len(made) + 1
                uid = "cp-%02d" % n
                eid = "CP%02d" % n
                if cc == "VN":
                    # local supplier stays in the background pool but is linked by name only
                    made[key] = {"uid": None, "name": name, "country": cc}
                    continue
                conn.execute(
                    """INSERT OR REPLACE INTO entities
                       (entity_id, entity_name, uid, country_code, legal_name, english_name, native_name,
                        entity_type, industry, province, city, established_year, scale_factor,
                        data_status, identity_status, source_id, registration_status)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (eid, name, uid, cc, name, name, name, "counterparty", "Trade",
                     city, city, 1995 + (n % 25), 1.0, "synthetic", "none", "src_syn_vn", "active"))
                made[key] = {"uid": uid, "name": name, "country": cc, "kind": kind}
    return made


def _buyer_rows(conn):
    """Named importers used by B/L evidence, one row per buyer name."""
    rows = {}
    for story in STORIES:
        for name, city, state, cc in story.get("buyers", []):
            rows.setdefault(name, {"name": name, "city": city, "state": state, "cc": cc})
    for i, b in enumerate(rows.values(), start=1):
        bid = "BC%03d" % i
        b["id"] = bid
        conn.execute(
            """INSERT OR REPLACE INTO buyers
               (buyer_id, name, city, state, country, country_code, data_status)
               VALUES (?,?,?,?,?,?,?)""",
            (bid, b["name"], b["city"], b["state"], COUNTRIES.get(b["cc"], b["cc"]), b["cc"], "synthetic"))
    return rows


def _weights(markets):
    return [w for _c, w, _d in markets]


def _month_value(base, growth, idx, rng, shock=None, start_idx=0):
    trend = base * ((1 + growth) ** (idx - start_idx))
    noise = rng.uniform(0.82, 1.18)
    val = trend * noise
    if shock and MONTHS[idx] == shock[0]:
        val *= (1 - shock[1])
    return max(val, 0)


def _hs6(chapter, entity_id, month, partner):
    """Deterministic six-digit code per (entity, month, partner), chapter-derived."""
    codes = data_tables.HS6.get(chapter) or []
    if not codes:
        return chapter
    return codes[data_tables._digest("%s|%s|%s|%s" % (entity_id, month, partner, chapter)) % len(codes)]


def _story_entity(conn, story, cp, buyers):
    rng = random.Random(SEED + int(story["code"][-2:]))
    eid, uid = story["code"], story["uid"]
    conn.execute(
        """INSERT OR REPLACE INTO entities
           (entity_id, entity_name, uid, country_code, legal_name, native_name, english_name,
            short_name, entity_type, industry, province, city, established_year, scale_factor,
            data_status, identity_status, source_id, registration_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (eid, story["name"], uid, "VN", story["name"], story["name"], story["en"],
         story["en"].split(" ")[0], "company", story["industry"], story["province"],
         story["province"], story["founded"], 1.0, "synthetic", "synthetic_match",
         "src_syn_vn", "active"))
    conn.execute("DELETE FROM entity_identifiers WHERE entity_uid=?", (uid,))
    conn.execute("""INSERT INTO entity_identifiers
                    (entity_uid, country_code, identifier_type, identifier_value, issuing_authority,
                     verification_status, synthetic, source_id)
                    VALUES (?,?,?,?,?,?,?,?)""",
                 (uid, "VN", "MST", story["mst"], "GDT (Vietnam, synthetic)",
                  "unverified", 1, "src_syn_vn"))
    conn.execute("UPDATE entities SET identity_status='synthetic_match' WHERE entity_id=?", (eid,))
    conn.execute(
        """UPDATE entities
           SET display_name_en = COALESCE(display_name_en, english_name),
               name_translation_status = CASE WHEN english_name IS NOT NULL
                   THEN 'demo_curated' ELSE name_translation_status END,
               data_status = COALESCE(data_status, 'synthetic')
           WHERE entity_id = ?""", (eid,))

    if story.get("no_trade"):
        return 0, 0

    start_idx = MONTHS.index(story["start_month"]) if story.get("start_month") else 0
    markets = list(story["markets"])
    if story.get("eu_expansion"):
        markets = [("DE", 0.30, "export"), ("NL", 0.15, "export"), ("IT", 0.08, "export"),
                   ("US", 0.14, "export"), ("JP", 0.10, "export"), ("KR", 0.08, "export"),
                   ("CN", 0.15, "export")]
    shock = story.get("shock")
    trade_rows = 0
    for idx in range(start_idx, len(MONTHS)):
        month = MONTHS[idx]
        total = _month_value(story["base"], story["growth"], idx, rng, shock, start_idx)
        if total <= 0:
            continue
        rate = _fx(conn, month)
        # export side: weights are normalised so the import share stays what the story says
        exp_total = total * (1 - story.get("import_share", 0))
        exp_weight = sum(w for _cc, w, d in markets if d == "export") or 1.0
        for cc, w, direction in markets:
            if direction != "export":
                continue
            w = w / exp_weight
            if story.get("eu_expansion") and month < "2024-07" and cc in ("DE", "NL", "IT"):
                w *= 0.55
            if story.get("new_markets") and month >= "2025-07":
                pass
            amt_usd = round(exp_total * w * rng.uniform(0.9, 1.1), 2)
            if amt_usd < 1000:
                continue
            trade_rows += 1
            conn.execute(
                """INSERT OR REPLACE INTO trade_records
                   (record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country, currency, amount_original, amount_usd, quantity, unit, transit_flag, source, country_code, source_id, fx_rate, fx_as_of, hs_version, partner_entity_uid, data_status, original_hs_code, hs_code_status, classification_method, classification_confidence)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("C%s%s%s" % (eid[2:], month.replace("-", ""), cc), eid, month, "export",
                 _hs6(story["hs"], eid, month, cc), story["hs"], cc, story["currency"],
                 round(amt_usd / rate, 2) if story["currency"] == "VND" else amt_usd,
                 amt_usd, round(amt_usd / 3.2, 1), "kg", 0, "synthetic-vn", "VN", "src_syn_vn",
                 rate, month + "-28", "HS2017",
                 (cp.get((story["buyers"][0][0], cc), {}) or {}).get("uid") if story.get("buyers") else None,
                 "synthetic", story["hs"], "synthetic_inferred",
                 "deterministic_allocation_from_chapter", 0))
        if story.get("new_markets") and month >= "2025-07":
            for cc, w, _d in story["new_markets"]:
                amt_usd = round(exp_total * w, 2)
                trade_rows += 1
                conn.execute(
                    """INSERT OR REPLACE INTO trade_records
                       (record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country, currency, amount_original, amount_usd, quantity, unit, transit_flag, source, country_code, source_id, fx_rate, fx_as_of, hs_version, partner_entity_uid, data_status, original_hs_code, hs_code_status, classification_method, classification_confidence)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ("C%s%s%s" % (eid[2:], month.replace("-", ""), cc), eid, month, "export",
                     _hs6(story["hs"], eid, month, cc), story["hs"], cc, story["currency"],
                     amt_usd, amt_usd, round(amt_usd / 3.2, 1), "kg", 0, "synthetic-vn", "VN",
                     "src_syn_vn", rate, month + "-28", "HS2017", None, "synthetic",
                     story["hs"], "synthetic_inferred",
                     "deterministic_allocation_from_chapter", 0))
        # import side (raw materials / components)
        if story.get("suppliers"):
            imp_total = total * story.get("import_share", 0.22)
            for name, city, cc, share in story["suppliers"]:
                if cc == "VN":
                    continue
                amt = round(imp_total * share * rng.uniform(0.85, 1.15), 2)
                if amt < 800:
                    continue
                if story.get("import_drop") and month >= story["import_drop"][0]:
                    amt *= (1 - story["import_drop"][1])
                if amt < 500:
                    continue
                trade_rows += 1
                conn.execute(
                    """INSERT OR REPLACE INTO trade_records
                       (record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country, currency, amount_original, amount_usd, quantity, unit, transit_flag, source, country_code, source_id, fx_rate, fx_as_of, hs_version, partner_entity_uid, data_status, original_hs_code, hs_code_status, classification_method, classification_confidence)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ("C%s%sI%s" % (eid[2:], month.replace("-", ""), cc), eid, month, "import",
                     _hs6("84" if story["hs"] != "84" else "73", eid, month, cc + "I"),
                     "84" if story["hs"] != "84" else "73", cc, "USD", amt, amt,
                     round(amt / 4.1, 1), "kg", 0, "synthetic-vn", "VN", "src_syn_vn",
                     rate, month + "-28", "HS2017", cp.get((name, cc), {}).get("uid"), "synthetic",
                     "84" if story["hs"] != "84" else "73", "synthetic_inferred",
                     "deterministic_allocation_from_chapter", 0))
    return trade_rows, len(MONTHS) - start_idx


def _bl_rows(conn, story, buyers, rng):
    """B/L evidence is allocated from the month's actual export value per market.

    One buyer per market takes the whole market by default, so the buyer mix always
    matches the country mix that the story describes; a story may override this with
    an explicit ``buyer_shares`` mapping.
    """
    if story.get("no_trade") or not story.get("buyers"):
        return 0
    ports = {"US": ("VNSGN", "USLAX"), "DE": ("VNSGN", "DEHAM"), "JP": ("VNSGN", "JPTYO"),
             "KR": ("VNSGN", "KRPUS"), "NL": ("VNSGN", "NLRTM"), "AU": ("VNSGN", "AUSYD"),
             "IT": ("VNSGN", "ITGOA"), "SE": ("VNSGN", "SESTO"), "GB": ("VNSGN", "GBFXT")}
    by_cc = {}
    for name, city, state, cc in story["buyers"]:
        by_cc.setdefault(cc, []).append(name)
    overrides = story.get("buyer_shares") or {}
    start = MONTHS.index(story["start_month"]) if story.get("start_month") else 0
    made = 0
    for month in MONTHS[start:]:
        rows = conn.execute(
            "SELECT partner_country, SUM(amount_usd) FROM trade_records "
            "WHERE entity_id=? AND month=? AND direction='export' GROUP BY partner_country",
            (story["code"], month)).fetchall()
        for cc, total in rows:
            names = by_cc.get(cc)
            if not names or cc not in ports or not total:
                continue
            active = [n for n in names if not (
                story.get("buyer_loss") and n == story["buyer_loss"][0]
                and month >= story["buyer_loss"][1])]
            if not active:
                continue
            # weights are normalised, so the split can never exceed the month's customs value
            weights = {n: overrides.get(n, 1.0 / len(active)) * rng.uniform(0.96, 1.04)
                       for n in active}
            total_w = sum(weights.values()) or 1.0
            for name in active:
                share = weights[name] / total_w
                amount = round(float(total) * share, 2)
                if amount < 5_000:
                    continue
                made += 1
                b = buyers[name]
                conn.execute(
                    """INSERT OR REPLACE INTO bl_records
                       (bl_no, entity_id, importer_id, exporter_name, hs_code, product_desc, quantity,
                        weight_kg, amount_usd, origin_country, dest_country, port_loading, port_discharge,
                        declaration_date, data_type, source_platform, source_id, data_status)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ("BL%s%s%02d" % (story["code"][-2:], month.replace("-", ""), made),
                     story["code"], b["id"], story["name"], story["hs"] + "0",
                     "%s shipment" % story["hs_label"], round(amount / 3.4, 1),
                     round(amount / 0.9, 1), amount, "VN", cc,
                     ports[cc][0], ports[cc][1], month + "-15", "B/L",
                     "Synthetic B/L", "src_syn_vn", "synthetic"))
    return made


VN_INDUSTRIES = {
    "Điện tử": "Electronics", "Nội thất": "Furniture", "Cà phê": "Coffee",
    "Thủy sản": "Seafood", "May mặc": "Garments", "Giày dép": "Footwear",
    "Cơ khí": "Machinery", "Nông sản": "Agriculture", "Vật liệu xây dựng": "Building materials",
}


def _countries(conn):
    """Reference labels for markets that only appear through counterparties."""
    for code, label in (("TW", "Taiwan"), ("SE", "Sweden")):
        conn.execute(
            "INSERT OR IGNORE INTO countries (code, label, label_en, label_vi) VALUES (?,?,?,?)",
            (code, label, label, COUNTRIES_VI.get(code, label)))


def _industries(conn):
    for vi, en in VN_INDUSTRIES.items():
        conn.execute("INSERT OR REPLACE INTO industries (industry, label_en, country_code) VALUES (?,?,?)",
                     (vi, en, "VN"))


def build(conn=None):
    own = conn is None
    conn = conn or db.connect()
    conn.execute("DELETE FROM trade_records WHERE entity_id LIKE 'CORE%'")
    conn.execute("DELETE FROM bl_records WHERE entity_id LIKE 'CORE%'")
    conn.execute("DELETE FROM counterparties WHERE uid LIKE 'CP%'") if False else None
    rng = random.Random(SEED)
    _industries(conn)
    _countries(conn)
    buyers = _buyer_rows(conn)
    cp = _counterparties(conn, rng)
    total_trade = total_bl = 0
    for story in STORIES:
        t, _n = _story_entity(conn, story, cp, buyers)
        b = _bl_rows(conn, story, buyers, random.Random(SEED + 100 + int(story["code"][-2:])))
        total_trade += t
        total_bl += b
    stale = [r[0] for r in conn.execute(
        "SELECT uid FROM entities WHERE entity_type='counterparty' AND uid LIKE 'cp-%'")]
    keep = {v["uid"] for v in cp.values() if v.get("uid")}
    for uid in stale:
        if uid not in keep:
            conn.execute("DELETE FROM entities WHERE uid=?", (uid,))
    conn.commit()
    if own:
        conn.close()
    return {"trade_rows": total_trade, "bl_rows": total_bl, "entities": len(STORIES)}


if __name__ == "__main__":
    print(build())
