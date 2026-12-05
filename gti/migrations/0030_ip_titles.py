"""0030: normalise IP titles to "<entity> · <type>" (rebuild-safe)."""
VERSION = "0030_ip_titles"

SQL = """
UPDATE ip_assets SET title = COALESCE((
    SELECT substr(e.entity_name, 1, 20) FROM entities e WHERE e.entity_id = ip_assets.entity_id
), '企业') || ' · ' || CASE ip_type
    WHEN 'patent' THEN '发明专利'
    WHEN 'trademark' THEN '商标'
    WHEN 'software' THEN '软件著作权'
    WHEN 'design' THEN '外观设计'
    ELSE ip_type END
"""


def up(conn):
    conn.execute(SQL)
    return {"version": VERSION}


def down(conn):
    return {"version": VERSION, "skipped": True}
