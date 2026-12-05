"""0008 — make the relation views agree with the rest of the product.

Two corrections:
  * transit rows (transit_flag = 1) are excluded, exactly like /v1/dashboard and
    the opportunity engine; without this the same company showed two totals.
  * the views keep zero/negative guard conditions for defensive safety.

Views are recreated rather than altered; SQLite has no CREATE OR REPLACE VIEW.
"""
VERSION = "0008_relations_consistency"

DROPS = [
    "v_entity_market",
    "v_entity_market_chapter",
    "v_entity_supplier",
    "v_market_chapter",
    "v_industry_market",
    "v_industry_chapter",
]

CREATES = {
    "v_entity_market": """
        CREATE VIEW v_entity_market AS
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
        WHERE amount_usd > 0 AND transit_flag = 0
        GROUP BY entity_id, country_code, partner_country
    """,
    "v_entity_market_chapter": """
        CREATE VIEW v_entity_market_chapter AS
        SELECT entity_id, country_code, partner_country AS market, hs_chapter AS chapter,
               SUM(amount_usd) AS usd, COUNT(*) AS records
        FROM trade_records
        WHERE amount_usd > 0 AND transit_flag = 0
          AND lower(direction) IN ('e','export')
        GROUP BY entity_id, country_code, partner_country, hs_chapter
    """,
    "v_entity_supplier": """
        CREATE VIEW v_entity_supplier AS
        SELECT entity_id, partner_entity_uid AS supplier_uid, partner_country AS supplier_country,
               hs_chapter AS chapter,
               MIN(month) AS first_month, MAX(month) AS last_month,
               SUM(amount_usd) AS amount_usd, COUNT(*) AS records
        FROM trade_records
        WHERE amount_usd > 0 AND transit_flag = 0
          AND lower(direction) IN ('i','import')
          AND partner_entity_uid IS NOT NULL
        GROUP BY entity_id, partner_entity_uid, partner_country, hs_chapter
    """,
    "v_market_chapter": """
        CREATE VIEW v_market_chapter AS
        SELECT country_code, partner_country AS market, hs_chapter AS chapter,
               SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
               COUNT(DISTINCT entity_id) AS entities
        FROM trade_records
        WHERE amount_usd > 0 AND transit_flag = 0
        GROUP BY country_code, partner_country, hs_chapter
    """,
    "v_industry_market": """
        CREATE VIEW v_industry_market AS
        SELECT e.country_code, e.industry, t.partner_country AS market,
               COUNT(DISTINCT t.entity_id) AS entities,
               SUM(t.amount_usd) AS usd
        FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
        WHERE t.amount_usd > 0 AND t.transit_flag = 0
          AND lower(t.direction) IN ('e','export')
          AND COALESCE(e.entity_type, '') = 'company'
        GROUP BY e.country_code, e.industry, t.partner_country
    """,
    "v_industry_chapter": """
        CREATE VIEW v_industry_chapter AS
        SELECT e.country_code, e.industry, t.hs_chapter AS chapter,
               COUNT(DISTINCT t.entity_id) AS entities,
               SUM(t.amount_usd) AS usd
        FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
        WHERE t.amount_usd > 0 AND t.transit_flag = 0
          AND lower(t.direction) IN ('e','export')
          AND COALESCE(e.entity_type, '') = 'company'
        GROUP BY e.country_code, e.industry, t.hs_chapter
    """,
}

INDEXES = [
    """CREATE INDEX IF NOT EXISTS ix_trade_transit
       ON trade_records(entity_id, transit_flag, partner_country)""",
]


def up(conn):
    for name in DROPS:
        conn.execute("DROP VIEW IF EXISTS " + name)
    for sql in CREATES.values():
        conn.execute(sql)
    for sql in INDEXES:
        conn.execute(sql)
    conn.commit()


def down(conn):
    for name in DROPS:
        conn.execute("DROP VIEW IF EXISTS " + name)
    conn.commit()
