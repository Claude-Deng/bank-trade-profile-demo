"""FastAPI router for the V2 read model (/v1/...).

The v1 routes in app.py stay untouched; this router is additive so the existing
demo keeps working while the country-aware model is built next to it.
"""

from fastapi import APIRouter, HTTPException, Query

from gti import config, db, repo

router = APIRouter(prefix="/v1", tags=["v1"])


def _conn():
    return db.connect()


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
    data = config.enabled_countries() if enabled_only else config.all_countries()
    return list(data.values())


@router.get("/countries/{code}")
def v1_country(code: str):
    try:
        return config.get_country(code)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/coverage")
def v1_coverage(country: str | None = None):
    conn = _conn()
    try:
        return {"items": repo.coverage(conn, country)}
    finally:
        conn.close()


@router.get("/entities/search")
def v1_search(q: str = Query(..., min_length=1),
              country: str | None = None,
              limit: int = Query(10, ge=1, le=50)):
    conn = _conn()
    try:
        items = repo.search(conn, q, country=country, limit=limit)
        return {"query": q, "count": len(items), "items": items,
                "note": "Name similarity is a candidate list, not a confirmed match."}
    finally:
        conn.close()


@router.get("/entities/{uid}")
def v1_entity(uid: str):
    conn = _conn()
    try:
        data = repo.entity(conn, uid)
    finally:
        conn.close()
    if not data:
        raise HTTPException(status_code=404, detail="entity not found: %s" % uid)
    return data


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
