"""Phase 1.1 — data trust lineage.

Adds the trust vocabulary the platform needs to tell five different states apart:

    data exists
    data came from a named source
    that source supplied an identifier
    that identifier was verified by a reliable source
    the data may be used for commercial analysis

Every fact table gets a `data_status` column and every identifier/rate/record keeps
its `source_id`, so the API can explain *why* a figure is trustworthy (or is not).

Nothing is deleted or rewritten: existing synthetic rows are marked synthetic.
"""

VERSION = "0003_trust"
NOTE = "data trust lineage: sources, entities, trade, B/L, FX"


DATA_STATUSES = ("synthetic", "imported_unverified", "source_verified",
                 "identity_verified", "license_restricted")


def _has(conn, table, column):
    return column in [r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)]


def _add(conn, table, column, ddl):
    if not _has(conn, table, column):
        conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, column, ddl))


def up(conn):
    # --- data_sources: the vocabulary of trust -------------------------------
    _add(conn, "data_sources", "is_synthetic", "INTEGER NOT NULL DEFAULT 0")
    _add(conn, "data_sources", "trust_level", "TEXT NOT NULL DEFAULT 'unverified'")
    _add(conn, "data_sources", "identity_evidence", "TEXT")
    _add(conn, "data_sources", "license_scope", "TEXT")
    _add(conn, "data_sources", "coverage_from", "TEXT")
    _add(conn, "data_sources", "coverage_to", "TEXT")

    # --- fact tables: the status of each row ---------------------------------
    _add(conn, "entities", "data_status", "TEXT")
    _add(conn, "entities", "identity_status", "TEXT")
    _add(conn, "trade_records", "data_status", "TEXT")
    _add(conn, "bl_records", "source_id", "TEXT")
    _add(conn, "bl_records", "data_status", "TEXT")
    _add(conn, "buyers", "country_code", "TEXT")
    _add(conn, "buyers", "data_status", "TEXT")
    _add(conn, "fx_rates", "source_id", "TEXT")
    _add(conn, "fx_rates", "data_status", "TEXT")
    _add(conn, "entity_identifiers", "synthetic", "INTEGER NOT NULL DEFAULT 0")

    # --- seed the trust fields from what the sources already declare --------
    conn.execute("""
        UPDATE data_sources SET
            is_synthetic = CASE WHEN source_type = 'synthetic' OR reliability_status = 'synthetic'
                                THEN 1 ELSE 0 END,
            trust_level  = CASE WHEN source_type = 'synthetic' THEN 'synthetic'
                                WHEN reliability_status IN ('verified', 'high') THEN 'source_verified'
                                ELSE 'unverified' END,
            license_scope = COALESCE(permission_scope, 'internal_use_only'),
            identity_evidence = CASE WHEN source_type = 'synthetic'
                                     THEN 'none: generated values, not registry data'
                                     ELSE NULL END
    """)
    conn.execute("""UPDATE data_sources SET coverage_from = substr(coverage_period, 1, 7),
                        coverage_to = substr(coverage_period, -7)
                    WHERE coverage_period LIKE '____-__..____-__'""")

    # --- every existing row is synthetic (both datasets are generated) -------
    conn.execute("""UPDATE entities SET data_status = 'synthetic'
                    WHERE EXISTS (SELECT 1 FROM data_sources s
                                  WHERE s.source_id = entities.source_id AND s.is_synthetic = 1)""")
    conn.execute("""UPDATE entities SET data_status = COALESCE(data_status, 'imported_unverified')""")
    conn.execute("""UPDATE entities SET identity_status = CASE
                        WHEN EXISTS (SELECT 1 FROM entity_identifiers i
                                     WHERE i.entity_uid = entities.uid AND i.synthetic = 0
                                       AND i.verification_status = 'verified')
                        THEN 'verified'
                        WHEN EXISTS (SELECT 1 FROM entity_identifiers i
                                     WHERE i.entity_uid = entities.uid)
                        THEN 'synthetic_match'
                        ELSE 'none' END""")
    conn.execute("""UPDATE entity_identifiers SET synthetic = 1
                    WHERE EXISTS (SELECT 1 FROM data_sources s
                                  WHERE s.source_id = entity_identifiers.source_id AND s.is_synthetic = 1)""")

    conn.execute("""UPDATE trade_records SET data_status =
                        COALESCE((SELECT CASE WHEN s.is_synthetic = 1 THEN 'synthetic' ELSE 'source_verified' END
                                  FROM data_sources s WHERE s.source_id = trade_records.source_id), 'imported_unverified')""")
    conn.execute("""UPDATE bl_records SET source_id = COALESCE(
                        (SELECT source_id FROM entities e WHERE e.entity_id = bl_records.entity_id),
                        'src_syn_cn')""")
    conn.execute("""UPDATE bl_records SET data_status =
                        COALESCE((SELECT CASE WHEN s.is_synthetic = 1 THEN 'synthetic' ELSE 'source_verified' END
                                  FROM data_sources s WHERE s.source_id = bl_records.source_id), 'imported_unverified')""")
    conn.execute("""UPDATE buyers SET data_status = 'synthetic'""")
    conn.execute("""UPDATE buyers SET country_code = 'US' WHERE country_code IS NULL""")
    conn.execute("""UPDATE fx_rates SET source_id = 'src_syn_fx',
                        data_status = CASE WHEN is_synthetic = 1 THEN 'synthetic' ELSE 'source_verified' END""")

    conn.execute("CREATE INDEX IF NOT EXISTS ix_entities_data_status ON entities(data_status)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_ident_uid_type ON entity_identifiers(entity_uid, identifier_type)")


def down(conn):
    for table, column in [
        ("data_sources", "is_synthetic"), ("data_sources", "trust_level"),
        ("data_sources", "identity_evidence"), ("data_sources", "license_scope"),
        ("data_sources", "coverage_from"), ("data_sources", "coverage_to"),
        ("entities", "data_status"), ("entities", "identity_status"),
        ("trade_records", "data_status"), ("bl_records", "source_id"),
        ("bl_records", "data_status"), ("buyers", "country_code"),
        ("buyers", "data_status"), ("fx_rates", "source_id"),
        ("fx_rates", "data_status"), ("entity_identifiers", "synthetic"),
    ]:
        if _has(conn, table, column):
            conn.execute("ALTER TABLE %s DROP COLUMN %s" % (table, column))
