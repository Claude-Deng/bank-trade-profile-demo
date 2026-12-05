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


TRUSTED_LEVELS = ("source_verified", "identity_verified")
SYNTHETIC_LEVELS = ("synthetic",)


def _source_trust(conn, source_id):
    """What the data source actually claims about itself."""
    if not source_id:
        return {"source_id": None, "is_synthetic": True, "trust_level": "unknown",
                "source_type": None, "source_name": None}
    row = conn.execute(
        "SELECT source_id, source_name, source_type, is_synthetic, trust_level "
        "FROM data_sources WHERE source_id = ?", (source_id,)).fetchone()
    if not row:
        return {"source_id": source_id, "is_synthetic": True, "trust_level": "unknown",
                "source_type": None, "source_name": None}
    item = dict(row)
    item["is_synthetic"] = bool(item.get("is_synthetic"))
    return item


def _trusted(source):
    return (not source["is_synthetic"]) and source["trust_level"] in TRUSTED_LEVELS


def _data_status(entity):
    status = entity.get("data_status") if isinstance(entity, dict) else entity["data_status"]
    return status or "imported_unverified"


def _identifiers(conn, uid):
    return _rows(conn,
                 "SELECT identifier_type, identifier_value, issuing_authority, "
                 "verification_status, source_id, synthetic FROM entity_identifiers "
                 "WHERE entity_uid = ? ORDER BY identifier_type", (uid,))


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


def _name_query_type(entity, parts):
    """Which name field produced the winning score (for the API contract)."""
    best = max(parts.items(), key=lambda kv: kv[1])
    field, score = best
    if score <= 0:
        return None
    return {"legal_name": "legal_name", "native_name": "native_name",
            "english_name": "english_name", "short_name": "alias",
            "entity_name": "legal_name", "trading_name": "alias"}.get(field)


def _score_entity(conn, entity, query, patterns):
    """Return (score, match_type, evidence, explain) for one candidate row."""
    parts = {
        "legal_name": geo.similarity(query, entity["legal_name"] or ""),
        "native_name": geo.similarity(query, entity["native_name"] or ""),
        "english_name": geo.similarity(query, entity["english_name"] or ""),
        "short_name": geo.similarity(query, entity["short_name"] or ""),
        "entity_name": geo.similarity(query, entity["entity_name"] or ""),
        "trading_name": geo.similarity(query, entity["trading_name"] or ""),
    }
    score = max(parts.values())
    evidence = {"name_score": round(score, 3), "query_type": _name_query_type(entity, parts)}
    for kind, pattern_country in geo.identifier_match(query, patterns):
        if pattern_country is not None and pattern_country != entity["country_code"]:
            continue
        hit = conn.execute(
            "SELECT verification_status, source_id, synthetic FROM entity_identifiers "
            "WHERE entity_uid=? AND identifier_type=? AND identifier_value=? "
            "AND country_code=? AND verification_status='verified'",
            (entity["uid"], kind, query.strip().upper(), entity["country_code"])).fetchone()
        if hit:
            source = _source_trust(conn, hit["source_id"])
            trusted = _trusted(source) and not hit["synthetic"]
            evidence["identifier"] = {"type": kind, "value": query.strip().upper(),
                                      "country_code": entity["country_code"],
                                      "source_id": hit["source_id"],
                                      "synthetic": bool(hit["synthetic"]),
                                      "source_type": source["source_type"],
                                      "trust_level": source["trust_level"]}
            evidence["query_type"] = "tax_id"
            explain = {
                "reason": ("identifier matched a verified source" if trusted
                           else "identifier matched, but the source is synthetic"
                           if source["is_synthetic"] else
                           "identifier matched, but the source is not identity-verified"),
                "identifier_verified": trusted,
                "source_verified": source["trust_level"] in TRUSTED_LEVELS,
                "is_synthetic": bool(source["is_synthetic"]),
                "query_type": "tax_id",
            }
            # a verified identifier outranks every name-based signal;
            # a synthetic one still outranks names but is not an identity proof
            return 1.0, geo.match_type(1.0, identifier_hit=True, source_trusted=trusted), evidence, explain
    mtype = geo.match_type(score)
    explain = {
        "reason": "name normalisation and similarity only; an identity document was not matched",
        "identifier_verified": False,
        "source_verified": False,
        "is_synthetic": _data_status(entity) == "synthetic",
        "query_type": evidence["query_type"],
    }
    return score, mtype, evidence, explain


def search(conn, query, country=None, limit=10, offset=0, query_type=None, match_type=None):
    """Candidate list, ranked by name similarity. Never a confirmed match.

    `match_type` filters the tier, `query_type` narrows by the field that matched,
    and the response carries pagination plus the tier histogram so a client can
    show "12 candidates, 0 verified" instead of a single misleading hit.
    """
    query = (query or "").strip()
    limit = max(1, min(int(limit or 10), 50))
    offset = max(0, int(offset or 0))
    empty = {"items": [], "total": 0, "count": 0, "limit": limit, "offset": offset,
             "query_type": query_type, "match_type": match_type,
             "tiers": {t: 0 for t in geo.MATCH_TIERS}}
    if not query:
        return empty

    country = country.upper() if country else None
    sql = "SELECT * FROM entities WHERE uid IS NOT NULL"
    params = []
    if country:
        sql += " AND country_code = ?"
        params.append(country)
    else:
        enabled = [c["country_code"] for c in config.all_countries().values() if c.get("enabled")]
        sql += " AND country_code IN (%s)" % ",".join("?" * len(enabled))
        params.extend(enabled)
    sql += " LIMIT 5000"
    candidates = _rows(conn, sql, params)

    patterns = _patterns(country)
    known = {c["uid"] for c in candidates}
    for kind, pattern_country in geo.identifier_match(query, patterns):
        if country and pattern_country not in (None, country):
            continue
        extra = _rows(conn, """SELECT e.* FROM entities e
                               JOIN entity_identifiers i ON i.entity_uid = e.uid
                               WHERE i.identifier_type = ? AND i.identifier_value = ?
                                 AND i.country_code = e.country_code
                                 AND i.verification_status = 'verified'""",
                      (kind, query.strip().upper()))
        for row in extra:
            if country and row["country_code"] != country:
                continue
            if row["uid"] not in known:
                known.add(row["uid"])
                candidates.append(row)

    scored = []
    tiers = {t: 0 for t in geo.MATCH_TIERS}
    for entity in candidates:
        score, mtype, evidence, explain = _score_entity(conn, entity, query, patterns)
        if mtype == "unverified":
            continue
        tiers[mtype] += 1
        scored.append({
            "uid": entity["uid"],
            "country_code": entity["country_code"],
            "identifiers": [],
            "name": entity["legal_name"] or entity["entity_name"],
            "native_name": entity["native_name"],
            "english_name": entity["english_name"],
            "industry": entity["industry"],
            "province": entity["province"],
            "match_type": mtype,
            "score": round(score, 3),
            "evidence": evidence,
            "explain_match": explain,
            "data_status": _data_status(entity),
        })
    if scored:
        uid_list = [r["uid"] for r in scored]
        marks = ",".join("?" * len(uid_list))
        ident = {}
        for row in conn.execute(
                "SELECT entity_uid, identifier_type, identifier_value FROM entity_identifiers "
                "WHERE entity_uid IN (%s) AND verification_status = 'verified' "
                "ORDER BY CASE identifier_type WHEN 'MST' THEN 0 WHEN 'USCC' THEN 0 ELSE 1 END"
                % marks, uid_list):
            ident.setdefault(row["entity_uid"], {"type": row["identifier_type"],
                                                 "value": row["identifier_value"]})
        for item in scored:
            hit = ident.get(item["uid"])
            if hit:
                item["identifiers"] = [hit]

    scored.sort(key=lambda r: (-r["score"], r["name"]))

    if match_type:
        wanted = match_type.strip().lower()
        scored = [r for r in scored if r["match_type"] == wanted]
    if query_type:
        wanted = query_type.strip().lower()
        scored = [r for r in scored if (r["evidence"].get("query_type") or "") == wanted]

    total = len(scored)
    page = scored[offset:offset + limit]
    return {"items": page, "total": total, "count": total, "limit": limit,
            "offset": offset, "query_type": query_type, "match_type": match_type,
            "tiers": tiers}

def _patterns(country=None):
    """identifier code -> {pattern, country}, never overwriting one country with another."""
    out = {}
    country = country.upper() if country else None
    for cfg in config.all_countries().values():
        if country and cfg["country_code"] != country:
            continue
        for ident in cfg.get("company_identifier_types", []):
            code = ident.get("code") or cfg["country_code"]
            existing = out.get(code)
            if existing and existing["pattern"] != ident.get("pattern"):
                # same code in two countries (e.g. a generic TIN): keep both under
                # a namespaced key so neither can shadow the other.
                out["%s:%s" % (cfg["country_code"], code)] = {
                    "pattern": ident.get("pattern"), "country": cfg["country_code"]}
                continue
            out[code] = {"pattern": ident.get("pattern"), "country": cfg["country_code"]}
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
    profile["data_status"] = _data_status(row)
    profile["identity_status"] = row["identity_status"] or "none"

    products = _rows(conn, """SELECT v.hs_chapter AS hs_chapter,
                                     COALESCE(h.label_vi, h.label, h.label_en) AS label,
                                     COALESCE(h.label_en, h.label) AS label_en,
                                     v.usd, v.share_pct
                              FROM v_hs_structure v
                              LEFT JOIN hs_chapters h ON h.chapter = v.hs_chapter
                              WHERE v.entity_id = ? ORDER BY v.usd DESC LIMIT 6""",
                     (row["entity_id"],))
    partners = _rows(conn, """SELECT v.country AS country_code,
                                     COALESCE(c.label_vi, c.label, v.country) AS label,
                                     COALESCE(c.label_en, c.label) AS label_en,
                                     v.usd, v.share_pct
                              FROM v_partner_mix v
                              LEFT JOIN countries c ON c.code = v.country
                              WHERE v.entity_id = ? ORDER BY v.usd DESC LIMIT 8""",
                     (row["entity_id"],))
    profile["products"] = products
    profile["partners"] = partners

    sources = []
    seen = set()
    for sid in [row["source_id"]] + [i["source_id"] for i in profile["identifiers"]]:
        if sid and sid not in seen:
            seen.add(sid)
            src = _source_trust(conn, sid)
            count = conn.execute("SELECT COUNT(*) FROM trade_records WHERE entity_id = ? AND source_id = ?",
                                 (row["entity_id"], sid)).fetchone()[0]
            sources.append({**src, "trade_records": count,
                            "used_for": "identity" if sid != row["source_id"] else "entity and trade records"})
    profile["sources"] = sources
    return profile


def shipments(conn, uid):
    """Bill-of-lading evidence for one entity: buyers, lanes and recent documents."""
    row = _entity_row(conn, uid)
    if not row:
        return None
    eid = row["entity_id"]
    buyers = _rows(conn, """
        SELECT COALESCE(b.name, bl.importer_id) AS name, b.city, b.state,
               COALESCE(b.country_code, 'US') AS country_code,
               COUNT(*) AS bl_count, ROUND(SUM(bl.amount_usd), 2) AS amount_usd,
               MIN(bl.declaration_date) AS first_date, MAX(bl.declaration_date) AS last_date
        FROM bl_records bl LEFT JOIN buyers b ON b.buyer_id = bl.importer_id
        WHERE bl.entity_id = ? GROUP BY b.name, b.city, b.state, b.country_code
        ORDER BY amount_usd DESC""", (eid,))
    lanes = _rows(conn, """
        SELECT COALESCE(l.name_en, bl.port_loading) AS from_name,
               COALESCE(d.name_en, bl.port_discharge) AS to_name,
               bl.port_loading, bl.port_discharge,
               COUNT(*) AS bl_count, ROUND(SUM(bl.amount_usd), 2) AS amount_usd
        FROM bl_records bl
        LEFT JOIN ports l ON l.code = bl.port_loading
        LEFT JOIN ports d ON d.code = bl.port_discharge
        WHERE bl.entity_id = ? GROUP BY bl.port_loading, bl.port_discharge
        ORDER BY amount_usd DESC""", (eid,))
    docs = _rows(conn, """
        SELECT bl_no, declaration_date, hs_code, product_desc, quantity, weight_kg,
               amount_usd, importer_id, port_loading, port_discharge, data_status
        FROM bl_records WHERE entity_id = ? ORDER BY declaration_date DESC LIMIT 40""", (eid,))
    total = sum(d["amount_usd"] or 0 for d in docs)
    missing = sum(1 for d in docs if not d["amount_usd"])
    return {
        "uid": uid,
        "count": len(docs),
        "buyers": buyers,
        "lanes": lanes,
        "documents": docs,
        "amount_usd": round(total, 2),
        "missing_amount_pct": round(100.0 * missing / len(docs), 1) if docs else 0.0,
        "data_status": docs[0]["data_status"] if docs else "no_data",
    }


def fx(conn, base, quote):
    rows = _rows(conn, """SELECT base_currency, quote_currency, rate, as_of, source, is_synthetic
                          FROM fx_rates WHERE base_currency = ? AND quote_currency = ?
                          ORDER BY as_of""", (base.upper(), quote.upper()))
    return {"base": base.upper(), "quote": quote.upper(), "rates": rows,
            "synthetic": all(r["is_synthetic"] for r in rows) if rows else True}
