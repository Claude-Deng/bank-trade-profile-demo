"""Restore meaningful IP asset titles (type + registration number).

The earlier normalisation (0030) replaced every title with the owner name, which
made the IP tab unreadable. Titles now read e.g. "外观设计 · D676635".
"""

VERSION = "0034_ip_titles_v2"

_TYPE_ZH = {
    "patent": "专利",
    "trademark": "商标",
    "software": "软件著作权",
    "design": "外观设计",
    "copyright": "著作权",
}


def up(conn):
    conn.execute("UPDATE ip_assets SET title = NULL")
    rows = conn.execute(
        "SELECT ip_id, ip_type, reg_no FROM ip_assets"
    ).fetchall()
    for ip_id, ip_type, reg_no in rows:
        label = _TYPE_ZH.get(ip_type, ip_type)
        number = reg_no or ""
        title = f"{label} · {number}".strip(" ·")
        conn.execute("UPDATE ip_assets SET title = ? WHERE ip_id = ?", (title, ip_id))
    conn.commit()
    return len(rows)
