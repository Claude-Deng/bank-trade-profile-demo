"""Generate W2 profile data (persons, registration, ownership, officers, groups, licences)."""

from __future__ import annotations

import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from gti import gen_w2  # noqa: E402


def main() -> int:
    db = os.environ.get("GTI_DB") or os.path.join(ROOT, "demo.db")
    conn = sqlite3.connect(db)
    try:
        out = gen_w2.build(conn)
        conn.commit()
    finally:
        conn.close()
    print("w2 generated:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
