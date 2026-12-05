"""Phase 1.1 — identity backfill.

`0003_trust` derived `entities.identity_status` *before* it marked the identifiers
as synthetic, so every entity came out as `verified`. This migration recomputes the
status from the identifier flags, in the correct order, and is safe to re-run.

    verified        : at least one identifier verified and not synthetic
    synthetic_match : identifiers exist, but every one is synthetic
    unverified      : identifiers exist, none verified
    none            : no identifier on record
"""

VERSION = "0004_identity_backfill"
NOTE = "recompute entity identity_status from identifier trust flags"


def up(conn):
    conn.execute("""
        UPDATE entities SET identity_status = CASE
            WHEN EXISTS (SELECT 1 FROM entity_identifiers i
                         WHERE i.entity_uid = entities.uid
                           AND i.verification_status = 'verified'
                           AND i.synthetic = 0)
            THEN 'verified'
            WHEN EXISTS (SELECT 1 FROM entity_identifiers i
                         WHERE i.entity_uid = entities.uid
                           AND i.verification_status = 'verified')
            THEN 'synthetic_match'
            WHEN EXISTS (SELECT 1 FROM entity_identifiers i
                         WHERE i.entity_uid = entities.uid)
            THEN 'unverified'
            ELSE 'none' END
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS ix_entities_identity_status "
                 "ON entities(identity_status)")


def down(conn):
    conn.execute("UPDATE entities SET identity_status = NULL")
