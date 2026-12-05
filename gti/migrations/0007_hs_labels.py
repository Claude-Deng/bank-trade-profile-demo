"""0007_hs_labels — fill HS chapters that exist in trade_records but had no label row."""

VERSION = "0007_hs_labels"

ROWS = [
    ("16", "肉鱼制品", "Prepared meat & fish", "Chế phẩm thịt và cá"),
    ("20", "蔬果制品", "Prepared vegetables & fruit", "Chế phẩm rau quả"),
    ("30", "药品", "Pharmaceuticals", "Dược phẩm"),
]


def up(conn):
    for chapter, zh, en, vi in ROWS:
        conn.execute(
            "INSERT OR IGNORE INTO hs_chapters (chapter, label, label_en, label_vi, hs_version) VALUES (?,?,?,?,?)",
            (chapter, zh, en, vi, "HS2017"),
        )
    conn.commit()


def down(conn):
    for chapter, *_ in ROWS:
        conn.execute("DELETE FROM hs_chapters WHERE chapter = ?", (chapter,))
    conn.commit()
