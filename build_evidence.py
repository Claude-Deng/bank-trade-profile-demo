"""Evidence layer for the bank demo: B/L shipments, US buyers, port lanes and EN labels.

Run AFTER build_demo_data.py (it reads entities/trade_records from demo.db and adds tables).
Everything is synthetic. Field structure mirrors a typical US import bill-of-lading export.
"""
import random
import sqlite3
from datetime import date, timedelta

DB = r"D:\harnessspaces\bank_demo_data\demo.db"
random.seed(20261204)

CN_PORTS = [("CNSHA", "上海港", "Shanghai"), ("CNNGB", "宁波舟山港", "Ningbo"),
            ("CNSZX", "深圳盐田港", "Yantian"), ("CNQIN", "青岛港", "Qingdao"),
            ("CNXMN", "厦门港", "Xiamen"), ("CNSHK", "上海外高桥", "Waigaoqiao")]
US_PORTS = [("USLAX", "洛杉矶港", "Los Angeles"), ("USLGB", "长滩港", "Long Beach"),
            ("USOAK", "奥克兰港", "Oakland"), ("USSEA", "西雅图港", "Seattle"),
            ("USNYC", "纽约港", "New York"), ("USHOU", "休斯敦港", "Houston"),
            ("USSAV", "萨凡纳港", "Savannah")]

BUYER_HEAD = ["PACIFIC RIM", "GULF COAST", "ATLANTIC", "MIDWEST", "NORTHSTAR", "BLUE HARBOR",
              "SUNRISE", "MERIDIAN", "CASCADE", "IRONBRIDGE", "CEDAR", "GOLDEN STATE",
              "EASTWIND", "SUMMIT", "HARBORLINE", "VANTAGE", "PINNACLE", "NEWPORT"]
BUYER_TAIL = ["IMPORTS LLC", "TRADING INC", "DISTRIBUTORS", "SUPPLY CO", "GROUP LLC",
              "WHOLESALE INC", "IMPORT CO", "ENTERPRISES"]
US_CITIES = [("Los Angeles", "CA"), ("Long Beach", "CA"), ("Houston", "TX"), ("Seattle", "WA"),
             ("Newark", "NJ"), ("Chicago", "IL"), ("Atlanta", "GA"), ("Miami", "FL"),
             ("Dallas", "TX"), ("Oakland", "CA")]

CH_EN = {"39": "Plastics", "48": "Paper", "61": "Knitwear", "62": "Woven apparel",
         "73": "Iron/steel articles", "76": "Aluminium", "84": "Machinery",
         "85": "Electrical machinery", "87": "Vehicles/parts", "94": "Furniture",
         "95": "Toys/sports", "00": "Unclassified"}
CTRY_EN = {"AE": "UAE", "AU": "Australia", "BR": "Brazil", "CA": "Canada", "DE": "Germany",
           "EG": "Egypt", "ES": "Spain", "FR": "France", "GB": "United Kingdom",
           "ID": "Indonesia", "IN": "India", "JP": "Japan", "KR": "South Korea",
           "MX": "Mexico", "MY": "Malaysia", "NL": "Netherlands", "PH": "Philippines",
           "PL": "Poland", "RU": "Russia", "SA": "Saudi Arabia", "SG": "Singapore",
           "TH": "Thailand", "TR": "Türkiye", "US": "United States", "VN": "Vietnam",
           "ZA": "South Africa"}
IND_EN = {"家具": "Furniture", "机械": "Machinery", "电子": "Electronics", "服饰": "Apparel",
          "五金": "Hardware", "塑料": "Plastics", "综合贸易": "General trading"}

# entities that must look rich in the demo
HEROES = ["E0004", "E0031", "E0041", "E0061", "E0007", "E0018", "E0013", "E0022", "E0055", "E0077"]


def main():
    con = sqlite3.connect(DB)
    con.executescript("""
    DROP TABLE IF EXISTS bl_records;
    DROP TABLE IF EXISTS buyers;
    DROP TABLE IF EXISTS ports;
    CREATE TABLE ports (code TEXT PRIMARY KEY, name_zh TEXT, name_en TEXT, country TEXT);
    CREATE TABLE buyers (buyer_id TEXT PRIMARY KEY, name TEXT, city TEXT, state TEXT, country TEXT);
    CREATE TABLE bl_records (
        bl_no TEXT, entity_id TEXT, importer_id TEXT, exporter_name TEXT,
        hs_code TEXT, product_desc TEXT, quantity REAL, weight_kg REAL,
        amount_usd REAL, origin_country TEXT, dest_country TEXT,
        port_loading TEXT, port_discharge TEXT, declaration_date TEXT,
        data_type TEXT, source_platform TEXT
    );
    """)
    for code, zh, en in CN_PORTS:
        con.execute("INSERT OR REPLACE INTO ports VALUES (?,?,?,?)", (code, zh, en, "CN"))
    for code, zh, en in US_PORTS:
        con.execute("INSERT OR REPLACE INTO ports VALUES (?,?,?,?)", (code, zh, en, "US"))

    # EN labels on dictionaries (idempotent)
    for tbl in ("hs_chapters", "countries"):
        cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % tbl)]
        if "label_en" not in cols:
            con.execute("ALTER TABLE %s ADD COLUMN label_en TEXT" % tbl)
    for ch, label in con.execute("SELECT chapter, label FROM hs_chapters").fetchall():
        con.execute("UPDATE hs_chapters SET label_en=? WHERE chapter=?", (CH_EN.get(ch, label), ch))
    for code, label in con.execute("SELECT code, label FROM countries").fetchall():
        con.execute("UPDATE countries SET label_en=? WHERE code=?", (CTRY_EN.get(code, label), code))
    con.execute("CREATE TABLE IF NOT EXISTS industries (industry TEXT PRIMARY KEY, label_en TEXT)")
    for (ind,) in con.execute("SELECT DISTINCT industry FROM entities").fetchall():
        con.execute("INSERT OR REPLACE INTO industries VALUES (?,?)", (ind, IND_EN.get(ind, ind)))

    entities = con.execute("SELECT entity_id, entity_name, industry, province FROM entities").fetchall()
    covered = [e for e in entities if e[0] in HEROES]
    others = [e for e in entities if e[0] not in HEROES]
    covered += random.sample(others, 45)

    buyers_all, bl_rows = [], []
    bseq = 0
    for eid, ename, industry, prov in covered:
        # 3-8 US buyers per exporter
        nbuy = random.randint(5, 10) if eid in HEROES else random.randint(3, 7)
        my_buyers = []
        for _ in range(nbuy):
            bseq += 1
            city, st = random.choice(US_CITIES)
            bid = "B%05d" % bseq
            name = "%s %s" % (random.choice(BUYER_HEAD), random.choice(BUYER_TAIL))
            buyers_all.append((bid, name, city, st, "US"))
            my_buyers.append(bid)
        # 2-4 lanes
        lanes = [(random.choice(CN_PORTS), random.choice(US_PORTS)) for _ in range(random.randint(3, 6))]
        months = [r[0] for r in con.execute(
            "SELECT month FROM v_entity_month WHERE entity_id=? AND total_usd>0 ORDER BY month", (eid,))]
        if not months:
            continue
        chapters = [r[0] for r in con.execute(
            "SELECT hs_chapter FROM v_hs_structure WHERE entity_id=? ORDER BY usd DESC LIMIT 3", (eid,))] or ["84"]
        for m in months:
            base = con.execute("SELECT total_usd FROM v_entity_month WHERE entity_id=? AND month=?",
                               (eid, m)).fetchone()[0]
            for _ in range(random.randint(2, 5) if eid in HEROES else random.randint(1, 3)):
                lp, dp = random.choice(lanes)
                ch = random.choice(chapters)
                hs = "%s%04d" % (ch, random.randint(1, 999))
                if random.random() < 0.10:
                    hs = ch  # 4-digit only, like the real export
                y, mm = int(m[:4]), int(m[5:])
                dd = random.randint(1, 26)
                amt = round(base * random.uniform(0.12, 0.34), 2)
                upd = random.uniform(1.2, 6.5)      # USD per kg
                weight = round(amt / upd, 1) if amt else None
                qty = round(weight / random.uniform(8, 30), 1) if weight else None
                if random.random() < 0.15:
                    amt = None                       # declared value missing, like real B/L
                bl_rows.append({
                    "bl_no": "MSCU%08d" % (len(bl_rows) + 1),
                    "entity_id": eid,
                    "importer_id": random.choice(my_buyers),
                    "exporter_name": ename if random.random() > 0.05 else ename.replace("有限公司", "CO., LTD"),
                    "hs_code": hs,
                    "product_desc": "%s %s" % (CH_EN.get(ch, "Goods"), random.choice(
                        ["CIF", "FOB SHANGHAI", "FREIGHT COLLECT", "AS PER INVOICE"])),
                    "quantity": qty,
                    "weight_kg": weight,
                    "amount_usd": amt,
                    "origin_country": "CN",
                    "dest_country": "US",
                    "port_loading": lp[0],
                    "port_discharge": dp[0],
                    "declaration_date": date(y, mm, dd).isoformat(),
                    "data_type": "B/L",
                    "source_platform": "Synthetic B/L",
                })
    con.executemany("INSERT INTO buyers VALUES (?,?,?,?,?)", buyers_all)
    con.executemany(
        "INSERT INTO bl_records VALUES (:bl_no,:entity_id,:importer_id,:exporter_name,:hs_code,"
        ":product_desc,:quantity,:weight_kg,:amount_usd,:origin_country,:dest_country,"
        ":port_loading,:port_discharge,:declaration_date,:data_type,:source_platform)", bl_rows)

    con.executescript("""
    DROP VIEW IF EXISTS v_buyer_mix;
    DROP VIEW IF EXISTS v_lane_mix;
    DROP VIEW IF EXISTS v_bl_detail;
    CREATE VIEW v_buyer_mix AS
    SELECT b.entity_id, b.importer_id, u.name AS buyer_name, u.city, u.state,
           COUNT(*) AS bl_count,
           ROUND(SUM(COALESCE(b.amount_usd,0)),2) AS usd,
           MIN(b.declaration_date) AS first_date, MAX(b.declaration_date) AS last_date
    FROM bl_records b JOIN buyers u ON u.buyer_id=b.importer_id
    GROUP BY b.entity_id, b.importer_id;
    CREATE VIEW v_lane_mix AS
    SELECT entity_id, port_loading, port_discharge, COUNT(*) AS bl_count,
           ROUND(SUM(COALESCE(amount_usd,0)),2) AS usd
    FROM bl_records GROUP BY entity_id, port_loading, port_discharge;
    CREATE VIEW v_bl_detail AS
    SELECT b.bl_no, b.entity_id, e.entity_name, u.name AS buyer_name, u.city, u.state,
           b.hs_code, b.product_desc, b.quantity, b.weight_kg, b.amount_usd,
           b.port_loading, pl.name_zh AS load_zh, pl.name_en AS load_en,
           b.port_discharge, pd.name_zh AS disch_zh, pd.name_en AS disch_en,
           b.declaration_date, b.data_type
    FROM bl_records b
    JOIN entities e ON e.entity_id=b.entity_id
    JOIN buyers u ON u.buyer_id=b.importer_id
    JOIN ports pl ON pl.code=b.port_loading
    JOIN ports pd ON pd.code=b.port_discharge;
    """)
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM bl_records").fetchone()[0]
    nb = con.execute("SELECT COUNT(*) FROM buyers").fetchone()[0]
    ne = con.execute("SELECT COUNT(DISTINCT entity_id) FROM bl_records").fetchone()[0]
    print("bl_records=%d buyers=%d entities_with_bl=%d" % (n, nb, ne))
    for eid in ["E0004", "E0031", "E0061"]:
        print(eid, con.execute("SELECT COUNT(*), ROUND(SUM(COALESCE(amount_usd,0))/1e6,2) FROM bl_records WHERE entity_id=?", (eid,)).fetchone(),
              con.execute("SELECT COUNT(*) FROM v_buyer_mix WHERE entity_id=?", (eid,)).fetchone())
    con.close()


if __name__ == "__main__":
    main()
