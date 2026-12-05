"""Give every legal case a unique case number (generator collisions)."""
VERSION = "0028_case_number_unique"


def _split(no):
    if no and no.endswith("号"):
        return no[:-1], "号"
    return no, ""


def up(conn):
    rows = list(conn.execute(
        "SELECT rowid, case_id, case_no FROM legal_cases ORDER BY case_no, rowid"))
    seen = {}
    renamed = 0
    for rowid, case_id, case_no in rows:
        if not case_no:
            continue
        seen[case_no] = seen.get(case_no, 0) + 1
        if seen[case_no] == 1:
            continue
        body, tail = _split(case_no)
        new_no = "%s-%d%s" % (body, seen[case_no], tail)
        conn.execute("UPDATE legal_cases SET case_no=? WHERE rowid=?", (new_no, rowid))
        conn.execute(
            "UPDATE entity_events SET evidence_no=? WHERE event_id=?",
            ("CASE-" + new_no, "EV-lc-%s-0" % _entity_of(conn, case_id)))
        renamed += 1
    dup = conn.execute(
        "SELECT COUNT(*) FROM (SELECT case_no FROM legal_cases GROUP BY case_no HAVING COUNT(*)>1)"
    ).fetchone()[0]
    return {"renamed": renamed, "duplicate_case_numbers": dup}


def _entity_of(conn, case_id):
    row = conn.execute("SELECT entity_id FROM legal_cases WHERE case_id=?", (case_id,)).fetchone()
    return row[0] if row else ""


def down(conn):
    pass