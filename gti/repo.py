"""Read model for the /v1 API.

Every function takes an open sqlite3 connection (row_factory = sqlite3.Row) and
returns plain dicts. No SQL is built from user input except through bound
parameters; ordering is picked from a fixed whitelist.
"""

from gti import config, geo

SORTS = {
    "name": "e.legal_name COLLATE NOCASE ASC",
    "recent": "max_month DESC",
}


def _rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def meta(conn):
    countries = [cfg for cfg in config.all_countries().values()]
    enabled = [c["country_code"] for c in countries if c.get("enabled")]
    marks = ",".join("?" * len(enabled)) or "''"
    row = conn.execute(
        """SELECT COUNT(*) AS entities,
                  SUM(CASE WHEN country_code IN (%s) THEN 1 ELSE 0 END) AS enabled_entities
           FROM entities""" % marks, enabled).fetchone()
    trade = conn.execute(
        "SELECT MIN(month) AS first_month, MAX(month) AS last_month, COUNT(*) AS records "
        "FROM trade_records").fetchone()
    return {
        "version": "v1",
        "model": "gti-2.0",
        "countries": countries,
        "enabled_countries": enabled,
        "entities": {"total": row["entities"], "in_enabled_countries": row["enabled_entities"]},
        "trade": {"first_month": trade["first_month"], "last_month": trade["last_month"],
                  "records": trade["records"]},
        "sources": _rows(conn, "SELECT * FROM data_sources ORDER BY source_id"),
    }


def coverage(conn, country_code=None):
    sql = """SELECT e.country_code,
                    COUNT(DISTINCT e.uid) AS entities,
                    COUNT(DISTINCT t.entity_id) AS with_trade,
                    MIN(t.month) AS first_month, MAX(t.month) AS last_month
             FROM entities e LEFT JOIN trade_records t ON t.entity_id = e.entity_id
             WHERE e.uid IS NOT NULL %s
             GROUP BY e.country_code ORDER BY e.country_code"""
    params = []
    if country_code:
        sql = sql % "AND e.country_code = ?"
        params.append(country_code)
    else:
        sql = sql % ""
    return _rows(conn, sql, params)


def _entity_row(conn, uid):
    rows = _rows(conn, "SELECT * FROM entities WHERE uid = ?", (uid,))
    return rows[0] if rows else None


def _identifiers(conn, uid):
    return _rows(conn,
                 "SELECT identifier_type, identifier_value, issuing_authority, "
                 "verification_status, source_id FROM entity_identifiers WHERE entity_uid = ? "
                 "ORDER BY identifier_type", (uid,))


def _profile(conn, entity):
    uid, eid = entity["uid"], entity["entity_id"]
    row = conn.execute(
        """SELECT MIN(month) AS first_month, MAX(month) AS last_month,
                  COUNT(DISTINCT month) AS months,
                  SUM(CASE WHEN direction = 'export' THEN amount_usd ELSE 0 END) AS export_usd,
                  SUM(CASE WHEN direction = 'import' THEN amount_usd ELSE 0 END) AS import_usd,
                  SUM(amount_usd) AS total_usd
           FROM trade_records WHERE entity_id = ?""", (eid,)).fetchone()
    return {
        "uid": uid,
        "entity_id": eid,
        "country_code": entity["country_code"],
        "legal_name": entity["legal_name"] or entity["entity_name"],
        "native_name": entity["native_name"],
        "english_name": entity["english_name"],
        "short_name": entity["short_name"],
        "entity_type": entity["entity_type"],
        "industry": entity["industry"],
        "province": entity["province"],
        "city": entity["city"],
        "established_year": entity["established_year"],
        "registration_status": entity["registration_status"],
        "identifiers": _identifiers(conn, uid),
        "coverage": {
            "first_month": row["first_month"],
            "last_month": row["last_month"],
            "months_with_data": row["months"],
            "export_usd": round(row["export_usd"] or 0, 2),
            "import_usd": round(row["import_usd"] or 0, 2),
            "total_usd": round(row["total_usd"] or 0, 2),
        },
        "source_id": entity["source_id"],
    }


def _score_entity(conn, entity, query, patterns):
    """Return (score, match_type, evidence) for one candidate row."""
    score = max(
        geo.similarity(query, entity["legal_name"] or ""),
        geo.similarity(query, entity["native_name"] or ""),
        geo.similarity(query, entity["english_name"] or ""),
        geo.similarity(query, entity["short_name"] or ""),
        geo.similarity(query, entity["entity_name"] or ""),
        geo.similarity(query, entity["trading_name"] or ""),
    )
    evidence = {"name_score": round(score, 3)}
    kind = geo.identifier_kind(query, patterns)
    if kind:
        hit = conn.execute(
            "SELECT 1 FROM entity_identifiers WHERE entity_uid=? AND identifier_type=? "
            "AND identifier_value=?", (entity["uid"], kind, query.strip().upper())).fetchone()
        if hit:
            evidence["identifier"] = {"type": kind, "value": query.strip().upper()}
            return 1.0, "exact", evidence
    return score, geo.match_type(score), evidence


def search(conn, query, country=None, limit=10):
    """Candidate list, ranked by name similarity. Never a confirmed match."""
    query = (query or "").strip()
    if not query:
        return []

    sql = "SELECT * FROM entities WHERE uid IS NOT NULL"
    params = []
    if country:
        sql += " AND country_code = ?"
        params.append(country.upper())
    else:
        enabled = [c["country_code"] for c in config.all_countries().values() if c.get("enabled")]
        sql += " AND country_code IN (%s)" % ",".join("?" * len(enabled))
        params.extend(enabled)
    sql += " LIMIT 5000"
    candidates = _rows(conn, sql, params)

    patterns = _patterns(country)
    kind = geo.identifier_kind(query, patterns)
    if kind:
        extra = _rows(conn, """SELECT e.* FROM entities e
                               JOIN entity_identifiers i ON i.entity_uid = e.uid
                               WHERE i.identifier_type = ? AND i.identifier_value = ?""",
                      (kind, query.strip().upper()))
        known = {c["uid"] for c in candidates}
        candidates += [r for r in extra if r["uid"] not in known]

    scored = []
    for entity in candidates:
        score, mtype, evidence = _score_entity(conn, entity, query, patterns)
        if mtype != "unverified":
            scored.append({
                "uid": entity["uid"],
                "country_code": entity["country_code"],
                "name": entity["legal_name"] or entity["entity_name"],
                "native_name": entity["native_name"],
                "english_name": entity["english_name"],
                "industry": entity["industry"],
                "province": entity["province"],
                "match_type": mtype,
                "score": round(score, 3),
                "evidence": evidence,
            })
    scored.sort(key=lambda r: (-r["score"], r["name"]))
    return scored[:limit]

def _patterns(country=None):
    out = {}
    for cfg in config.all_countries().values():
        if country and cfg["country_code"] != country:
            continue
        for ident in cfg.get("company_identifier_types", []):
            out[ident.get("code") or cfg["country_code"]] = ident.get("pattern")
    return out


def entity(conn, uid):
    row = _entity_row(conn, uid)
    if not row:
        return None
    profile = _profile(conn, row)
    series = _rows(conn, """SELECT month,
                                   SUM(CASE WHEN direction='export' THEN amount_usd ELSE 0 END) AS export_usd,
                                   SUM(CASE WHEN direction='import' THEN amount_usd ELSE 0 END) AS import_usd
                            FROM trade_records WHERE entity_id = ? GROUP BY month ORDER BY month""",
                   (row["entity_id"],))
    profile["monthly"] = series
    return profile


def fx(conn, base, quote):
    rows = _rows(conn, """SELECT base_currency, quote_currency, rate, as_of, source, is_synthetic
                          FROM fx_rates WHERE base_currency = ? AND quote_currency = ?
                          ORDER BY as_of""", (base.upper(), quote.upper()))
    return {"base": base.upper(), "quote": quote.upper(), "rates": rows,
            "synthetic": all(r["is_synthetic"] for r in rows) if rows else True}
