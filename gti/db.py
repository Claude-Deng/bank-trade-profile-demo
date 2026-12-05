import os
import sqlite3

DB_PATH = os.environ.get("GTI_DB") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo.db")


def connect(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def columns(conn, table):
    return [r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)]


def table_exists(conn, table):
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name=?", (table,)
    ).fetchone()
    return row is not None


def add_column(conn, table, name, ddl):
    """ALTER TABLE ... ADD COLUMN, skipped when it already exists (idempotent)."""
    if name not in columns(conn, table):
        conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, ddl))
        return True
    return False


def ensure_migrations_table(conn):
    conn.execute(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
               version TEXT PRIMARY KEY,
               applied_at TEXT NOT NULL DEFAULT (datetime('now')),
               note TEXT
           )"""
    )


def applied_versions(conn):
    ensure_migrations_table(conn)
    return {r[0] for r in conn.execute("SELECT version FROM schema_migrations")}


def record(conn, version, note=""):
    conn.execute(
        "INSERT OR REPLACE INTO schema_migrations (version, note) VALUES (?, ?)", (version, note)
    )
