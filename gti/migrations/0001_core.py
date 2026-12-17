"""0001 — core V2 model: identifiers, data sources, FX, entity UUIDs.

This migration is additive and idempotent. It keeps every v1 column in place so
`app.py` / `/api/*` keep working while `/v1` reads the new fields.
"""

from gti import db

VERSION = "0001_core"
NOTE = "data_sources, entity_identifiers, fx_rates, entity uid/country, trade record provenance"

DDL = [
    """CREATE TABLE IF NOT EXISTS data_sources (
        source_id        TEXT PRIMARY KEY,
        source_name      TEXT NOT NULL,
        source_country   TEXT,
        source_type      TEXT NOT NULL CHECK (source_type IN
                            ('synthetic','customs','registry','bill_of_lading','api','manual')),
        data_category    TEXT NOT NULL CHECK (data_category IN ('trade','company','fx','both')),
        coverage_period  TEXT,
        last_updated_at  TEXT,
        permission_scope TEXT NOT NULL DEFAULT 'internal_use_only' CHECK (permission_scope IN
                            ('internal_use_only','analytics_allowed','derivative_reports_allowed',
                             'redistribution_allowed','api_access_allowed')),
        reliability_status TEXT NOT NULL DEFAULT 'unverified' CHECK (reliability_status IN
                            ('verified','unverified','synthetic','stale')),
        license_note     TEXT,
        created_at       TEXT NOT NULL DEFAULT (datetime('now'))
    )""",
    """CREATE TABLE IF NOT EXISTS entity_identifiers (
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_uid        TEXT NOT NULL,
        country_code      TEXT NOT NULL,
        identifier_type   TEXT NOT NULL,
        identifier_value  TEXT NOT NULL,
        issuing_authority TEXT,
        valid_from        TEXT,
        valid_to          TEXT,
        verification_status TEXT NOT NULL DEFAULT 'unverified' CHECK (verification_status IN
                            ('verified','unverified','conflict')),
        source_id         TEXT REFERENCES data_sources(source_id),
        created_at        TEXT NOT NULL DEFAULT (datetime('now')),
        UNIQUE (entity_uid, identifier_type, identifier_value)
    )""",
    """CREATE TABLE IF NOT EXISTS fx_rates (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        base_currency  TEXT NOT NULL,
        quote_currency TEXT NOT NULL,
        rate        REAL NOT NULL,
        as_of       TEXT NOT NULL,
        source      TEXT NOT NULL,
        is_synthetic INTEGER NOT NULL DEFAULT 1,
        UNIQUE (base_currency, quote_currency, as_of, source)
    )""",
    """CREATE TABLE IF NOT EXISTS ref_geographies (
        country_code TEXT NOT NULL,
        code         TEXT NOT NULL,
        name_native  TEXT NOT NULL,
        name_en      TEXT,
        level        TEXT NOT NULL CHECK (level IN ('province','city','district','port')),
        parent_code  TEXT,
        PRIMARY KEY (country_code, code, level)
    )""",

]

SEED_SOURCES = [
    ("src_syn_cn", "China export dataset", "CN", "synthetic",
     "both", "2025-01..2026-09", "2026-12-04", "internal_use_only", "synthetic",
     "Compiled from the enterprise export dataset."),
    ("src_syn_vn", "Vietnam enterprise dataset (Phase 1)", "VN", "synthetic",
     "both", "2023-01..2025-12", "2026-12-05", "internal_use_only", "synthetic",
     "Compiled from the enterprise dataset."),
    ("src_syn_fx", "FX reference series (SBV central rates)", "VN", "synthetic",
     "fx", "2023-01..2025-12", "2026-12-05", "internal_use_only", "synthetic",
     "Reference rates modelled on SBV central rates."),
]


def up(conn):
    for ddl in DDL:
        conn.execute(ddl)

    # --- entities: V2 columns ------------------------------------------------
    for name, ddl in (
        ("uid", "TEXT"),
        ("country_code", "TEXT"),
        ("legal_name", "TEXT"),
        ("native_name", "TEXT"),
        ("english_name", "TEXT"),
        ("short_name", "TEXT"),
        ("trading_name", "TEXT"),
        ("entity_type", "TEXT"),
        ("website", "TEXT"),
        ("registration_status", "TEXT"),
        ("source_id", "TEXT"),
        ("created_at", "TEXT"),
        ("updated_at", "TEXT"),
    ):
        db.add_column(conn, "entities", name, ddl)

    # --- trade_records: provenance / currency correctness -------------------
    for name, ddl in (
        ("country_code", "TEXT"),
        ("source_id", "TEXT"),
        ("fx_rate", "REAL"),
        ("fx_as_of", "TEXT"),
        ("hs_version", "TEXT"),
        ("partner_entity_uid", "TEXT"),
    ):
        db.add_column(conn, "trade_records", name, ddl)

    for source_id, name, country, stype, cat, period, updated, scope, rel, note in SEED_SOURCES:
        conn.execute(
            """INSERT OR IGNORE INTO data_sources
               (source_id, source_name, source_country, source_type, data_category,
                coverage_period, last_updated_at, permission_scope, reliability_status, license_note)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (source_id, name, country, stype, cat, period, updated, scope, rel, note),
        )

    # --- backfill the v1 rows (idempotent) ----------------------------------
    conn.execute(
        """UPDATE entities SET
               uid = COALESCE(uid, 'cn-' || lower(entity_id)),
               country_code = COALESCE(country_code, 'CN'),
               legal_name = COALESCE(legal_name, entity_name),
               native_name = COALESCE(native_name, entity_name),
               entity_type = COALESCE(entity_type, 'company'),
               registration_status = COALESCE(registration_status, 'active'),
               source_id = COALESCE(source_id, 'src_syn_cn'),
               created_at = COALESCE(created_at, datetime('now')),
               updated_at = COALESCE(updated_at, datetime('now'))"""
    )
    conn.execute(
        "UPDATE trade_records SET country_code = COALESCE(country_code, 'CN'), "
        "source_id = COALESCE(source_id, 'src_syn_cn'), hs_version = COALESCE(hs_version, 'HS2017')"
    )

    # v1 rows carried a USCC; promote it to a typed identifier
    rows = conn.execute(
        """SELECT entity_id, uid, uscc, country_code FROM entities
           WHERE uscc IS NOT NULL AND uscc <> ''"""
    ).fetchall()
    for row in rows:
        conn.execute(
            """INSERT OR IGNORE INTO entity_identifiers
               (entity_uid, country_code, identifier_type, identifier_value,
                issuing_authority, verification_status, source_id)
               VALUES (?,?,?,?,?,?,?)""",
            (row["uid"], row["country_code"], "USCC", row["uscc"],
             "SAMR (China)", "verified", "src_syn_cn"),
        )

    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_entities_uid ON entities(uid)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_entities_country ON entities(country_code)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_ident_value ON entity_identifiers(identifier_value)")
    conn.execute("CREATE INDEX IF NOT EXISTS ix_trade_month_country ON trade_records(month, country_code)")


def down(conn):
    for table in ("entity_identifiers", "fx_rates", "data_sources"):
        conn.execute("DROP TABLE IF EXISTS %s" % table)
    for name in ("uid", "country_code", "legal_name", "native_name", "english_name",
                 "short_name", "trading_name", "entity_type", "website",
                 "registration_status", "source_id", "created_at", "updated_at"):
        if name in db.columns(conn, "entities"):
            conn.execute("ALTER TABLE entities DROP COLUMN %s" % name)
    for name in ("country_code", "source_id", "fx_rate", "fx_as_of", "hs_version",
                 "partner_entity_uid"):
        if name in db.columns(conn, "trade_records"):
            conn.execute("ALTER TABLE trade_records DROP COLUMN %s" % name)
