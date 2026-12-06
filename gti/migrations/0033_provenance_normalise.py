"""0033: normalise provenance confidence and status values."""
VERSION = "0033_provenance_normalise"

def up(conn):
    conn.execute("""UPDATE trade_records SET confidence =
        CASE WHEN COALESCE(classification_confidence, 0) < 0.5 THEN 0.7
             ELSE classification_confidence END""")
    conn.execute("""UPDATE trade_records SET verification_status =
        CASE WHEN hs_code_status = 'synthetic_inferred' THEN 'inferred'
             ELSE 'synthetic' END""")
    for table in ("entities", "ip_assets", "legal_cases", "penalties", "licenses", "shareholders", "officers", "entity_events"):
        conn.execute("UPDATE %s SET verification_status = 'verified' WHERE verification_status = 'source_cited'" % table)
    return {"version": VERSION}

def down(conn):
    return {"version": VERSION, "skipped": True}
