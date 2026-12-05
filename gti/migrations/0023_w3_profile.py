"""0019 -> W3 legal / IP / relation graph tables."""

import sqlite3

VERSION = "0023_w3_profile"

SCHEMA = """
CREATE TABLE IF NOT EXISTS legal_cases (
    case_id     TEXT PRIMARY KEY,
    entity_id   TEXT NOT NULL,
    case_no     TEXT NOT NULL,
    cause       TEXT,
    role        TEXT,
    court       TEXT,
    filed_at    TEXT,
    closed_at   TEXT,
    amount_usd  REAL,
    status      TEXT,
    result      TEXT,
    source_id   TEXT,
    provenance  TEXT
);
CREATE INDEX IF NOT EXISTS ix_legal_entity ON legal_cases(entity_id);

CREATE TABLE IF NOT EXISTS case_parties (
    case_id   TEXT NOT NULL,
    party_role TEXT,
    party_name TEXT,
    party_uid  TEXT,
    PRIMARY KEY (case_id, party_role, party_name)
);

CREATE TABLE IF NOT EXISTS penalties (
    penalty_id  TEXT PRIMARY KEY,
    entity_id   TEXT NOT NULL,
    authority   TEXT,
    penalty_type TEXT,
    reason      TEXT,
    amount_usd  REAL,
    decided_at  TEXT,
    status      TEXT,
    source_id   TEXT,
    provenance  TEXT
);
CREATE INDEX IF NOT EXISTS ix_penalty_entity ON penalties(entity_id);

CREATE TABLE IF NOT EXISTS ip_assets (
    ip_id      TEXT PRIMARY KEY,
    entity_id  TEXT NOT NULL,
    ip_type    TEXT,
    title      TEXT,
    reg_no     TEXT,
    filed_at   TEXT,
    granted_at TEXT,
    status     TEXT,
    class_no   TEXT,
    source_id  TEXT,
    provenance TEXT
);
CREATE INDEX IF NOT EXISTS ix_ip_entity ON ip_assets(entity_id);

CREATE TABLE IF NOT EXISTS entity_relations (
    rel_id        TEXT PRIMARY KEY,
    src_uid       TEXT NOT NULL,
    dst_uid       TEXT NOT NULL,
    relation_type TEXT,
    weight        REAL,
    evidence      TEXT,
    since         TEXT,
    provenance    TEXT
);
CREATE INDEX IF NOT EXISTS ix_rel_src ON entity_relations(src_uid);
CREATE INDEX IF NOT EXISTS ix_rel_dst ON entity_relations(dst_uid);
"""


def up(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def down(conn: sqlite3.Connection) -> None:
    for t in ("entity_relations", "ip_assets", "penalties", "case_parties", "legal_cases"):
        conn.execute(f"DROP TABLE IF EXISTS {t}")
