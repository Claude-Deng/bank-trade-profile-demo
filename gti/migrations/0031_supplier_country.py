"""0031: backfill buyer_purchases.supplier_country from entities."""
VERSION = "0031_supplier_country"

SQL = """
UPDATE buyer_purchases SET supplier_country = (
  SELECT e.country_code FROM entities e WHERE e.entity_id = buyer_purchases.supplier_uid
) WHERE supplier_uid IS NOT NULL
"""


def up(conn):
    conn.execute(SQL)
    return {"version": VERSION}


def down(conn):
    return {"version": VERSION, "skipped": True}
