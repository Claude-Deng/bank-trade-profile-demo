"""Bank demo API: read-only JSON over demo.db. No model calls, deterministic numbers."""
import os
import sqlite3
from datetime import date

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
import analytics
from starlette.exceptions import HTTPException as StarletteHTTPException

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("GTI_DB") or os.path.join(BASE, "demo.db")
WEB = os.path.join(BASE, "web")
AS_OF = "2026-09"
_ENTITY_CACHE: dict[str, dict] = {}
_WARM_IDS: list[str] = []
MONTHS = []
_y, _m = 2025, 1
while (_y, _m) <= (2026, 9):
    MONTHS.append("%04d-%02d" % (_y, _m))
    _m += 1
    if _m == 13:
        _y, _m = _y + 1, 1

app = FastAPI(
    title="GEI — Global Enterprise Intelligence",
    description=("Global Enterprise Intelligence platform: company identity, ownership, "
                 "people, corporate relationships, legal and compliance events, intellectual "
                 "property, licences and business/trade activity. Demo data is synthetic."),
    version="6.0",
)
app.mount("/static", StaticFiles(directory=WEB), name="static")

# V2 prototype front-end (independent of the v1 page, which stays as it is).
V2_WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "v2")
if os.path.isdir(V2_WEB):
    app.mount("/v2", StaticFiles(directory=V2_WEB, html=True), name="v2")

@app.middleware("http")
async def _no_store_v2(request, call_next):
    """The V2 prototype is edited live during the demo build: never cache it."""
    response = await call_next(request)
    if request.url.path.startswith("/v2"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response

    app.mount("/v2/static", StaticFiles(directory=V2_WEB), name="v2-static")

# Customer service portal (phase 1): static shell + demo-role session API.
PORTAL_WEB = os.path.join(BASE, "web", "portal")
if os.path.isdir(PORTAL_WEB):
    app.mount("/portal", StaticFiles(directory=PORTAL_WEB, html=True), name="portal")

@app.middleware("http")
async def _no_store_portal(request, call_next):
    """Portal shell is iterated during the pilot: never cache it."""
    response = await call_next(request)
    if request.url.path.startswith("/portal"):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response

# V2 read model (additive). v1 routes below are untouched.
from gti.api import router as v1_router
from gti.profile_api import router as profile_router  # noqa: E402
from gti.directory_api import router as directory_router  # noqa: E402
from gti.risk_api import router as risk_router  # noqa: E402
from gti.trade_api import router as trade_router
from gti.overview_api import router as overview_router  # noqa: E402
from gti.portal_api import router as portal_router  # noqa: E402

app.include_router(overview_router)
app.include_router(v1_router)
app.include_router(profile_router, prefix="/v1")
app.include_router(directory_router)
app.include_router(risk_router)
app.include_router(trade_router)
app.include_router(portal_router)


@app.exception_handler(StarletteHTTPException)
async def _localized_http_error(request, exc):
    """Translate customer-service messages to the caller's language.

    Unknown messages (including the GEI intelligence API's own strings) are
    returned unchanged, so this never masks an error.
    """
    from gti import cs_i18n

    detail = exc.detail
    if isinstance(detail, str):
        detail = cs_i18n.translate(detail, cs_i18n.lang_from_request(request))
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": detail},
        headers=getattr(exc, "headers", None),
    )


@app.on_event("startup")
def _customer_service_startup():
    """Create the customer-service database if missing; never touches demo.db."""
    from gti import cs_config, cs_db

    cs_config.ensure_dirs()
    cs_db.ensure_schema()
    s = cs_config.settings()
    if s["production"] and not cs_config.smtp_configured(s):
        import logging

        logging.getLogger("gei.portal").warning(
            "SMTP is not configured: email verification cannot be delivered in production."
        )



def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def money(v):
    return round(float(v or 0), 2)


V1_COUNTRY = "CN"   # the legacy v1 demo is the China export view; V2 rows live in /v1


def v1_scope(con, entity_id):
    """Return the row's country, so v1 endpoints can refuse V2-only entities."""
    row = con.execute(
        "SELECT COALESCE(country_code, ?) AS cc FROM entities WHERE entity_id=?",
        (V1_COUNTRY, entity_id)).fetchone()
    return row["cc"] if row else None


@app.get("/")
def index():
    return RedirectResponse(url="/v2/", status_code=307)


@app.get("/legacy")
def legacy_index():
    return FileResponse(os.path.join(WEB, "index.html"))


@app.get("/api/meta")
def meta():
    con = db()
    n_ent = con.execute(
        "SELECT COUNT(*) FROM entities WHERE COALESCE(country_code,?) = ?",
        (V1_COUNTRY, V1_COUNTRY)).fetchone()[0]
    n_rec = con.execute(
        "SELECT COUNT(*) FROM trade_records WHERE COALESCE(country_code,?) = ?",
        (V1_COUNTRY, V1_COUNTRY)).fetchone()[0]
    n_bl = con.execute(
        "SELECT COUNT(*) FROM bl_records b JOIN entities e ON e.entity_id=b.entity_id "
        "WHERE COALESCE(e.country_code,?) = ?", (V1_COUNTRY, V1_COUNTRY)).fetchone()[0]
    con.close()
    return {
        "as_of": AS_OF,
        "dataset": {"entities": n_ent, "records": n_rec, "bl_records": n_bl,
                    "months": len(MONTHS), "from": MONTHS[0], "to": MONTHS[-1]},
        "rules": ["exclude_transit", "exclude_nonpositive", "equal_window_yoy", "missing_not_zero"],
    }


_REGISTRY: list[dict] | None = None


def _registry(con) -> list[dict]:
    """The whole book of business in one list; static data, so compute once."""
    global _REGISTRY
    if _REGISTRY is None:
        rows = con.execute(
            """SELECT e.entity_id AS id, e.entity_name AS name, e.industry, e.province,
                      COALESCE(p.total_12m, 0) AS total_12m, p.yoy_ytd_pct AS yoy,
                      p.months_present AS months,
                      (SELECT COUNT(*) FROM bl_records b WHERE b.entity_id = e.entity_id) AS bl
               FROM entities e LEFT JOIN v_entity_profile p ON p.entity_id = e.entity_id
               WHERE COALESCE(e.country_code, 'CN') = 'CN'""").fetchall()
        _REGISTRY = [dict(r) for r in rows]
    return _REGISTRY


@app.get("/api/entities")
def list_entities(q: str = "", industry: str = "", province: str = "",
                  sort: str = "total_12m", page: int = 1, size: int = 25):
    """Browse the whole book of business, not just the nine demo cases."""
    page = max(1, page)
    size = min(100, max(5, size))
    con = db()
    rows = _registry(con)
    con.close()

    q = q.strip().lower()
    items = [r for r in rows
             if (not q or q in r["name"].lower() or q in (r["id"] or "").lower())
             and (not industry or r["industry"] == industry)
             and (not province or r["province"] == province)]

    keys = {
        "total_12m": lambda r: (-(r["total_12m"] or 0), r["name"]),
        "yoy": lambda r: (-(r["yoy"] if r["yoy"] is not None else -999), r["name"]),
        "months": lambda r: ((r["months"] or 0), -(r["total_12m"] or 0)),
        "name": lambda r: r["name"],
    }
    items.sort(key=keys.get(sort, keys["total_12m"]))

    total = len(items)
    chunk = items[(page - 1) * size: page * size]
    return {"total": total, "page": page, "size": size,
            "industries": sorted({r["industry"] for r in rows}),
            "provinces": sorted({r["province"] for r in rows}),
            "items": chunk}


@app.get("/api/resolve")
def resolve(q: str = Query(default="", max_length=60)):
    q = q.strip()
    if not q:
        return {"items": []}
    con = db()
    like = "%" + q + "%"
    rows = con.execute(
        """SELECT entity_id, entity_name, uscc, province, city, industry,
                  CASE WHEN entity_name = ? THEN 3
                       WHEN entity_name LIKE ? THEN 2
                       ELSE 1 END AS score
           FROM entities
           WHERE COALESCE(country_code, 'CN') = 'CN'
             AND (entity_name LIKE ? OR uscc LIKE ?)
           ORDER BY score DESC, entity_name LIMIT 8""",
        (q, q + "%", like, like)).fetchall()
    alias = con.execute(
        "SELECT a.entity_id FROM entity_aliases a JOIN entities e ON e.entity_id=a.entity_id "
        "WHERE a.alias LIKE ? AND COALESCE(e.country_code,'CN')='CN' LIMIT 8", (like,)).fetchall()
    ids = {r["entity_id"] for r in rows} | {r["entity_id"] for r in alias}
    out = []
    for eid in ids:
        e = con.execute("SELECT entity_id, entity_name, uscc, province, city, industry FROM entities WHERE entity_id=?", (eid,)).fetchone()
        hit_alias = con.execute("SELECT alias, alias_type FROM entity_aliases WHERE entity_id=? LIMIT 2", (eid,)).fetchall()
        n = con.execute("SELECT COUNT(*) FROM trade_records WHERE entity_id=?", (eid,)).fetchone()[0]
        out.append({
            "entity_id": eid, "name": e["entity_name"], "uscc": e["uscc"],
            "province": e["province"], "city": e["city"], "industry": e["industry"],
            "records": n,
            "aliases": [{"alias": a["alias"], "type": a["alias_type"]} for a in hit_alias],
            "exact": e["entity_name"] == q,
        })
    con.close()
    out.sort(key=lambda x: (not x["exact"], x["entity_id"]))
    return {"items": out[:8]}


@app.get("/api/peers/{entity_id}")
def api_peers(entity_id: str):
    con = db()
    try:
        if v1_scope(con, entity_id) != V1_COUNTRY:
            raise HTTPException(404, "entity not in the v1 dataset")
        data = analytics.peers(con, entity_id)
    finally:
        con.close()
    if not data:
        raise HTTPException(404, "entity not found")
    return data


@app.get("/api/hypotheses/{entity_id}")
def api_hypotheses(entity_id: str):
    con = db()
    try:
        if v1_scope(con, entity_id) != V1_COUNTRY:
            raise HTTPException(404, "entity not in the v1 dataset")
        return {"items": analytics.hypotheses(con, entity_id)}
    finally:
        con.close()

@app.get("/api/entity/{entity_id}")
def entity(entity_id: str):
    if entity_id in _ENTITY_CACHE:
        return _ENTITY_CACHE[entity_id]
    con = db()
    e = con.execute("SELECT * FROM entities WHERE entity_id=?", (entity_id,)).fetchone()
    if not e:
        con.close()
        raise HTTPException(404, "entity not found")
    p = con.execute("SELECT * FROM v_entity_profile WHERE entity_id=?", (entity_id,)).fetchone()
    cov = con.execute("SELECT * FROM v_coverage WHERE entity_id=?", (entity_id,)).fetchone()
    series = con.execute(
        "SELECT month, ROUND(total_usd,2) AS usd, records FROM v_entity_month WHERE entity_id=? ORDER BY month",
        (entity_id,)).fetchall()
    present = {r["month"] for r in series}
    missing = [m for m in MONTHS if m not in present]
    hs = con.execute(
        """SELECT h.hs_chapter AS chapter, c.label AS label_zh, c.label_en AS label_en,
                  ROUND(h.usd,2) AS usd, h.share_pct
           FROM v_hs_structure h LEFT JOIN hs_chapters c ON c.chapter=h.hs_chapter
           WHERE h.entity_id=? AND h.usd>0 ORDER BY h.usd DESC""", (entity_id,)).fetchall()
    unclassified = con.execute(
        "SELECT COUNT(*) FROM trade_records WHERE entity_id=? AND (hs_code='' OR hs_code IS NULL)",
        (entity_id,)).fetchone()[0]
    partners = con.execute(
        """SELECT m.country AS code, c.label AS label_zh, c.label_en AS label_en,
                  ROUND(m.usd,2) AS usd, m.share_pct
           FROM v_partner_mix m LEFT JOIN countries c ON c.code=m.country
           WHERE m.entity_id=? ORDER BY m.usd DESC""", (entity_id,)).fetchall()
    unknown_ctry = [r["code"] for r in partners if r["label_zh"] is None]
    anomalies = con.execute(
        "SELECT month, ROUND(total_usd) AS usd, mom_pct FROM v_anomaly WHERE entity_id=? ORDER BY ABS(mom_pct) DESC LIMIT 3",
        (entity_id,)).fetchall()
    ev = con.execute(
        """SELECT COUNT(*) AS bl, COUNT(DISTINCT importer_id) AS buyers,
                  ROUND(SUM(CASE WHEN amount_usd IS NULL THEN 1 ELSE 0 END)*100.0/COUNT(*),1) AS null_pct,
                  ROUND(SUM(COALESCE(amount_usd,0)),2) AS usd
           FROM bl_records WHERE entity_id=?""", (entity_id,)).fetchone()
    lanes = con.execute("SELECT COUNT(*) FROM v_lane_mix WHERE entity_id=?", (entity_id,)).fetchone()[0]
    alias_rows = con.execute("SELECT alias, alias_type FROM entity_aliases WHERE entity_id=? LIMIT 3",
                             (entity_id,)).fetchall()
    con.close()

    flags = []
    if not series:
        flags.append("no_data")
    if missing and series:
        flags.append("coverage_gap")
    if p["yoy_ytd_pct"] is None:
        flags.append("yoy_not_applicable")
    if unclassified:
        flags.append("hs_unclassified")
    if ev["null_pct"] and ev["null_pct"] > 0:
        flags.append("bl_amount_missing")
    if unknown_ctry:
        flags.append("country_unmapped")

    payload = {
        "entity": {"id": e["entity_id"], "name": e["entity_name"], "uscc": e["uscc"],
                   "province": e["province"], "city": e["city"], "industry": e["industry"],
                   "established": e["established_year"],
                   "aliases": [{"alias": a["alias"], "type": a["alias_type"]} for a in alias_rows]},
        "profile": {"months_present": p["months_present"], "first_month": p["first_month"],
                    "last_month": p["last_month"], "total_12m": money(p["total_12m"]),
                    "export_12m": money(p["export_12m"]), "import_12m": money(p["import_12m"]),
                    "ytd26": money(p["ytd26_usd"]), "ytd25": money(p["ytd25_usd"]),
                    "yoy_pct": p["yoy_ytd_pct"]},
        "series": [{"month": r["month"], "usd": r["usd"], "records": r["records"]} for r in series],
        "missing_months": missing,
        "hs": [dict(r) for r in hs],
        "hs_unclassified_records": unclassified,
        "partners": [dict(r) for r in partners],
        "partners_unmapped": unknown_ctry,
        "anomalies": [dict(r) for r in anomalies],
        "evidence": {"bl": ev["bl"], "buyers": ev["buyers"], "lanes": lanes,
                     "usd": money(ev["usd"]), "amount_missing_pct": ev["null_pct"] or 0},
        "coverage": {"present": len(series), "total": len(MONTHS)},
        "flags": flags,
        "as_of": AS_OF,
    }
    _ENTITY_CACHE[entity_id] = payload
    return payload


@app.get("/api/drilldown/{entity_id}")
def drilldown(entity_id: str, month: str, chapter: str | None = None):
    con = db()
    if month not in MONTHS:
        con.close()
        raise HTTPException(400, "bad month")
    if chapter:
        rows = con.execute(
            """SELECT month, ROUND(SUM(amount_usd),2) AS usd, COUNT(*) AS n
               FROM trade_records
               WHERE entity_id=? AND hs_chapter=? AND transit_flag=0 AND amount_usd>0
               GROUP BY month ORDER BY month""", (entity_id, chapter)).fetchall()
        con.close()
        return {"kind": "chapter", "chapter": chapter, "series": [dict(r) for r in rows]}
    hs = con.execute(
        """SELECT hs_chapter AS chapter, ROUND(SUM(amount_usd),2) AS usd, COUNT(*) AS n
           FROM trade_records
           WHERE entity_id=? AND month=? AND transit_flag=0 AND amount_usd>0
           GROUP BY hs_chapter ORDER BY usd DESC""", (entity_id, month)).fetchall()
    split = con.execute(
        """SELECT ROUND(SUM(CASE WHEN direction='E' THEN amount_usd ELSE 0 END),2) AS export_usd,
                  ROUND(SUM(CASE WHEN direction='I' THEN amount_usd ELSE 0 END),2) AS import_usd,
                  ROUND(SUM(amount_usd),2) AS total_usd, COUNT(*) AS records
           FROM trade_records WHERE entity_id=? AND month=? AND transit_flag=0 AND amount_usd>0""",
        (entity_id, month)).fetchone()
    bl = con.execute(
        "SELECT COUNT(*) AS n, COUNT(DISTINCT importer_id) AS buyers FROM bl_records WHERE entity_id=? AND substr(declaration_date,1,7)=?",
        (entity_id, month)).fetchone()
    rows = con.execute(
        """SELECT t.hs_code, c.label AS label_zh, c.label_en AS label_en,
                  ROUND(t.amount_usd,2) AS usd, t.partner_country, t.direction
           FROM trade_records t LEFT JOIN hs_chapters c ON c.chapter=t.hs_chapter
           WHERE t.entity_id=? AND t.month=? AND t.transit_flag=0 AND t.amount_usd>0
           ORDER BY t.amount_usd DESC LIMIT 12""", (entity_id, month)).fetchall()
    con.close()
    return {"kind": "month", "month": month,
            "split": {k: money(v) if isinstance(v, float) else v for k, v in dict(split).items()},
            "hs": [dict(r) for r in hs], "bl": dict(bl),
            "records": [dict(r) for r in rows]}


@app.get("/api/shipments/{entity_id}")
def shipments(entity_id: str):
    con = db()
    buyers = con.execute(
        """SELECT buyer_name, city, state, bl_count, ROUND(usd,2) AS usd, first_date, last_date
           FROM v_buyer_mix WHERE entity_id=? ORDER BY usd DESC, bl_count DESC LIMIT 12""",
        (entity_id,)).fetchall()
    lanes = con.execute(
        """SELECT l.port_loading, pl.name_zh AS load_zh, pl.name_en AS load_en,
                  l.port_discharge, pd.name_zh AS disch_zh, pd.name_en AS disch_en,
                  l.bl_count, ROUND(l.usd,2) AS usd
           FROM v_lane_mix l JOIN ports pl ON pl.code=l.port_loading
           JOIN ports pd ON pd.code=l.port_discharge
           WHERE l.entity_id=? ORDER BY l.usd DESC LIMIT 8""", (entity_id,)).fetchall()
    recent = con.execute(
        """SELECT bl_no, declaration_date, buyer_name, hs_code, weight_kg, amount_usd,
                  load_zh, load_en, disch_zh, disch_en
           FROM v_bl_detail WHERE entity_id=? ORDER BY declaration_date DESC LIMIT 15""",
        (entity_id,)).fetchall()
    con.close()
    return {"buyers": [dict(r) for r in buyers], "lanes": [dict(r) for r in lanes],
            "recent": [dict(r) for r in recent]}


@app.get("/api/bl/{bl_no}")
def bl(bl_no: str):
    con = db()
    r = con.execute("SELECT * FROM v_bl_detail WHERE bl_no=?", (bl_no,)).fetchone()
    con.close()
    if not r:
        raise HTTPException(404, "bl not found")
    return dict(r)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)

DEMO_IDS = ["E0004", "E0031", "E0041", "E0051", "E0061", "E0071", "E0011", "E0012", "E0021"]


@app.on_event("startup")
def _warm_demo_cache():
    """Pre-compute the nine demo entities so the first click is instant."""
    import threading

    def run():
        for eid in DEMO_IDS:
            try:
                entity(eid)
                con = db()
                analytics.hypotheses(con, eid)
                analytics.peers(con, eid)
                con.close()
            except Exception:
                pass

    threading.Thread(target=run, daemon=True).start()