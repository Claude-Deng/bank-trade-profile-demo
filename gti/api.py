"""FastAPI router for the V2 read model (/v1/...).

The v1 routes in app.py stay untouched; this router is additive so the existing
demo keeps working while the country-aware model is built next to it.
"""

from fastapi import APIRouter, HTTPException, Query

from gti import config, db, opportunity, relations, repo

router = APIRouter(prefix="/v1", tags=["v1"])


def _conn():
    return db.connect()


def _require_country(code):
    """404 for unknown or disabled countries — an empty list would hide the mistake."""
    try:
        return config.get_country(code)
    except config.CountryConfigError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/meta")
def v1_meta():
    conn = _conn()
    try:
        data = repo.meta(conn)
        data["identifier_types"] = {
            c["country_code"]: config.identifier_types(c["country_code"])
            for c in config.enabled_countries().values()
        }
        return data
    finally:
        conn.close()


@router.get("/countries")
def v1_countries(enabled_only: bool = True):
    """Every configured country, each carrying its own `enabled` flag.

    `enabled` states that the country's *config and pipeline* are wired, never that
    real trade data exists. Coverage is reported separately by /coverage.
    """
    data = config.enabled_countries() if enabled_only else config.all_countries()
    items = []
    for cfg in data.values():
        item = dict(cfg)
        item["data_status"] = ("synthetic demo data" if cfg["country_code"] in ("CN", "VN")
                               else "no data connected")
        items.append(item)
    return {"count": len(items), "items": items,
            "note": "enabled means the country configuration is wired, not that real "
                    "trade data is available; see /v1/coverage for actual coverage."}


@router.get("/countries/{code}")
def v1_country(code: str):
    """Config detail, available for enabled and disabled countries alike."""
    try:
        cfg = config.get_country(code, require_enabled=False)
    except config.CountryConfigError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    item = dict(cfg)
    item["enabled"] = bool(cfg.get("enabled"))
    item["data_status"] = ("synthetic demo data" if cfg["country_code"] in ("CN", "VN")
                           else "no data connected")
    return item


@router.get("/coverage")
def v1_coverage(country: str | None = None):
    """What data exists, where it came from, and how far it may be trusted.

    A country can be `enabled` (pipeline wired) with zero rows; the two are
    reported separately on purpose.
    """
    if country and country.upper() not in ("ALL", "GLOBAL"):
        _require_country(country)
    country = None if (country or "").upper() in ("ALL", "GLOBAL") else (country or "").upper() or None
    conn = _conn()
    try:
        rows = repo.coverage(conn, country)
        items = []
        for row in rows:
            code = row["country_code"]
            try:
                cfg = config.get_country(code, require_enabled=False)
            except config.CountryConfigError:
                cfg = {"country_code": code, "country_name": code, "enabled": False,
                       "default_language": "en", "default_currency": "USD",
                       "company_identifier_types": []}
            statuses = {r["data_status"] or "unknown": r["n"] for r in conn.execute(
                "SELECT data_status, COUNT(*) AS n FROM entities WHERE country_code = ? "
                "AND COALESCE(entity_type,'') <> 'counterparty' GROUP BY data_status", (code,))}
            records = conn.execute(
                "SELECT COUNT(*) AS n, MIN(month) AS first_month, MAX(month) AS last_month "
                "FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id "
                "WHERE e.country_code = ?", (code,)).fetchone()
            bls = conn.execute(
                "SELECT COUNT(*) AS n FROM bl_records b JOIN entities e ON e.entity_id = b.entity_id "
                "WHERE e.country_code = ?", (code,)).fetchone()["n"]
            sources = [dict(r) for r in conn.execute(
                "SELECT s.source_id, s.source_name, s.source_type, s.is_synthetic, "
                "s.trust_level, s.license_scope, s.last_updated_at "
                "FROM data_sources s WHERE s.source_country = ? OR s.source_id IN "
                "(SELECT DISTINCT t.source_id FROM trade_records t JOIN entities e "
                " ON e.entity_id = t.entity_id WHERE e.country_code = ? AND t.source_id IS NOT NULL)",
                (code, code))]
            items.append({
                **row,
                "country": cfg["country_name"],
                "country_name": cfg["country_name"],
                "enabled": bool(cfg.get("enabled")),
                "data_status": statuses,
                "trade_records": records["n"],
                "first_month": records["first_month"] or row["first_month"],
                "last_month": records["last_month"] or row["last_month"],
                "bl_records": bls,
                "sources": sources,
                "note": ("enabled only means the pipeline is configured; data_status says "
                         "whether the rows are synthetic, imported or verified"),
            })
        seen = {i["country_code"] for i in items}
        for cfg in config.enabled_countries().values():
            code = cfg["country_code"]
            if code in seen:
                continue
            items.append({
                "country_code": code, "country_name": cfg["country_name"],
                "country": cfg["country_name"], "entities": 0, "with_trade": 0,
                "first_month": None, "last_month": None, "enabled": True,
                "data_status": {}, "trade_records": 0, "bl_records": 0,
                "sources": [], "note": "enabled but no records yet",
            })
        items.sort(key=lambda i: (not i["enabled"], -(i.get("trade_records") or 0), i["country_code"]))
        return {"items": items,
                "tiers": {t: conn.execute(
                    "SELECT COUNT(*) FROM entities WHERE identity_status = ?", (t,)).fetchone()[0]
                    for t in ("verified", "synthetic_match", "unverified", "none")}}
    finally:
        conn.close()


@router.get("/entities/search")
def v1_search(q: str = Query(..., min_length=1),
              country: str | None = None,
              limit: int = Query(10, ge=1, le=50),
              offset: int = Query(0, ge=0),
              query_type: str | None = Query(None, pattern="^(tax_id|legal_name|native_name|english_name|alias)$"),
              match_type: str | None = None):
    if country and country.upper() not in ("ALL", "GLOBAL"):
        _require_country(country)
    country = None if (country or "").upper() in ("ALL", "GLOBAL") else (country or "").upper() or None
    if match_type:
        allowed = ("verified_exact", "synthetic_exact_match", "high_confidence",
                   "possible_match", "unverified")
        if match_type not in allowed:
            raise HTTPException(status_code=400, detail="unknown match_type: %s" % match_type)
    conn = _conn()
    try:
        data = repo.search(conn, q, country=country, limit=limit, offset=offset,
                           query_type=query_type, match_type=match_type)
    finally:
        conn.close()
    return {"query": q, **data,
            "note": "Match tiers: verified_exact needs a verified identifier from a "
                    "non-synthetic source; a synthetic identifier is synthetic_exact_match; "
                    "an identical name is only high_confidence. Name matching never "
                    "confirms identity and never merges entities."}


@router.get("/entities")
def v1_entities(q: str = "", country: str | None = None, industry: str | None = None,
                industry_key: str | None = None, market: str | None = None, sort: str = "trade",
                limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0)):
    """Paged company directory (filters are exact; use /entities/search for fuzzy matching)."""
    if country and country.upper() not in ("ALL", "GLOBAL"):
        _require_country(country)
    country = None if (country or "").upper() in ("ALL", "GLOBAL") else (country or "").upper() or None
    if sort not in ("trade", "name", "months"):
        raise HTTPException(400, "invalid sort; use trade | name | months")
    con = _conn()
    try:
        data = repo.list_entities(con, q=q or None, country=country, industry=industry,
                                  industry_key=industry_key,
                                  market=(market or "").upper() or None,
                                  sort=sort, limit=limit, offset=offset)
        from gti import industries as industry_dict
        for item in data.get("items", []):
            item["industry_label"] = industry_dict.labels(item.get("industry"))
        merged = {}
        for facet in data.get("facets", {}).get("industries", []):
            lab = industry_dict.labels(facet.get("industry"))
            facet["label"] = lab
            key = lab.get("key") or facet.get("industry")
            slot = merged.setdefault(key, {"industry": facet.get("industry"), "industry_key": lab.get("key"),
                                           "label": lab, "entities": 0, "countries": facet.get("countries", 0),
                                           "raw": []})
            slot["entities"] += facet.get("entities", 0)
            slot["countries"] = max(slot["countries"], facet.get("countries", 0))
            slot["raw"].append(facet.get("industry"))
        data["facets"]["industries"] = sorted(merged.values(), key=lambda x: x["entities"], reverse=True)
        return data
    finally:
        con.close()


@router.get("/entities/{uid}")
def v1_entity(uid: str):
    conn = _conn()
    try:
        data = repo.entity(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    conn = _conn()
    try:
        row = conn.execute("SELECT source_id, source_type, verification_status, confidence, as_of, evidence_description "
                           "FROM entities WHERE uid=?", (uid,)).fetchone()
    finally:
        conn.close()
    from gti import provenance
    data["provenance"] = provenance.describe(row) if row else None
    return data


@router.get("/provenance")
def v1_provenance():
    from gti import provenance
    conn = _conn()
    try:
        return provenance.summary(conn)
    finally:
        conn.close()


@router.get("/entities/{uid}/shipments")
def v1_shipments(uid: str):
    """Bill-of-lading evidence: buyers, lanes, recent documents."""
    conn = _conn()
    try:
        data = repo.shipments(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    conn = _conn()
    try:
        row = conn.execute("SELECT source_id, source_type, verification_status, confidence, as_of, evidence_description "
                           "FROM entities WHERE uid=?", (uid,)).fetchone()
    finally:
        conn.close()
    from gti import provenance
    data["provenance"] = provenance.describe(row) if row else None
    return data


@router.get("/provenance")
def v1_provenance():
    from gti import provenance
    conn = _conn()
    try:
        return provenance.summary(conn)
    finally:
        conn.close()


@router.get("/dashboard")
def v1_dashboard(country: str = "VN"):
    """Aggregates for the landing page. Vietnam-first by default; `country=GLOBAL` for all markets."""
    c = (country or "VN").upper()
    if c != "GLOBAL":
        _require_country(c)
    conn = _conn()
    try:
        return repo.dashboard(conn, None if c == "GLOBAL" else c)
    finally:
        conn.close()


@router.get("/entities/{uid}/network")
def v1_network(uid: str):
    """Observed trade relationships (partner countries + named buyers)."""
    conn = _conn()
    try:
        data = repo.network(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    conn = _conn()
    try:
        row = conn.execute("SELECT source_id, source_type, verification_status, confidence, as_of, evidence_description "
                           "FROM entities WHERE uid=?", (uid,)).fetchone()
    finally:
        conn.close()
    from gti import provenance
    data["provenance"] = provenance.describe(row) if row else None
    return data


@router.get("/provenance")
def v1_provenance():
    from gti import provenance
    conn = _conn()
    try:
        return provenance.summary(conn)
    finally:
        conn.close()


@router.get("/entities/{uid}/relations")
def entity_relations(uid: str):
    con = db.connect()
    try:
        return relations.for_entity(con, uid)
    except LookupError:
        raise HTTPException(404, "entity not found")
    finally:
        con.close()


@router.get("/matrix/market-chapter")
def market_chapter_matrix(country: str = "VN", limit: int = 8):
    con = db.connect()
    try:
        return relations.market_chapter_matrix(con, country, limit=max(2, min(12, limit)))
    finally:
        con.close()


@router.get("/entities/{uid}/report")
def v1_report(uid: str):
    """Deterministic intelligence report (facts / findings / hypotheses / gaps)."""
    conn = _conn()
    try:
        data = repo.report(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    conn = _conn()
    try:
        row = conn.execute("SELECT source_id, source_type, verification_status, confidence, as_of, evidence_description "
                           "FROM entities WHERE uid=?", (uid,)).fetchone()
    finally:
        conn.close()
    from gti import provenance
    data["provenance"] = provenance.describe(row) if row else None
    return data


@router.get("/provenance")
def v1_provenance():
    from gti import provenance
    conn = _conn()
    try:
        return provenance.summary(conn)
    finally:
        conn.close()


@router.get("/entities/{uid}/opportunities")
def v1_opportunities(uid: str):
    """Rule-based opportunity discovery for one company (demo data)."""
    conn = _conn()
    try:
        data = opportunity.discover(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    conn = _conn()
    try:
        row = conn.execute("SELECT source_id, source_type, verification_status, confidence, as_of, evidence_description "
                           "FROM entities WHERE uid=?", (uid,)).fetchone()
    finally:
        conn.close()
    from gti import provenance
    data["provenance"] = provenance.describe(row) if row else None
    return data


@router.get("/provenance")
def v1_provenance():
    from gti import provenance
    conn = _conn()
    try:
        return provenance.summary(conn)
    finally:
        conn.close()


@router.get("/fx")
def v1_fx(base: str = "USD", quote: str = "VND"):
    conn = _conn()
    try:
        data = repo.fx(conn, base, quote)
    finally:
        conn.close()
    if not data["rates"]:
        raise HTTPException(status_code=404, detail="no FX series for %s/%s" % (base, quote))
    return data

# ---------------------------------------------------------------- 4.5 / 4.6 / 4.7
from . import advisor as _advisor
from . import opportunity_engine as _engine
from . import peer_intel as _peers


@router.get("/entities/{uid}/product-peers")
def product_peers(uid: str, months: int = 18):
    conn = db.connect()
    try:
        data = _peers.product_peers(conn, uid, months)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/entities/{uid}/peer-markets")
def peer_markets(uid: str, months: int = 18):
    conn = db.connect()
    try:
        data = _peers.peer_markets(conn, uid, months)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/entities/{uid}/market-whitespace")
def market_whitespace(uid: str, months: int = 18):
    conn = db.connect()
    try:
        data = _peers.whitespace(conn, uid, months)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/entities/{uid}/opportunities-v2")
def opportunities_v2(uid: str, months: int = 18):
    conn = db.connect()
    try:
        data = _engine.discover(conn, uid, months)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/intelligence/{uid}")
def intelligence(uid: str, months: int = Query(18), country: str | None = None):
    from gti.engines import engine, windows
    if months not in windows.SUPPORTED_MONTHS:
        raise HTTPException(status_code=400,
                            detail={"error": "unsupported_window",
                                    "supported": list(windows.SUPPORTED_MONTHS)})
    conn = db.connect()
    try:
        data = engine.build(conn, uid, months=months, country=country)
        if data:
            from gti import consistency
            eid = conn.execute("SELECT entity_id FROM entities WHERE uid=?", (uid,)).fetchone()
            markets = [m.get("market") for m in (data.get("markets") or [])]
            data["consistency"] = consistency.check(conn, eid[0] if eid else uid, markets)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/entities/{uid}/events")
def entity_events(uid: str, category: str | None = None, year: str | None = None, limit: int = 200):
    from gti import corporate
    conn = db.connect()
    try:
        data = corporate.events(conn, uid, category=category, year=year, limit=min(limit, 500))
    finally:
        conn.close()
    if not data.get("found"):
        raise HTTPException(status_code=404, detail="entity not found")
    return data


@router.get("/entities/{uid}/advisor")
def advisor_report(uid: str, task: str = "company_report", months: int = 18, question: str = ""):
    conn = db.connect()
    try:
        data = _advisor.advise(conn, uid, task, months, question or None)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found")
    return data
