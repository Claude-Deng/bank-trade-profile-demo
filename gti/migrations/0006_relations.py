"""0006_relations — relational views that join entity / market / chapter / buyer / supplier / lane.

These are read-only views on top of the existing tables; no schema change.
"""

VERSION = "0006_relations"

VIEWS = {
    "v_entity_market_chapter": """
        CREATE VIEW IF NOT EXISTS v_entity_market_chapter AS
        SELECT entity_id,
               country_code,
               partner_country                       AS market,
               hs_chapter                            AS chapter,
               MIN(month)                            AS first_month,
               MAX(month)                            AS last_month,
               SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
               SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd,
               COUNT(*)                              AS records
        FROM trade_records
        WHERE amount_usd > 0
        GROUP BY entity_id, country_code, partner_country, hs_chapter
    """,
    "v_entity_market": """
        CREATE VIEW IF NOT EXISTS v_entity_market AS
        SELECT entity_id,
               country_code,
               partner_country AS market,
               MIN(month) AS first_month,
               MAX(month) AS last_month,
               SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
               SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd,
               COUNT(*) AS records,
               COUNT(DISTINCT month) AS months
        FROM trade_records
        WHERE amount_usd > 0
        GROUP BY entity_id, country_code, partner_country
    """,
    "v_buyer_activity": """
        CREATE VIEW IF NOT EXISTS v_buyer_activity AS
        SELECT b.entity_id,
               b.importer_id            AS buyer_id,
               bu.name                  AS buyer_name,
               bu.country_code          AS buyer_country,
               bu.city                  AS buyer_city,
               MIN(b.declaration_date)  AS first_date,
               MAX(b.declaration_date)  AS last_date,
               COUNT(*)                 AS shipments,
               SUM(b.amount_usd)        AS amount_usd,
               COUNT(DISTINCT b.port_discharge) AS lanes,
               COUNT(DISTINCT substr(b.hs_code,1,2)) AS chapters
        FROM bl_records b
        LEFT JOIN buyers bu ON bu.buyer_id = b.importer_id
        WHERE b.entity_id IS NOT NULL
        GROUP BY b.entity_id, b.importer_id
    """,
    "v_buyer_chapter": """
        CREATE VIEW IF NOT EXISTS v_buyer_chapter AS
        SELECT b.entity_id,
               b.importer_id              AS buyer_id,
               substr(b.hs_code,1,2)      AS chapter,
               COUNT(*)                   AS shipments,
               SUM(b.amount_usd)          AS amount_usd,
               MAX(b.declaration_date)    AS last_date
        FROM bl_records b
        WHERE b.entity_id IS NOT NULL
        GROUP BY b.entity_id, b.importer_id, substr(b.hs_code,1,2)
    """,
    "v_entity_supplier": """
        CREATE VIEW IF NOT EXISTS v_entity_supplier AS
        SELECT entity_id,
               partner_entity_uid AS supplier_uid,
               partner_country    AS supplier_country,
               hs_chapter         AS chapter,
               MIN(month)         AS first_month,
               MAX(month)         AS last_month,
               SUM(amount_usd)    AS amount_usd,
               COUNT(*)           AS records
        FROM trade_records
        WHERE partner_entity_uid IS NOT NULL
          AND lower(direction) IN ('i','import')
          AND amount_usd > 0
        GROUP BY entity_id, partner_entity_uid, partner_country, hs_chapter
    """,
    "v_lane_activity": """
        CREATE VIEW IF NOT EXISTS v_lane_activity AS
        SELECT entity_id,
               port_loading   AS from_port,
               port_discharge AS to_port,
               dest_country   AS market,
               COUNT(*)                AS shipments,
               SUM(amount_usd)         AS amount_usd,
               MIN(declaration_date)   AS first_date,
               MAX(declaration_date)   AS last_date
        FROM bl_records
        WHERE entity_id IS NOT NULL
        GROUP BY entity_id, port_loading, port_discharge, dest_country
    """,
    "v_market_chapter": """
        CREATE VIEW IF NOT EXISTS v_market_chapter AS
        SELECT country_code,
               partner_country AS market,
               hs_chapter      AS chapter,
               COUNT(DISTINCT entity_id) AS entities,
               SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
               COUNT(*) AS records
        FROM trade_records
        WHERE amount_usd > 0
        GROUP BY country_code, partner_country, hs_chapter
    """,
    "v_industry_market": """
        CREATE VIEW IF NOT EXISTS v_industry_market AS
        SELECT e.country_code,
               e.industry,
               t.partner_country AS market,
               COUNT(DISTINCT e.entity_id) AS entities,
               SUM(CASE WHEN lower(t.direction) IN ('e','export') THEN t.amount_usd ELSE 0 END) AS export_usd
        FROM trade_records t
        JOIN entities e ON e.entity_id = t.entity_id
        WHERE t.amount_usd > 0
        GROUP BY e.country_code, e.industry, t.partner_country
    """,
    "v_industry_chapter": """
        CREATE VIEW IF NOT EXISTS v_industry_chapter AS
        SELECT e.country_code,
               e.industry,
               t.hs_chapter AS chapter,
               COUNT(DISTINCT e.entity_id) AS entities,
               SUM(CASE WHEN lower(t.direction) IN ('e','export') THEN t.amount_usd ELSE 0 END) AS export_usd
        FROM trade_records t
        JOIN entities e ON e.entity_id = t.entity_id
        WHERE t.amount_usd > 0
        GROUP BY e.country_code, e.industry, t.hs_chapter
    """,
}


def up(conn):
    for name, sql in VIEWS.items():
        conn.execute(sql)
    conn.commit()


def down(conn):
    for name in VIEWS:
        conn.execute(f"DROP VIEW IF EXISTS {name}")
    conn.commit()
