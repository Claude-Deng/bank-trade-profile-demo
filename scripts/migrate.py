#!/usr/bin/env python
"""Migration runner.

    python scripts/migrate.py            # apply every pending migration
    python scripts/migrate.py --status   # show applied / pending
    python scripts/migrate.py --target 0001_core
    python scripts/migrate.py --dry-run  # print the plan, change nothing

Every migration is a module under gti/migrations with a VERSION, a NOTE and
up(conn) / down(conn). Applied versions are recorded in schema_migrations, so a
second run is a no-op.
"""

import argparse
import importlib.util
import os
import shutil
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from gti import db  # noqa: E402

MIGRATION_DIR = os.path.join(ROOT, "gti", "migrations")


def discover():
    out = []
    for name in sorted(os.listdir(MIGRATION_DIR)):
        if not name.endswith(".py") or name.startswith("__"):
            continue
        path = os.path.join(MIGRATION_DIR, name)
        spec = importlib.util.spec_from_file_location("mig_" + name[:-3], path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if not hasattr(module, "VERSION") or not hasattr(module, "up"):
            raise SystemExit("migration %s has no VERSION/up()" % name)
        out.append(module)
    return out


def backup(db_path):
    folder = os.path.join(ROOT, "backups")
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(folder, "demo-%s.db" % stamp)
    shutil.copy2(db_path, dest)
    return dest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--target", default=None)
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args()

    migrations = discover()
    # A missing database is created by connect(); back up only a real, non-empty file.
    existed = os.path.exists(db.DB_PATH) and os.path.getsize(db.DB_PATH) > 0
    conn = db.connect()
    applied = db.applied_versions(conn)

    pending = [m for m in migrations if m.VERSION not in applied]
    if args.target:
        stop = False
        trimmed = []
        for m in pending:
            trimmed.append(m)
            if m.VERSION == args.target:
                stop = True
                break
        pending = trimmed if stop else pending

    if args.status or args.dry_run:
        for m in migrations:
            mark = "applied" if m.VERSION in applied else "pending"
            print("%-9s %-16s %s" % (mark, m.VERSION, getattr(m, "NOTE", "")))
        if args.status or not pending:
            return

    if not pending:
        print("database is up to date (%d migrations)" % len(applied))
        return

    if not args.no_backup and existed:
        print("backup:", backup(db.DB_PATH))

    for m in pending:
        print("applying", m.VERSION, "—", getattr(m, "NOTE", ""))
        try:
            m.up(conn)
            db.record(conn, m.VERSION, getattr(m, "NOTE", ""))
            conn.commit()
        except Exception:
            conn.rollback()
            print("FAILED at", m.VERSION)
            raise
    print("done: %d migration(s) applied" % len(pending))


if __name__ == "__main__":
    main()
