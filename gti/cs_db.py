"""SQLite schema and migrations for the customer-service database.

The portal keeps its business data in its own SQLite file (CS_DB_PATH). It does
not touch demo.db or any GEI intelligence table.

Migrations are append-only: add a new (version, statements) tuple at the end of
MIGRATIONS. ensure_schema() applies each version once inside a transaction and
records it in cs_schema_version, so repeated runs are no-ops.
"""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from . import cs_config

SCHEMA_VERSION = 2

MIGRATIONS: List[Tuple[int, List[str]]] = [
    (
        1,
        [
            """
            CREATE TABLE IF NOT EXISTS cs_customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_verification',
                email_verified_at TEXT,
                failed_login_count INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                last_login_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_customer_profiles (
                customer_id INTEGER PRIMARY KEY REFERENCES cs_customers(id) ON DELETE CASCADE,
                contact_name TEXT NOT NULL,
                company_name TEXT NOT NULL,
                phone TEXT,
                country TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES cs_customers(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                csrf_token TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                ip TEXT,
                user_agent TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_email_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES cs_customers(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                purpose TEXT NOT NULL DEFAULT 'verify_email',
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_no TEXT NOT NULL UNIQUE,
                customer_id INTEGER NOT NULL REFERENCES cs_customers(id) ON DELETE CASCADE,
                type TEXT NOT NULL CHECK (type IN ('enterprise', 'industry')),
                title TEXT NOT NULL,
                purpose TEXT,
                notes TEXT,
                due_date TEXT,
                scope_json TEXT NOT NULL,
                dimensions_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'submitted',
                submitted_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_request_companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL REFERENCES cs_requests(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                reg_no TEXT,
                position INTEGER NOT NULL DEFAULT 0
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_request_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL REFERENCES cs_requests(id) ON DELETE CASCADE,
                actor_type TEXT NOT NULL,
                actor_id INTEGER,
                kind TEXT NOT NULL,
                note TEXT,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id INTEGER NOT NULL REFERENCES cs_customers(id) ON DELETE CASCADE,
                request_id INTEGER REFERENCES cs_requests(id) ON DELETE CASCADE,
                stored_name TEXT NOT NULL UNIQUE,
                original_name TEXT NOT NULL,
                content_type TEXT,
                size_bytes INTEGER NOT NULL,
                sha256 TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_type TEXT NOT NULL,
                actor_id INTEGER,
                action TEXT NOT NULL,
                object_type TEXT,
                object_id TEXT,
                ip TEXT,
                detail TEXT,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS cs_login_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL,
                ip TEXT,
                ok INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_cs_sessions_token ON cs_sessions(token_hash)",
            "CREATE INDEX IF NOT EXISTS ix_cs_sessions_customer ON cs_sessions(customer_id)",
            "CREATE INDEX IF NOT EXISTS ix_cs_requests_customer ON cs_requests(customer_id, created_at)",
            "CREATE INDEX IF NOT EXISTS ix_cs_requests_no ON cs_requests(request_no)",
            "CREATE INDEX IF NOT EXISTS ix_cs_files_customer ON cs_files(customer_id)",
            "CREATE INDEX IF NOT EXISTS ix_cs_files_request ON cs_files(request_id)",
            "CREATE INDEX IF NOT EXISTS ix_cs_email_tokens_hash ON cs_email_tokens(token_hash)",
            "CREATE INDEX IF NOT EXISTS ix_cs_login_email_time ON cs_login_attempts(email, created_at)",
        ],
    ),
    (
        2,
        [
            """
            CREATE TABLE IF NOT EXISTS cs_rate_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scope TEXT NOT NULL,
                key TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_rate_scope_key ON cs_rate_events (scope, key, created_at)",
        ],
    ),
]

_LOCK = threading.Lock()
_READY: Dict[str, bool] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    s = cs_config.settings()
    target = str(path or s["db_path"])
    con = sqlite3.connect(target, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA busy_timeout = 8000")
    return con


def ensure_schema(path: str | Path | None = None) -> None:
    s = cs_config.settings()
    target = str(path or s["db_path"])
    if _READY.get(target):
        return
    with _LOCK:
        if _READY.get(target):
            return
        s["db_path"].parent.mkdir(parents=True, exist_ok=True)
        con = connect(target)
        try:
            con.execute(
                "CREATE TABLE IF NOT EXISTS cs_schema_version ("
                " version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {r[0] for r in con.execute("SELECT version FROM cs_schema_version")}
            for version, statements in MIGRATIONS:
                if version in applied:
                    continue
                with con:
                    for sql in statements:
                        con.execute(sql)
                    con.execute(
                        "INSERT INTO cs_schema_version (version, applied_at) VALUES (?, ?)",
                        (version, now_iso()),
                    )
            if applied:
                _READY[target] = True
            else:
                _READY[target] = True
        finally:
            con.close()


def reset_ready_cache() -> None:
    """Tests switch CS_DB_PATH; clear the per-path readiness cache."""
    _READY.clear()


def schema_version(path: str | Path | None = None) -> int:
    ensure_schema(path)
    con = connect(path)
    try:
        row = con.execute("SELECT MAX(version) FROM cs_schema_version").fetchone()
        return int(row[0] or 0)
    finally:
        con.close()
