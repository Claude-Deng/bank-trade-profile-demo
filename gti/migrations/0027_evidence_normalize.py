"""Normalise event evidence numbers and remove duplicate projections."""
VERSION = "0027_evidence_normalize"


def up(conn):
    # judicial events carry the case number; prefix it so the provenance is explicit
    conn.execute(
        """UPDATE entity_events
              SET evidence_no = 'CASE-' || evidence_no
            WHERE category = 'judicial'
              AND evidence_no NOT LIKE 'CASE-%'"""
    )
    # administrative events that came from the penalties table get the same treatment
    conn.execute(
        """UPDATE entity_events
              SET evidence_no = 'PEN-' || evidence_no
            WHERE category = 'admin'
              AND evidence_no NOT LIKE 'PEN-%'
              AND evidence_no NOT LIKE 'EV-%'"""
    )
    # the 0026 projection could insert the same case twice across runs
    conn.execute(
        """DELETE FROM entity_events
            WHERE rowid NOT IN (
              SELECT MIN(rowid) FROM entity_events
               GROUP BY entity_id, evidence_no)"""
    )
    total, uniq = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT evidence_no) FROM entity_events").fetchone()
    return {"events": total, "distinct_evidence": uniq}


def down(conn):
    pass