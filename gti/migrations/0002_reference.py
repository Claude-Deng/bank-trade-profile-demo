"""0002 — reference data for a country-aware model.

Adds Vietnamese labels and the reference rows VN stats need: provinces, ports,
industries and the HS chapters Vietnam actually exports. Reference rows are
global/static, so they live in a migration rather than in the demo generator.
"""

from gti import db

VERSION = "0002_reference"
NOTE = "hs/country/port/industry Vietnamese labels + VN provinces, ports, industries"

VN_PROVINCES = [
    ("VN-SG", "TP. Hồ Chí Minh", "Ho Chi Minh City"),
    ("VN-HN", "Hà Nội", "Ha Noi"),
    ("VN-BD", "Bình Dương", "Binh Duong"),
    ("VN-DN", "Đồng Nai", "Dong Nai"),
    ("VN-BN", "Bắc Ninh", "Bac Ninh"),
    ("VN-HP", "Hải Phòng", "Hai Phong"),
    ("VN-DNA", "Đà Nẵng", "Da Nang"),
    ("VN-CT", "Cần Thơ", "Can Tho"),
    ("VN-LA", "Long An", "Long An"),
    ("VN-TN", "Tây Ninh", "Tay Ninh"),
    ("VN-BD2", "Bà Rịa - Vũng Tàu", "Ba Ria - Vung Tau"),
    ("VN-AG", "An Giang", "An Giang"),
    ("VN-DT", "Đồng Tháp", "Dong Thap"),
    ("VN-KH", "Khánh Hòa", "Khanh Hoa"),
    ("VN-QN", "Quảng Ninh", "Quang Ninh"),
    ("VN-NT", "Ninh Thuận", "Ninh Thuan"),
    ("VN-BD3", "Bình Định", "Binh Dinh"),
    ("VN-HY", "Hưng Yên", "Hung Yen"),
    ("VN-VP", "Vĩnh Phúc", "Vinh Phuc"),
    ("VN-TH", "Thanh Hóa", "Thanh Hoa"),
]

VN_PORTS = [
    ("VNSGN", "Cảng Cát Lái", "Cat Lai (Ho Chi Minh City)", "VN"),
    ("VNCMT", "Cảng Cái Mép", "Cai Mep (Ba Ria - Vung Tau)", "VN"),
    ("VNHPH", "Cảng Hải Phòng", "Hai Phong", "VN"),
    ("VNDAD", "Cảng Đà Nẵng", "Da Nang", "VN"),
    ("VNUIH", "Cảng Quy Nhơn", "Quy Nhon (Binh Dinh)", "VN"),
    ("VNTHO", "Cảng Thọ Quang", "Tho Quang (Da Nang)", "VN"),
    ("VNCTG", "Cảng Cần Thơ", "Can Tho", "VN"),
    ("VNVUT", "Cảng Vũng Tàu", "Vung Tau", "VN"),
]

VN_INDUSTRIES = [
    ("Dệt may", "Textiles & garments"),
    ("Giày dép", "Footwear"),
    ("Gỗ và nội thất", "Wood & furniture"),
    ("Thủy sản", "Seafood"),
    ("Gạo", "Rice"),
    ("Cà phê", "Coffee"),
    ("Hạt điều", "Cashew"),
    ("Cao su", "Rubber"),
    ("Điện tử", "Electronics"),
    ("Cơ khí", "Machinery"),
    ("Nhựa", "Plastics"),
    ("Thép", "Steel"),
    ("Thực phẩm chế biến", "Processed food"),
    ("Dược phẩm", "Pharmaceuticals"),
    ("Vật liệu xây dựng", "Building materials"),
]

# chapter, zh, en, vi
VN_HS = [
    ("03", "鱼及水产制品", "Fish & seafood", "Thủy hải sản"),
    ("08", "食用水果及坚果", "Edible fruit & nuts", "Trái cây và hạt"),
    ("09", "咖啡、茶及香料", "Coffee, tea & spices", "Cà phê, chè và gia vị"),
    ("10", "谷物", "Cereals", "Ngũ cốc"),
    ("27", "矿物燃料", "Mineral fuels", "Nhiên liệu khoáng"),
    ("40", "橡胶及其制品", "Rubber & articles", "Cao su và sản phẩm cao su"),
    ("44", "木及木制品", "Wood & articles", "Gỗ và sản phẩm gỗ"),
    ("52", "棉花", "Cotton", "Bông"),
    ("64", "鞋靴类", "Footwear", "Giày dép"),
    ("72", "钢铁", "Iron & steel", "Sắt thép"),
    ("85", "电机、电气设备", "Electrical machinery", "Máy móc, thiết bị điện"),
    ("94", "家具及灯具", "Furniture & lighting", "Nội thất và đèn"),
]

VN_COUNTRY_LABELS = [
    ("US", "美国", "United States", "Hoa Kỳ"),
    ("JP", "日本", "Japan", "Nhật Bản"),
    ("KR", "韩国", "Korea, Republic of", "Hàn Quốc"),
    ("CN", "中国", "China", "Trung Quốc"),
    ("DE", "德国", "Germany", "Đức"),
    ("NL", "荷兰", "Netherlands", "Hà Lan"),
    ("GB", "英国", "United Kingdom", "Vương quốc Anh"),
    ("FR", "法国", "France", "Pháp"),
    ("IT", "意大利", "Italy", "Ý"),
    ("ES", "西班牙", "Spain", "Tây Ban Nha"),
    ("AU", "澳大利亚", "Australia", "Úc"),
    ("CA", "加拿大", "Canada", "Canada"),
    ("IN", "印度", "India", "Ấn Độ"),
    ("TH", "泰国", "Thailand", "Thái Lan"),
    ("MY", "马来西亚", "Malaysia", "Malaysia"),
    ("ID", "印度尼西亚", "Indonesia", "Indonesia"),
    ("PH", "菲律宾", "Philippines", "Philippines"),
    ("SG", "新加坡", "Singapore", "Singapore"),
    ("AE", "阿联酋", "United Arab Emirates", "Các Tiểu vương quốc Ả Rập"),
    ("SA", "沙特阿拉伯", "Saudi Arabia", "Ả Rập Xê Út"),
    ("BR", "巴西", "Brazil", "Brazil"),
    ("MX", "墨西哥", "Mexico", "Mexico"),
    ("RU", "俄罗斯", "Russian Federation", "Nga"),
    ("TR", "土耳其", "Türkiye", "Thổ Nhĩ Kỳ"),
    ("ZA", "南非", "South Africa", "Nam Phi"),
]


def up(conn):
    # --- enrich reference tables with Vietnamese ---------------------------
    db.add_column(conn, "hs_chapters", "label_vi", "TEXT")
    db.add_column(conn, "hs_chapters", "hs_version", "TEXT DEFAULT 'HS2017'")
    db.add_column(conn, "countries", "label_vi", "TEXT")
    db.add_column(conn, "ports", "name_vi", "TEXT")
    db.add_column(conn, "ports", "country_code", "TEXT DEFAULT 'CN'")
    db.add_column(conn, "industries", "country_code", "TEXT DEFAULT 'CN'")

    for code, zh, en, vi in VN_HS:
        cur = conn.execute("SELECT 1 FROM hs_chapters WHERE chapter=?", (code,)).fetchone()
        if cur:
            conn.execute(
                "UPDATE hs_chapters SET label_vi=?, label_en=COALESCE(NULLIF(label_en,''), ?) "
                "WHERE chapter=?", (vi, en, code))
        else:
            conn.execute(
                "INSERT INTO hs_chapters (chapter, label, label_en, label_vi, hs_version) "
                "VALUES (?,?,?,?, 'HS2017')", (code, zh, en, vi))

    for code, zh, en, vi in VN_COUNTRY_LABELS:
        cur = conn.execute("SELECT 1 FROM countries WHERE code=?", (code,)).fetchone()
        if cur:
            conn.execute("UPDATE countries SET label_vi=? WHERE code=?", (vi, code))
        else:
            conn.execute(
                "INSERT INTO countries (code, label, label_en, label_vi) VALUES (?,?,?,?)",
                (code, zh, en, vi))

    for code, zh, en, country in VN_PORTS:
        cur = conn.execute("SELECT 1 FROM ports WHERE code=?", (code,)).fetchone()
        if cur:
            conn.execute(
                "UPDATE ports SET name_vi=?, name_en=COALESCE(NULLIF(name_en,''), ?), country_code=? "
                "WHERE code=?", (zh, en, country, code))
        else:
            conn.execute(
                "INSERT INTO ports (code, name_zh, name_en, name_vi, country, country_code) "
                "VALUES (?,?,?,?,?,?)", (code, zh, en, zh, country, country))

    for native, en in VN_INDUSTRIES:
        cur = conn.execute(
            "SELECT 1 FROM industries WHERE industry=? AND COALESCE(country_code,'CN')='VN'",
            (native,)).fetchone()
        if not cur:
            conn.execute(
                "INSERT INTO industries (industry, label_en, country_code) VALUES (?,?, 'VN')",
                (native, en))

    for code, native, en in VN_PROVINCES:
        conn.execute(
            """INSERT OR REPLACE INTO ref_geographies
               (country_code, code, name_native, name_en, level, parent_code)
               VALUES ('VN',?,?,?, 'province', NULL)""", (code, native, en))

    for code, native, en, country in VN_PORTS:
        conn.execute(
            """INSERT OR REPLACE INTO ref_geographies
               (country_code, code, name_native, name_en, level, parent_code)
               VALUES (?,?,?,?, 'port', NULL)""", (country, code, native, en))


def down(conn):
    for code, _, _, _ in VN_PORTS:
        conn.execute("DELETE FROM ports WHERE code=?", (code,))
        conn.execute("DELETE FROM ref_geographies WHERE code=?", (code,))
    for code, _, _ in VN_PROVINCES:
        conn.execute("DELETE FROM ref_geographies WHERE code=?", (code,))
    conn.execute("DELETE FROM industries WHERE country_code='VN'")
    conn.execute("DELETE FROM hs_chapters WHERE chapter IN ('03','08','09','10','27','52','72')")
