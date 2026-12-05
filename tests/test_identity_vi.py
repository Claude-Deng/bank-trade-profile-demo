#!/usr/bin/env python
"""Phase 1 identity test — the ten cases from the brief, run against demo.db.

    python tests/test_identity_vi.py

It calls the read model directly (no HTTP) so the assertion is about matching
logic, not about routing. Every case prints PASS/FAIL; the exit code is 1 if any
case fails.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from gti import db, geo, repo  # noqa: E402

DB = os.environ.get("GTI_DB") or os.path.join(ROOT, "demo.db")
PATTERNS = None
RESULTS = []


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-5s %-52s %s" % ("PASS" if ok else "FAIL", name, detail))


def top(con, q, country=None):
    hits = repo.search(con, q, country=country, limit=5)["items"]
    return hits[0] if hits else None


def main():
    con = db.connect()
    global PATTERNS
    PATTERNS = repo._patterns()

    # 0. normalisation must fold Vietnamese diacritics
    case("normalise: diacritics folded",
         geo.normalize("Đặng Văn Đông") == "dang van dong",
         geo.normalize("Đặng Văn Đông"))

    # 1. Vietnamese name with tones
    h1 = top(con, "Công ty TNHH May mặc Hà Nội")
    case("1. name with tones -> high_confidence",
         h1 is not None and h1["match_type"] == "high_confidence",
         h1 and (h1["uid"], h1["match_type"]))

    # 2. the same name without tones must rank the same entity first
    h2 = top(con, "cong ty tnhh may mac ha noi")
    case("2. name without tones -> same entity",
         h1 and h2 and h2["match_type"] == "high_confidence" and h2["uid"] == h1["uid"],
         h2 and (h2["uid"], h2["match_type"]))

    # 3. legal form stripped must still find it
    h3 = top(con, "May mặc Hà Nội")
    case("3. legal form stripped -> found",
         h3 is not None and h3["uid"] == h1["uid"],
         h3 and (h3["uid"], h3["match_type"]))

    # 4. English name of the same company
    h4 = top(con, "Hà Nội Garment Co., Ltd")
    case("4. English name -> same entity",
         h4 is not None and h4["uid"] == h1["uid"],
         h4 and (h4["uid"], h4["match_type"]))

    # 5. short name
    h5 = top(con, "Hà Nội Garment")
    case("5. short name -> candidate found",
         h5 is not None and h5["match_type"] in ("high_confidence", "possible_match"),
         h5 and (h5["uid"], h5["match_type"]))

    # 6. MST is the only path to verified_exact
    row = con.execute("SELECT entity_uid, identifier_value FROM entity_identifiers "
                      "WHERE identifier_type='MST' LIMIT 1").fetchone()
    h6 = top(con, row["identifier_value"])
    case("6. MST from a synthetic source -> synthetic_exact_match",
         h6 is not None and h6["uid"] == row["entity_uid"]
         and h6["match_type"] == "synthetic_exact_match",
         h6 and (h6["uid"], h6["match_type"], h6["evidence"].get("identifier", {}).get("type")))

    # 7. similar names stay candidates, never verified, never merged
    hits7 = repo.search(con, "May mặc Hà", limit=10)["items"]
    distinct = len({h["uid"] for h in hits7})
    case("7. similar names -> distinct candidates",
         len(hits7) >= 2 and distinct == len(hits7)
         and all(h["match_type"] != "verified_exact" for h in hits7),
         "%d hits / %d uids" % (len(hits7), distinct))

    # 8. two companies, same short name, different MST (same province collision)
    pair = con.execute("""
        SELECT short_name, COUNT(*) n FROM entities
        WHERE country_code='VN' AND short_name IS NOT NULL
        GROUP BY short_name HAVING n > 1 LIMIT 1""").fetchone()
    if pair:
        hits8 = repo.search(con, pair["short_name"], limit=10)["items"]
        uids = {h["uid"] for h in hits8}
        ids = {con.execute("SELECT identifier_value FROM entity_identifiers "
                           "WHERE entity_uid=? AND identifier_type='MST'", (u,)).fetchone()[0]
               for u in uids}
        case("8. same name, different MST -> kept apart",
             len(uids) >= 2 and len(ids) == len(uids)
             and all(h["match_type"] != "verified_exact" for h in hits8),
             "%s -> %d uids / %d MST" % (pair["short_name"], len(uids), len(ids)))
    else:
        case("8. same name, different MST -> kept apart", False, "no duplicate short name in data")

    # 9. same enterprise, different language names -> one uid
    both = top(con, "Công ty TNHH May mặc Hà Nội")
    eng = top(con, "Hà Nội Garment Co., Ltd")
    case("9. native vs English name -> one uid",
         both and eng and both["uid"] == eng["uid"], both and both["uid"])

    # 10. unknown company -> no result, and nothing pretends to be verified
    case("10. unknown company -> empty",
         repo.search(con, "Công ty TNHH Không Tồn Tại 123")["items"] == [],
         "no hits")

    # 11. cross-country identifier overlap must not leak
    uscc = con.execute("SELECT identifier_value FROM entity_identifiers "
                       "WHERE identifier_type='USCC' LIMIT 1").fetchone()[0]
    mst = con.execute("SELECT identifier_value FROM entity_identifiers "
                      "WHERE identifier_type='MST' LIMIT 1").fetchone()[0]
    case("11a. CN USCC queried in VN -> 0",
         repo.search(con, uscc, country="VN")["items"] == [], uscc)
    case("11b. VN MST queried in CN -> 0",
         repo.search(con, mst, country="CN")["items"] == [], mst)

    # 12. name-only search can never return verified_exact
    names = ["Công ty TNHH May mặc Hà Nội", "Cà phê Phương Nam", "Hải Phát",
             "Điện tử Yên Bái", "Gỗ Bình Dương"]
    bad = []
    for n in names:
        for h in repo.search(con, n, limit=5)["items"]:
            if h["match_type"] == "verified_exact":
                bad.append((n, h["uid"]))
    case("12. name search never yields verified_exact", not bad, str(bad[:3]))

    con.close()
    failed = [r for r in RESULTS if not r[1]]
    print("\n%d cases, %d failed" % (len(RESULTS), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
