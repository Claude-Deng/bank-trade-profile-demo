"""Run the W3 generator (legal cases, penalties, IP assets, relation edges)."""

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gti import gen_w3  # noqa: E402

DB = os.environ.get("GTI_DB", "demo.db")


def main() -> int:
    con = sqlite3.connect(DB)
    out = gen_w3.build(con)
    con.close()
    print("w3 generated:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
