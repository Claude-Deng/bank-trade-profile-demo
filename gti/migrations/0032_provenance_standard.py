"""0032: standardise provenance columns across content tables.

Adds source_type / verification_status / confidence / evidence_description / as_of
where missing and backfills from existing source_id / provenance / data_status.

Classifications follow docs: official_verified, public_source,
synthetic_generated, synthetic_curated, synthetic_inferred, unknown.
"""
VERSION = "0032_provenance_standard"

TABLES = {
    "entities": "entity_id",
    "ip_assets": "ip_id",
    "legal_cases": "case_id",
    "penalties": "penalty_id",
    "licenses": "license_id",
    "shareholders": "id",
    "officers": "id",
    "trade_records": "record_id",
    "entity_events": "event_id",
}

NEW_COLUMNS = [
    ("source_type", "TEXT"),
    ("verification_status", "TEXT"),
    ("confidence", "REAL"),
    ("evidence_description", "TEXT"),
    ("as_of", "TEXT"),
]

BACKFILL = """
UPDATE {table} SET
  source_type = COALESCE(source_type,
    CASE
      WHEN {pk} IS NULL THEN 'unknown'
      WHEN source_id LIKE 'src_syn%' THEN 'synthetic_generated'
      WHEN source_id LIKE 'src_gov%' OR source_id LIKE 'src_registry%' THEN 'public_source'
      ELSE 'unknown' END),
  verification_status = COALESCE(verification_status,
    CASE
      WHEN source_id LIKE 'src_syn%' THEN 'synthetic'
      WHEN source_id LIKE 'src_gov%' THEN 'source_cited'
      ELSE 'unverified' END),
  confidence = COALESCE(confidence,
    CASE
      WHEN source_id LIKE 'src_syn%' THEN 0.9
      ELSE 0.6 END),
  evidence_description = COALESCE(evidence_description,
    'Synthetic demo record generated for the GTI demo dataset; not a registry filing.'),
  as_of = COALESCE(as_of, '2025-12-31')
"""


def _has_column(conn, table, column):
    return any(r[1] == column for r in conn.execute("PRAGMA table_info(%s)" % table))


def up(conn):
    added = []
    for table, pk in TABLES.items():
        if not _has_column(conn, table, "as_of") and table == "trade_records":
            pass
        for column, ctype in NEW_COLUMNS:
            if not _has_column(conn, table, column):
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, ctype))
                added.append("%s.%s" % (table, column))
        conn.execute(BACKFILL.format(table=table, pk=pk))
    conn.execute("""UPDATE trade_records SET
        source_type = CASE WHEN hs_code_status = 'synthetic_inferred' THEN 'synthetic_inferred'
                           WHEN data_status = 'synthetic' THEN 'synthetic_generated' ELSE 'unknown' END,
        verification_status = CASE WHEN hs_code_status = 'synthetic_inferred' THEN 'inferred'
                                   WHEN data_status = 'synthetic' THEN 'synthetic' ELSE 'unverified' END,
        confidence = COALESCE(classification_confidence, 0.8),
        evidence_description = 'Synthetic customs line; HS code is inferred from the product text.'""")
    conn.execute("""UPDATE entities SET source_type = 'synthetic_curated', verification_status = 'synthetic',
        confidence = 0.95 WHERE entity_id LIKE 'CORE%'""")
    return {"version": VERSION, "added": added}


def down(conn):
    return {"version": VERSION, "skipped": True}
