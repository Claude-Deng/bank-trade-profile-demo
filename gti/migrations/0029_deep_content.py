"""0029 — deep content layer (GTI 6.0).

Adds the detail tables that back every clickable row in the company profile:
company introduction & milestones, IP abstracts, person career/education,
case facts/judgment, penalty basis and licence conditions.

Rows are filled by `gti/gen_deep.py` (deterministic, synthesised). This
migration only creates structure so the generator can be re-run safely.
"""
import sqlite3

VERSION = "0029_deep_content"

DDL = [
    """CREATE TABLE IF NOT EXISTS entity_profile_ext (
        entity_id TEXT PRIMARY KEY,
        intro_zh TEXT, intro_en TEXT,
        business_model_zh TEXT, business_model_en TEXT,
        main_products_zh TEXT, main_products_en TEXT,
        customers_zh TEXT, certifications_zh TEXT,
        website TEXT, email TEXT, phone TEXT,
        employees INTEGER, revenue_band TEXT, facility_zh TEXT,
        milestones TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS ip_detail (
        ip_id TEXT PRIMARY KEY,
        abstract_zh TEXT, abstract_en TEXT,
        claims_n INTEGER, claim_1_zh TEXT,
        inventors TEXT, ipc_class TEXT, app_no TEXT, pub_no TEXT, pub_date TEXT,
        expire_date TEXT, trademark_classes TEXT, goods_zh TEXT,
        design_desc_zh TEXT, software_version TEXT, legal_status_zh TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS person_profile_ext (
        person_uid TEXT PRIMARY KEY,
        summary_zh TEXT, summary_en TEXT,
        education_zh TEXT, career_json TEXT,
        birth_place TEXT, nationality TEXT, id_masked TEXT,
        risk_note_zh TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS legal_case_detail (
        case_id TEXT PRIMARY KEY,
        facts_zh TEXT, claim_zh TEXT, judgment_zh TEXT,
        judge TEXT, hearing_date TEXT, appeal_status TEXT,
        parties_json TEXT, evidence_json TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS penalty_detail (
        penalty_id TEXT PRIMARY KEY,
        legal_basis_zh TEXT, rectification_zh TEXT,
        payment_status TEXT, authority_level TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS license_detail (
        license_id TEXT PRIMARY KEY,
        scope_detail_zh TEXT, conditions_zh TEXT,
        issuing_level TEXT, renewal_note_zh TEXT,
        source_id TEXT, provenance TEXT, as_of TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS ix_ip_detail ON ip_detail(ip_id)",
    "CREATE INDEX IF NOT EXISTS ix_case_detail ON legal_case_detail(case_id)",
]


def up(conn: sqlite3.Connection) -> None:
    for ddl in DDL:
        conn.execute(ddl)
    conn.commit()


def down(conn: sqlite3.Connection) -> None:
    for t in ["entity_profile_ext", "ip_detail", "person_profile_ext",
              "legal_case_detail", "penalty_detail", "license_detail"]:
        conn.execute(f"DROP TABLE IF EXISTS {t}")
    conn.commit()
