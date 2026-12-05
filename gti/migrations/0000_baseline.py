"""0000 — v1 baseline schema.

The v1 demo database was created by `build_demo_data.py` / `build_evidence.py`,
never by a migration, so an empty database could not be initialised from code
(0001 assumed `entities` already existed). This migration makes the v1 schema
part of the migration chain: everything below is the structure the running
`demo.db` had *before* 0001, so applying 0000 → 0001 → 0002 to an empty file
reproduces the same schema.

Idempotent: every statement is CREATE ... IF NOT EXISTS, so it is a no-op on the
existing demo database where these objects are already present.
"""

VERSION = "0000_baseline"
NOTE = "v1 baseline: entities, trade records, evidence tables, dictionaries and views"

DDL = [
    """CREATE TABLE IF NOT EXISTS entities (
        entity_id TEXT PRIMARY KEY, entity_name TEXT, uscc TEXT, province TEXT, city TEXT,
        industry TEXT, established_year INT, scale_factor REAL, credit_rating_hint TEXT,
        status TEXT, note TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS entity_aliases (
        entity_id TEXT, alias TEXT, alias_type TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS trade_records (
        record_id TEXT, entity_id TEXT, month TEXT, direction TEXT,
        hs_code TEXT, hs_chapter TEXT, partner_country TEXT, currency TEXT,
        amount_original REAL, amount_usd REAL, quantity REAL, unit TEXT,
        transit_flag INT, source TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS hs_chapters (
        chapter TEXT PRIMARY KEY, label TEXT, label_en TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS countries (
        code TEXT PRIMARY KEY, label TEXT, label_en TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS country_aliases (
        raw TEXT PRIMARY KEY, code TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS metric_catalog (
        metric_id TEXT PRIMARY KEY, label TEXT, definition TEXT, unit TEXT, grain TEXT,
        source_view TEXT, owner TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS ports (
        code TEXT PRIMARY KEY, name_zh TEXT, name_en TEXT, country TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS buyers (
        buyer_id TEXT PRIMARY KEY, name TEXT, city TEXT, state TEXT, country TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS bl_records (
        bl_no TEXT, entity_id TEXT, importer_id TEXT, exporter_name TEXT,
        hs_code TEXT, product_desc TEXT, quantity REAL, weight_kg REAL,
        amount_usd REAL, origin_country TEXT, dest_country TEXT,
        port_loading TEXT, port_discharge TEXT, declaration_date TEXT,
        data_type TEXT, source_platform TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS industries (
        industry TEXT PRIMARY KEY, label_en TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_tr_entity_month ON trade_records(entity_id, month)",
    "CREATE INDEX IF NOT EXISTS ix_tr_month ON trade_records(month)",
    # ---- v1 views (definitions identical to build_demo_data.py) -----------
    """CREATE VIEW IF NOT EXISTS v_entity_month AS
       SELECT entity_id, month,
              SUM(CASE WHEN direction='E' AND amount_usd>0 THEN amount_usd ELSE 0 END) AS export_usd,
              SUM(CASE WHEN direction='I' AND amount_usd>0 THEN amount_usd ELSE 0 END) AS import_usd,
              SUM(CASE WHEN amount_usd>0 THEN amount_usd ELSE 0 END) AS total_usd,
              COUNT(*) AS records
       FROM trade_records
       WHERE transit_flag=0 AND amount_usd>0
       GROUP BY entity_id, month""",
    """CREATE VIEW IF NOT EXISTS v_coverage AS
       SELECT e.entity_id,
              COUNT(DISTINCT m.month) AS months_present,
              MIN(m.month) AS first_month,
              MAX(m.month) AS last_month,
              (SELECT COUNT(*) FROM (SELECT DISTINCT month FROM v_entity_month)) AS months_in_dataset
       FROM entities e LEFT JOIN v_entity_month m ON m.entity_id=e.entity_id
       GROUP BY e.entity_id""",
    """CREATE VIEW IF NOT EXISTS v_entity_profile AS
       WITH base AS (
         SELECT entity_id, MONTH AS m, export_usd, import_usd, total_usd FROM v_entity_month
       ),
       last12 AS (
         SELECT entity_id, SUM(export_usd) e12, SUM(import_usd) i12, SUM(total_usd) t12
         FROM base WHERE m > '2025-09' GROUP BY entity_id
       ),
       ytd26 AS (SELECT entity_id, SUM(total_usd) v FROM base WHERE m BETWEEN '2026-01' AND '2026-09' GROUP BY entity_id),
       ytd25 AS (SELECT entity_id, SUM(total_usd) v FROM base WHERE m BETWEEN '2025-01' AND '2025-09' GROUP BY entity_id)
       SELECT e.entity_id, e.entity_name, e.industry, e.province,
              c.months_present, c.first_month, c.last_month,
              ROUND(COALESCE(l.e12,0),2) AS export_12m,
              ROUND(COALESCE(l.i12,0),2) AS import_12m,
              ROUND(COALESCE(l.t12,0),2) AS total_12m,
              ROUND(COALESCE(y26.v,0),2) AS ytd26_usd,
              ROUND(COALESCE(y25.v,0),2) AS ytd25_usd,
              ROUND((COALESCE(y26.v,0)-COALESCE(y25.v,0)) / NULLIF(y25.v,0) * 100, 1) AS yoy_ytd_pct
       FROM entities e
       JOIN v_coverage c ON c.entity_id=e.entity_id
       LEFT JOIN last12 l ON l.entity_id=e.entity_id
       LEFT JOIN ytd26 y26 ON y26.entity_id=e.entity_id
       LEFT JOIN ytd25 y25 ON y25.entity_id=e.entity_id""",
    """CREATE VIEW IF NOT EXISTS v_hs_structure AS
       SELECT t.entity_id, t.hs_chapter, COALESCE(h.label,'') AS label,
              ROUND(SUM(t.amount_usd),2) AS usd,
              ROUND(SUM(t.amount_usd) * 100.0 / SUM(SUM(t.amount_usd)) OVER (PARTITION BY t.entity_id), 1) AS share_pct
       FROM trade_records t LEFT JOIN hs_chapters h ON h.chapter=t.hs_chapter
       WHERE t.transit_flag=0 AND t.amount_usd>0 AND t.hs_code<>''
       GROUP BY t.entity_id, t.hs_chapter""",
    """CREATE VIEW IF NOT EXISTS v_partner_mix AS
       SELECT t.entity_id, COALESCE(a.code, UPPER(TRIM(t.partner_country))) AS country,
              ROUND(SUM(t.amount_usd),2) AS usd,
              ROUND(SUM(t.amount_usd) * 100.0 / SUM(SUM(t.amount_usd)) OVER (PARTITION BY t.entity_id), 1) AS share_pct
       FROM trade_records t
       LEFT JOIN country_aliases a ON LOWER(TRIM(t.partner_country)) = LOWER(a.raw)
       WHERE t.transit_flag=0 AND t.amount_usd>0
       GROUP BY t.entity_id, COALESCE(a.code, UPPER(TRIM(t.partner_country)))""",
    """CREATE VIEW IF NOT EXISTS v_anomaly AS
       WITH m AS (
         SELECT entity_id, month, total_usd FROM v_entity_month WHERE total_usd >= 20000
       )
       SELECT cur.entity_id, cur.month, ROUND(cur.total_usd) AS total_usd,
              ROUND((cur.total_usd - prev.total_usd) * 100.0 / prev.total_usd, 1) AS mom_pct
       FROM m cur
       JOIN m prev
         ON prev.entity_id = cur.entity_id
        AND prev.month = strftime('%Y-%m', date(cur.month || '-01', '-1 month'))
       WHERE prev.total_usd >= 100000 AND ABS((cur.total_usd - prev.total_usd) / prev.total_usd) > 0.30""",
    """CREATE VIEW IF NOT EXISTS v_duplicate_candidates AS
       SELECT entity_id, month, hs_code, ROUND(amount_usd, 2) AS amount_usd, COUNT(*) AS n,
              GROUP_CONCAT(record_id) AS record_ids
       FROM trade_records
       WHERE amount_usd > 0
       GROUP BY entity_id, month, hs_code, ROUND(amount_usd, 2)
       HAVING COUNT(*) > 1""",
    """CREATE VIEW IF NOT EXISTS v_buyer_mix AS
       SELECT b.entity_id, b.importer_id, u.name AS buyer_name, u.city, u.state,
              COUNT(*) AS bl_count,
              ROUND(SUM(COALESCE(b.amount_usd,0)),2) AS usd,
              MIN(b.declaration_date) AS first_date, MAX(b.declaration_date) AS last_date
       FROM bl_records b JOIN buyers u ON u.buyer_id=b.importer_id
       GROUP BY b.entity_id, b.importer_id""",
    """CREATE VIEW IF NOT EXISTS v_lane_mix AS
       SELECT entity_id, port_loading, port_discharge, COUNT(*) AS bl_count,
              ROUND(SUM(COALESCE(amount_usd,0)),2) AS usd
       FROM bl_records GROUP BY entity_id, port_loading, port_discharge""",
    """CREATE VIEW IF NOT EXISTS v_bl_detail AS
       SELECT b.bl_no, b.entity_id, e.entity_name, u.name AS buyer_name, u.city, u.state,
              b.hs_code, b.product_desc, b.quantity, b.weight_kg, b.amount_usd,
              b.port_loading, pl.name_zh AS load_zh, pl.name_en AS load_en,
              b.port_discharge, pd.name_zh AS disch_zh, pd.name_en AS disch_en,
              b.declaration_date, b.data_type
       FROM bl_records b
       JOIN entities e ON e.entity_id=b.entity_id
       JOIN buyers u ON u.buyer_id=b.importer_id
       JOIN ports pl ON pl.code=b.port_loading
       JOIN ports pd ON pd.code=b.port_discharge""",
]


def up(conn):
    for ddl in DDL:
        conn.execute(ddl)


def down(conn):
    for view in ("v_bl_detail", "v_lane_mix", "v_buyer_mix", "v_duplicate_candidates",
                 "v_anomaly", "v_partner_mix", "v_hs_structure", "v_entity_profile",
                 "v_coverage", "v_entity_month"):
        conn.execute("DROP VIEW IF EXISTS %s" % view)
    for table in ("bl_records", "buyers", "ports", "industries", "metric_catalog",
                  "country_aliases", "countries", "hs_chapters", "trade_records",
                  "entity_aliases", "entities"):
        conn.execute("DROP TABLE IF EXISTS %s" % table)
