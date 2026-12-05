"""W2 profile layer: registration, ownership, people, groups, licences.

Tables created here; data is produced by ``gti/gen_w2.py`` (deterministic seed) so
the same generator can run on a fresh database and on the demo database.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict

VERSION = "0022_w2_profile"

DDL = [
    """CREATE TABLE IF NOT EXISTS entity_registration (
        entity_id        TEXT PRIMARY KEY,
        reg_no           TEXT,
        reg_authority    TEXT,
        reg_date         TEXT,
        entity_type      TEXT,
        legal_form       TEXT,
        capital_amount   REAL,
        capital_currency TEXT,
        capital_usd      REAL,
        paid_in_ratio    REAL,
        business_scope   TEXT,
        address          TEXT,
        status           TEXT,
        status_date      TEXT,
        source_id        TEXT,
        provenance       TEXT NOT NULL DEFAULT 'synthetic_generated',
        as_of            TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_reg_status ON entity_registration(status)",
    "CREATE INDEX IF NOT EXISTS ix_reg_date ON entity_registration(reg_date)",
    """CREATE TABLE IF NOT EXISTS entity_reg_changes (
        change_id    TEXT PRIMARY KEY,
        entity_id    TEXT NOT NULL,
        field        TEXT NOT NULL,
        old_value    TEXT,
        new_value    TEXT,
        change_date  TEXT NOT NULL,
        event_ref    TEXT,
        source_id    TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated'
    )""",
    "CREATE INDEX IF NOT EXISTS ix_chg_entity ON entity_reg_changes(entity_id, change_date)",
    """CREATE TABLE IF NOT EXISTS persons (
        person_uid   TEXT PRIMARY KEY,
        name_zh      TEXT,
        name_en      TEXT,
        gender       TEXT,
        birth_year   INTEGER,
        country_code TEXT,
        province     TEXT,
        bio          TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated',
        as_of        TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_person_name ON persons(name_en)",
    """CREATE TABLE IF NOT EXISTS shareholders (
        id           TEXT PRIMARY KEY,
        entity_id    TEXT NOT NULL,
        holder_type  TEXT NOT NULL,
        holder_uid   TEXT NOT NULL,
        holder_name  TEXT,
        share_pct    REAL NOT NULL,
        capital_usd  REAL,
        since        TEXT,
        until        TEXT,
        source_id    TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated'
    )""",
    "CREATE INDEX IF NOT EXISTS ix_sh_entity ON shareholders(entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_sh_holder ON shareholders(holder_uid)",
    """CREATE TABLE IF NOT EXISTS officers (
        id           TEXT PRIMARY KEY,
        entity_id    TEXT NOT NULL,
        person_uid   TEXT NOT NULL,
        role         TEXT NOT NULL,
        since        TEXT,
        until        TEXT,
        source_id    TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated'
    )""",
    "CREATE INDEX IF NOT EXISTS ix_off_entity ON officers(entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_off_person ON officers(person_uid)",
    """CREATE TABLE IF NOT EXISTS group_members (
        group_id     TEXT NOT NULL,
        group_name   TEXT,
        parent_uid   TEXT NOT NULL,
        member_uid   TEXT NOT NULL,
        relation     TEXT NOT NULL,
        share_pct    REAL,
        since        TEXT,
        source_id    TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated',
        PRIMARY KEY (group_id, member_uid)
    )""",
    "CREATE INDEX IF NOT EXISTS ix_grp_parent ON group_members(parent_uid)",
    "CREATE INDEX IF NOT EXISTS ix_grp_member ON group_members(member_uid)",
    """CREATE TABLE IF NOT EXISTS licenses (
        license_id   TEXT PRIMARY KEY,
        entity_id    TEXT NOT NULL,
        license_type TEXT NOT NULL,
        license_no   TEXT,
        authority    TEXT,
        issued_at    TEXT,
        expires_at   TEXT,
        status       TEXT,
        scope        TEXT,
        source_id    TEXT,
        provenance   TEXT NOT NULL DEFAULT 'synthetic_generated'
    )""",
    "CREATE INDEX IF NOT EXISTS ix_lic_entity ON licenses(entity_id)",
    "CREATE INDEX IF NOT EXISTS ix_lic_type ON licenses(license_type)",
]


def up(conn: sqlite3.Connection) -> Dict[str, Any]:
    for stmt in DDL:
        conn.execute(stmt)
    return {"tables": len(DDL)}
