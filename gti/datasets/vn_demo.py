#!/usr/bin/env python
"""Synthetic Vietnam dataset (Phase 1).

    python gti/datasets/vn_demo.py --entities 800 --force

Writes, all tagged with source_id = src_syn_vn:
  entities            ~800 Vietnamese exporters / importers / registry-only firms
  entity_identifiers  MST (tax code); a few rows also carry a distinct ERN
  trade_records       36 months (2023-01 .. 2025-12), VND original + USD column
  fx_rates            monthly USD/VND and EUR/VND ("SBV-like" synthetic series)
  buyers, bl_records  overseas importers and bills of lading for part of them

Everything is synthetic and reproducible from the seed. Nothing here is market
data and the FX series is not an official SBV publication.
"""

import argparse
import datetime as dt
import math
import os
import random
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from gti import db  # noqa: E402

SEED = 20251205
SOURCE = "src_syn_vn"
FX_SOURCE = "src_syn_fx"
MONTHS = ["%d-%02d" % (y, m) for y in (2023, 2024, 2025) for m in range(1, 13)]

LEGAL_FORMS = ["Công ty TNHH", "Công ty Cổ phần", "Công ty TNHH MTV", "Tập đoàn"]
BRANDS = ["An Bình", "Bình Minh", "Đại Phát", "Đông Á", "Hồng Hà", "Hưng Thịnh",
          "Kim Long", "Lâm Việt", "Minh Phát", "Nam Sơn", "Ngọc Hà", "Phú Quý",
          "Quang Minh", "Tân Thịnh", "Thiên Phú", "Trường Giang", "Vạn Xuân",
          "Việt Hưng", "Vĩnh Cửu", "Xuân Thành", "Á Châu", "Bảo Long", "Cửu Long",
          "Duy Tân", "Gia Định", "Hoàng Gia", "Mekong", "Phương Nam", "Sao Việt",
          "Thái Dương", "Hòa Bình", "Tiến Đạt"]
INDUSTRY_WORD = {
    "Dệt may": "May mặc", "Giày dép": "Giày dép", "Gỗ và nội thất": "Nội thất",
    "Thủy sản": "Thủy sản", "Gạo": "Lương thực", "Cà phê": "Cà phê", "Hạt điều": "Hạt điều",
    "Cao su": "Cao su", "Điện tử": "Điện tử", "Cơ khí": "Cơ khí", "Nhựa": "Nhựa",
    "Thép": "Thép", "Thực phẩm chế biến": "Thực phẩm", "Dược phẩm": "Dược phẩm",
    "Vật liệu xây dựng": "Vật liệu",
}
INDUSTRY_HS = {
    "Dệt may": ["61", "62"], "Giày dép": ["64"], "Gỗ và nội thất": ["44", "94"],
    "Thủy sản": ["03"], "Gạo": ["10"], "Cà phê": ["09"], "Hạt điều": ["08"],
    "Cao su": ["40"], "Điện tử": ["85"], "Cơ khí": ["84"], "Nhựa": ["39"],
    "Thép": ["72"], "Thực phẩm chế biến": ["16", "20"], "Dược phẩm": ["30"],
    "Vật liệu xây dựng": ["25", "69"],
}
INDUSTRY_EN = {
    "Dệt may": "Garment", "Giày dép": "Footwear", "Gỗ và nội thất": "Furniture",
    "Thủy sản": "Seafood", "Gạo": "Rice", "Cà phê": "Coffee", "Hạt điều": "Cashew",
    "Cao su": "Rubber", "Điện tử": "Electronics", "Cơ khí": "Machinery", "Nhựa": "Plastics",
    "Thép": "Steel", "Thực phẩm chế biến": "Food", "Dược phẩm": "Pharma",
    "Vật liệu xây dựng": "Materials",
}
# Core-demo industry labels reuse the same rule table.
INDUSTRY_ALIASES = {"Nội thất": "Gỗ và nội thất", "May mặc": "Dệt may", "Nông sản": "Gạo"}

# Industry -> realistic export markets (country, weight).
INDUSTRY_MARKETS = {
    "Dệt may": [("US", 34), ("DE", 14), ("JP", 12), ("KR", 10), ("GB", 8), ("NL", 5), ("CA", 5), ("AU", 4)],
    "Giày dép": [("US", 38), ("DE", 16), ("JP", 10), ("KR", 8), ("GB", 8), ("NL", 5), ("CA", 5)],
    "Gỗ và nội thất": [("US", 42), ("JP", 14), ("AU", 10), ("KR", 8), ("DE", 8), ("GB", 5)],
    "Thủy sản": [("US", 26), ("JP", 20), ("KR", 14), ("CN", 12), ("AU", 8), ("DE", 6), ("NL", 4)],
    "Gạo": [("PH", 18), ("ID", 14), ("MY", 12), ("CN", 12), ("GH", 8), ("US", 6), ("AE", 6)],
    "Cà phê": [("DE", 18), ("US", 16), ("IT", 10), ("JP", 10), ("NL", 8), ("KR", 8), ("ES", 6)],
    "Hạt điều": [("US", 24), ("NL", 14), ("CN", 14), ("DE", 10), ("AU", 8), ("JP", 6)],
    "Cao su": [("CN", 34), ("IN", 16), ("MY", 10), ("DE", 8), ("KR", 8), ("JP", 6)],
    "Điện tử": [("US", 30), ("CN", 16), ("JP", 12), ("KR", 12), ("DE", 10), ("NL", 6), ("IN", 6)],
    "Cơ khí": [("US", 24), ("JP", 16), ("DE", 12), ("CN", 12), ("KR", 10), ("AU", 8)],
    "Nhựa": [("US", 22), ("CN", 18), ("JP", 12), ("DE", 10), ("KR", 8), ("MY", 6)],
    "Thép": [("US", 18), ("CN", 18), ("IT", 10), ("DE", 10), ("KR", 8), ("MY", 8), ("ID", 6)],
    "Thực phẩm chế biến": [("US", 22), ("JP", 16), ("KR", 12), ("AU", 10), ("DE", 8), ("CN", 8)],
    "Dược phẩm": [("US", 20), ("DE", 14), ("JP", 12), ("FR", 10), ("GB", 8), ("KR", 8)],
    "Vật liệu xây dựng": [("US", 18), ("AU", 14), ("JP", 12), ("KR", 10), ("PH", 10), ("ID", 8)],
}

# Industries that genuinely import inputs, with the chapters they buy.
IMPORT_HS = {
    "Điện tử": ["85", "84"], "Cơ khí": ["84", "73"], "Nhựa": ["39"], "Thép": ["72"],
    "Dược phẩm": ["30"], "Thực phẩm chế biến": ["84"], "Vật liệu xây dựng": ["84"],
}

PARTNER_MIX = {
    "US": 26, "JP": 13, "KR": 9, "CN": 10, "DE": 8, "NL": 5, "GB": 4, "FR": 3,
    "AU": 6, "CA": 4, "IN": 4, "TH": 3, "MY": 2, "ID": 1, "AE": 2,
}
BUYER_COUNTRIES = ["US", "DE", "JP", "KR", "NL", "GB", "FR", "AU", "CA", "IN"]
BUYER_NAMES = ["Northwind Trading", "Pacific Rim Imports", "Golden Gate Wholesale",
               "Harbor Line Co", "Meridian Sourcing", "Bluewater Distribution",
               "Sunrise Retail Group", "Union Trade Partners", "Evergreen Supply",
               "Atlas Import House", "Crescent Commerce", "Summit Merchants"]
CITY_BY_COUNTRY = {"US": ["Los Angeles, CA", "Newark, NJ", "Houston, TX", "Seattle, WA"],
                   "DE": ["Hamburg", "Bremen"], "JP": ["Tokyo", "Osaka"],
                   "KR": ["Busan", "Incheon"], "NL": ["Rotterdam"],
                   "GB": ["Felixstowe", "London"], "FR": ["Marseille"],
                   "AU": ["Sydney", "Melbourne"], "CA": ["Vancouver"],
                   "IN": ["Nhava Sheva"]}


def month_end(month):
    y, m = int(month[:4]), int(month[5:])
    nxt = dt.date(y + (m == 12), 1 if m == 12 else m + 1, 1)
    return (nxt - dt.timedelta(days=1)).isoformat()


def build_fx(conn, rng):
    """Synthetic monthly series shaped like the SBV central rate."""
    rows = []
    usd = 23450.0
    eur = 25480.0
    for i, month in enumerate(MONTHS):
        usd *= 1 + rng.gauss(0.0025, 0.0035)
        eur *= 1 + rng.gauss(0.0015, 0.0045)
        as_of = month_end(month)
        rows.append(("USD", "VND", round(usd, 2), as_of, "SBV (synthetic)", 1))
        rows.append(("EUR", "VND", round(eur, 2), as_of, "SBV (synthetic)", 1))
    conn.executemany(
        """INSERT OR REPLACE INTO fx_rates
           (base_currency, quote_currency, rate, as_of, source, is_synthetic)
           VALUES (?,?,?,?,?,?)""", rows)
    return {(r[0], r[3][:7]): r[2] for r in rows}


def usd_rate(fx, currency, month):
    """USD per one unit of `currency`, derived from the monthly VND series."""
    usd = fx.get(("USD", month))
    if not usd:
        return 0.0
    if currency == "USD":
        return 1.0
    if currency == "VND":
        return round(1.0 / usd, 10)
    other = fx.get((currency, month))
    return round(other / usd, 8) if other else 0.0


def make_entities(rng, provinces, industries, n_trade, n_registry, n_gap, n_new):
    total = n_trade + n_registry + n_gap + n_new
    combos = [(form, ind, brand) for form in LEGAL_FORMS for ind in industries for brand in BRANDS]
    rng.shuffle(combos)
    if total > len(combos):
        raise SystemExit("not enough name combinations: %d > %d" % (total, len(combos)))
    out = []
    for seq, (form, industry, brand) in enumerate(combos[:total], start=1):
        province_code, province_name, province_en = rng.choice(provinces)
        word = INDUSTRY_WORD[industry]
        name = "%s %s %s" % (form, word, brand)
        uid = "vn-%04d" % seq
        etype = "exporter" if len(out) < n_trade else "registry_only"
        out.append({
            "uid": uid, "entity_id": "V%04d" % seq, "name": name, "brand": brand,
            "industry": industry, "province_code": province_code, "province": province_name,
            "province_en": province_en,
            "english_name": "%s %s Co., Ltd" % (brand, INDUSTRY_EN[industry]),
            "short_name": "%s %s" % (word, brand),
            "established": rng.randint(1996, 2021),
            "type": etype,
            "scale": math.exp(rng.gauss(0, 0.85)),
            "start": "2023-01", "end": "2025-12",
        })
    # scripted stories at the end
    tail = out[-3:]
    tail[0].update(etype="exporter", start="2023-01")          # shock story
    tail[1].update(etype="exporter", start="2025-05")          # new entrant
    tail[2].update(etype="exporter", start="2023-01")          # no B/L evidence
    return out


def trade_rows(rng, entity, fx, shock_uid, no_evidence_uid):
    hs = INDUSTRY_HS[entity["industry"]]
    ind = entity["industry"]
    mix = INDUSTRY_MARKETS.get(ind) or [(p, PARTNER_MIX[p]) for p in PARTNER_MIX]
    partners = [p for p, _w in mix]
    weights = [w for _p, w in mix]
    import_hs = IMPORT_HS.get(ind)
    rows = []
    base = 3.2e9 * entity["scale"]
    for idx, month in enumerate(MONTHS):
        if month < entity["start"]:
            continue
        if entity["uid"] == no_evidence_uid and month in ("2024-02", "2024-03"):
            continue
        seasonal = 1 + 0.16 * math.sin((idx % 12) / 12 * 2 * math.pi)
        trend = 1 + 0.006 * idx
        noise = math.exp(rng.gauss(0, 0.22))
        soe = 1.0
        if entity["uid"] == shock_uid and month in ("2025-09", "2025-10"):
            soe = 0.42 if month == "2025-09" else 0.55
        vnd = base * seasonal * trend * noise * soe
        cur = "VND"
        if rng.random() < 0.06:
            cur = "EUR"
        amount = vnd if cur == "VND" else vnd / fx.get(("EUR", month), 26000)
        rate = usd_rate(fx, cur, month)
        direction = "export"
        chapter = rng.choice(hs)
        if import_hs and rng.random() < 0.15:
            direction = "import"
            chapter = rng.choice(import_hs)
            amount *= 0.35
        rows.append((
            entity["entity_id"], month, direction, chapter, cur,
            round(amount, 2), round(amount * rate, 2),
            rng.choices(partners, weights=weights, k=1)[0], rng.choice([0, 0, 0, 0, 1]),
        ))
    return rows


def build_buyers(conn, rng, count):
    conn.execute("DELETE FROM bl_records WHERE source_platform = 'vn-synthetic'")
    ids = [r[0] for r in conn.execute("SELECT buyer_id FROM buyers").fetchall()]
    new = []
    for i in range(count):
        country = rng.choice(BUYER_COUNTRIES)
        name = "%s %s" % (rng.choice(BUYER_NAMES), rng.choice(["LLC", "GmbH", "Pte Ltd", "Co", "SA"]))
        city = rng.choice(CITY_BY_COUNTRY[country])
        bid = "B-VN%03d" % (i + 1)
        new.append((bid, name, city, country))
    conn.executemany("INSERT OR REPLACE INTO buyers (buyer_id, name, city, country) VALUES (?,?,?,?)", new)
    return [r[0] for r in new], ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entities", type=int, default=800)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    rng = random.Random(SEED)
    conn = db.connect()

    existing = conn.execute("SELECT COUNT(*) FROM entities WHERE country_code='VN'").fetchone()[0]
    if existing and not args.force:
        raise SystemExit("VN entities already present (%d). Re-run with --force." % existing)
    if args.force:
        conn.execute("DELETE FROM trade_records WHERE source_id=?", (SOURCE,))
        conn.execute("DELETE FROM entity_identifiers WHERE source_id=?", (SOURCE,))
        conn.execute("DELETE FROM entities WHERE country_code='VN' AND entity_id NOT LIKE 'CORE%'")
        conn.execute("DELETE FROM fx_rates WHERE source=? ", ("SBV (synthetic)",))
        conn.execute("DELETE FROM bl_records WHERE source_platform='vn-synthetic'")

    provinces = [(r[0], r[1], r[2]) for r in conn.execute(
        "SELECT code, name_native, name_en FROM ref_geographies WHERE country_code='VN' AND level='province'")]
    raw_industries = [r[0] for r in conn.execute(
        "SELECT industry FROM industries WHERE country_code='VN'")]
    industries = []
    for name in raw_industries:
        key = INDUSTRY_ALIASES.get(name, name)
        if key in INDUSTRY_MARKETS and key not in industries:
            industries.append(key)
    if not provinces or not industries:
        raise SystemExit("run migrations first (scripts/migrate.py)")

    fx = build_fx(conn, rng)
    n_trade = int(args.entities * 0.70)
    n_reg = int(args.entities * 0.16)
    n_gap = int(args.entities * 0.10)
    n_new = args.entities - n_trade - n_reg - n_gap

    ents = make_entities(rng, provinces, industries, n_trade, n_reg, n_gap, n_new)
    shock_uid = ents[-3]["uid"]
    no_evidence_uid = ents[-1]["uid"]

    rows_entities, rows_ids = [], []
    for e in ents:
        rows_entities.append((
            e["entity_id"], e["name"], e["name"], e["english_name"], e["short_name"],
            e["uid"], "VN", e["name"], e["province"], e["province"], e["industry"],
            e["english_name"], "company", e["established"], e["scale"], None,
            "active", SOURCE, "2026-12-05 00:00:00", "2026-12-05 00:00:00",
            "synthetic", "synthetic_match",
        ))
        mst = "%010d" % rng.randint(1000000000, 9999999999)
        rows_ids.append((e["uid"], "VN", "MST", mst, "Cục Thuế", "verified", SOURCE))
        if rng.random() < 0.06:                       # a few firms also carry an ERN
            ern = "%010d-%03d" % (int(mst), rng.randint(1, 5))
            rows_ids.append((e["uid"], "VN", "ERN", ern, "Sở KH&ĐT", "verified", SOURCE))

    conn.executemany(
        """INSERT INTO entities
           (entity_id, entity_name, native_name, english_name, short_name, uid, country_code,
            legal_name, province, city, industry, trading_name, entity_type, established_year,
            scale_factor, credit_rating_hint, status, source_id, created_at, updated_at,
            data_status, identity_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", rows_entities)
    conn.executemany(
        """INSERT OR IGNORE INTO entity_identifiers
           (entity_uid, country_code, identifier_type, identifier_value, issuing_authority,
            verification_status, source_id, synthetic) VALUES (?,?,?,?,?,?,?,1)""", rows_ids)

    trade = []
    rec = 0
    for e in ents:
        if e["type"] != "exporter":
            continue
        for row in trade_rows(rng, e, fx, shock_uid, no_evidence_uid):
            eid, month, direction, hs, cur, amount, amount_usd, partner, transit = row
            rec += 1
            trade.append(("VN%07d" % rec, eid, month, direction, hs, hs[:2], partner, cur,
                          amount, amount_usd,
                          usd_rate(fx, cur, month), month_end(month), "kg",
                          round(amount_usd / 4.2, 2), transit, "synthetic-vn",
                          "VN", SOURCE, "HS2017"))
    conn.executemany(
        """INSERT INTO trade_records
           (record_id, entity_id, month, direction, hs_code, hs_chapter, partner_country,
            currency, amount_original, amount_usd, fx_rate, fx_as_of, unit, quantity,
            transit_flag, source, country_code, source_id, hs_version)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", trade)

    # --- bills of lading for the largest exporters -------------------------
    # Amounts are allocated from the exporter's own monthly trade rows, so a B/L can
    # never exceed the customs value it is evidence for.
    buyers_new, _ = build_buyers(conn, rng, 60)
    buyer_by_cc = {}
    for bid, name, city, country in [(r["buyer_id"], r["name"], r["city"], r["country"])
                                     for r in conn.execute(
                                         "SELECT buyer_id, name, city, country FROM buyers "
                                         "WHERE buyer_id LIKE 'B-VN%'")]:
        buyer_by_cc.setdefault(country, []).append(bid)
    ports = {"US": "USNYC", "DE": "DEHAM", "JP": "JPTYO", "KR": "KRPUS", "NL": "NLRTM",
             "GB": "GBFXT", "AU": "AUMEL", "CN": "CNSHA", "MY": "MYPKG", "IN": "INNSA",
             "IT": "ITGOA", "FR": "FRMRS", "CA": "CAVAN", "TH": "THBKK", "ID": "IDJKT",
             "PH": "PHMNL", "AE": "AEJEA", "ES": "ESVLC", "GH": "GHTEM", "CI": "CIABJ"}
    exporters = sorted([e for e in ents if e["type"] == "exporter"],
                       key=lambda e: -e["scale"])[:90]
    bl_rows = []
    for i, e in enumerate(exporters):
        if e["uid"] == no_evidence_uid:
            continue
        rows = conn.execute(
            "SELECT month, partner_country, amount_usd FROM trade_records "
            "WHERE entity_id=? AND direction='export' ORDER BY month",
            (e["entity_id"],)).fetchall()
        if not rows:
            continue
        for k, idx in enumerate(rng.sample(range(len(rows)), min(len(rows), rng.randint(3, 9)))):
            r = rows[idx]
            cc = r["partner_country"]
            amount = round(r["amount_usd"] * rng.uniform(0.35, 0.88), 2)
            if amount < 3000:
                continue
            bids = buyer_by_cc.get(cc) or buyers_new
            bl_rows.append((
                "VNBL%06d%02d" % (i + 1, k + 1), e["entity_id"], rng.choice(bids),
                e["name"], rng.choice(INDUSTRY_HS[INDUSTRY_ALIASES.get(e["industry"], e["industry"])]),
                "%s cargo" % INDUSTRY_EN[INDUSTRY_ALIASES.get(e["industry"], e["industry"])],
                round(amount / 3.4, 1), round(amount / 0.9, 1), amount, "VN",
                cc, "VNSGN", ports.get(cc, "VNSGN"),
                "%s-%02d" % (r["month"], rng.randint(1, 28)), "B/L", "vn-synthetic"))
    conn.executemany(
        """INSERT OR REPLACE INTO bl_records
           (bl_no, entity_id, importer_id, exporter_name, hs_code, product_desc, quantity,
            weight_kg, amount_usd, origin_country, dest_country, port_loading,
            port_discharge, declaration_date, data_type, source_platform)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", bl_rows)

    conn.commit()
    tot = conn.execute(
        "SELECT COUNT(*), MIN(month), MAX(month) FROM trade_records WHERE source_id=?",
        (SOURCE,)).fetchone()
    print("entities    :", conn.execute(
        "SELECT COUNT(*) FROM entities WHERE country_code='VN'").fetchone()[0])
    print("identifiers :", conn.execute(
        "SELECT COUNT(*) FROM entity_identifiers WHERE source_id=?", (SOURCE,)).fetchone()[0])
    print("trade rows  : %d  (%s .. %s)" % (tot[0], tot[1], tot[2]))
    print("fx rows     :", conn.execute(
        "SELECT COUNT(*) FROM fx_rates WHERE source='SBV (synthetic)'").fetchone()[0])
    print("b/l rows    :", conn.execute(
        "SELECT COUNT(*) FROM bl_records WHERE source_platform='vn-synthetic'").fetchone()[0])
    conn.close()


if __name__ == "__main__":
    main()
