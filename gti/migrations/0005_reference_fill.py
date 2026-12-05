"""Phase 1.1 — reference data completeness for the Vietnamese dataset.

The VN generator emits HS chapters 25 (cement, stone) and 69 (ceramics) and a few
chapters that never received a Vietnamese label, so `v_hs_structure.label` came
back as an empty string and the profile page showed percentages without a name.

This migration fills the gap. It only inserts/updates reference rows; no fact row
is touched.
"""

VERSION = "0005_reference_fill"
NOTE = "fill HS chapter labels (zh/en/vi) including chapters 25 and 69"


CHAPTERS = [
    # chapter, zh, en, vi
    ("25", "盐、石料及水泥", "Salt, stone & cement", "Muối, đá, xi măng"),
    ("69", "陶瓷制品", "Ceramic products", "Sản phẩm gốm sứ"),
    ("39", None, None, "Nhựa và sản phẩm nhựa"),
    ("48", None, None, "Giấy và bìa"),
    ("61", None, None, "Hàng dệt kim"),
    ("62", None, None, "Hàng may mặc không dệt kim"),
    ("73", None, None, "Sản phẩm từ sắt thép"),
    ("76", None, None, "Nhôm và sản phẩm nhôm"),
    ("84", None, None, "Máy móc, thiết bị cơ khí"),
    ("87", None, None, "Xe và phụ tùng"),
    ("95", None, None, "Đồ chơi, dụng cụ thể thao"),
]


def up(conn):
    for chapter, zh, en, vi in CHAPTERS:
        row = conn.execute("SELECT chapter FROM hs_chapters WHERE chapter = ?", (chapter,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO hs_chapters(chapter, label, label_en, label_vi, hs_version) "
                "VALUES (?,?,?,?, 'HS2017')", (chapter, zh or "", en or "", vi))
        else:
            conn.execute(
                "UPDATE hs_chapters SET label = COALESCE(NULLIF(label, ''), ?), "
                "label_en = COALESCE(label_en, ?), label_vi = COALESCE(label_vi, ?) WHERE chapter = ?",
                (zh or "", en or "", vi, chapter))


def down(conn):
    conn.execute("DELETE FROM hs_chapters WHERE chapter IN ('25','69')")
    conn.execute("UPDATE hs_chapters SET label_vi = NULL")
