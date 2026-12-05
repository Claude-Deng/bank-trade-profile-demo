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
             WHERE e.uid IS NOT NULL
               AND COALESCE(e.entity_type,'') <> 'counterparty' %s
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
                  SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
                  SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd,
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
            "AND country_code=?",
            (entity["uid"], kind, query.strip().upper(), entity["country_code"])).fetchone()
        if hit:
            source = _source_trust(conn, hit["source_id"])
            # an unconfirmed identifier is not an identity proof, whatever the source
            if hit["verification_status"] != "verified":
                return score, geo.match_type(score), evidence, explain_unverified(kind, query, entity, source)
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
            # a verified identifier outranks every name-based signal; a synthetic
            # one still outranks names but is not an identity proof. An identifier
            # from a source that is merely unverified proves nothing at all, so it
            # falls back to name evidence instead of getting an exact tier.
            if not trusted and not source["is_synthetic"]:
                return score, geo.match_type(score), evidence, explain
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


def explain_unverified(kind, query, entity, source):
    return {
        "reason": "identifier matched, but the identifier row is not verified",
        "identifier_verified": False,
        "source_verified": source["trust_level"] in TRUSTED_LEVELS,
        "is_synthetic": bool(source["is_synthetic"]),
        "query_type": "tax_id",
    }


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
                                 AND i.country_code = e.country_code""",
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


_LIST_SORTS = {
    "trade": "trade_usd DESC, e.entity_name",
    "name": "e.entity_name",
    "months": "months DESC, trade_usd DESC",
}


def list_entities(conn, q=None, country=None, industry=None, market=None, sort="trade", limit=25, offset=0):
    """Paged entity listing for the company directory (no scoring, exact filters)."""
    where, params = [], []
    if country:
        where.append("e.country_code = ?"); params.append(country.upper())
    if industry:
        where.append("e.industry = ?"); params.append(industry)
    if q:
        like = "%" + q.strip().lower() + "%"
        where.append("(lower(e.entity_name) LIKE ? OR lower(COALESCE(e.legal_name,'')) LIKE ? "
                     "OR lower(COALESCE(e.english_name,'')) LIKE ? OR lower(COALESCE(e.short_name,'')) LIKE ? "
                     "OR e.entity_id LIKE ? OR e.uid LIKE ?)")
        params.extend([like, like, like, like, "%" + q.strip() + "%", "%" + q.strip() + "%"])
    if market:
        where.append("e.entity_id IN (SELECT entity_id FROM trade_records "
                     "WHERE partner_country = ? AND lower(direction) IN ('e','export'))")
        params.append(market.upper())
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    order = _LIST_SORTS.get(sort, _LIST_SORTS["trade"])
    if market and sort == "trade":
        order = "market_usd DESC NULLS LAST, trade_usd DESC"

    cte = """
        WITH t AS (
            SELECT entity_id,
                   SUM(COALESCE(amount_usd, 0)) AS trade_usd,
                   SUM(CASE WHEN lower(direction) IN ('e','export') THEN COALESCE(amount_usd,0) ELSE 0 END) AS export_usd,
                   COUNT(DISTINCT month) AS months,
                   MIN(month) AS first_month,
                   MAX(month) AS last_month
              FROM trade_records
             GROUP BY entity_id
        )
    """
    total = conn.execute(f"{cte} SELECT COUNT(*) FROM entities e {clause}", params).fetchone()[0]
    rows = conn.execute(
        f"""{cte}
        SELECT e.uid, e.entity_id, e.entity_name, e.english_name, e.country_code, e.industry,
               COALESCE(i.label_en, e.industry) AS industry_en,
               e.province, e.data_status, e.identity_status,
               COALESCE(t.trade_usd, 0) AS trade_usd,
               COALESCE(t.export_usd, 0) AS export_usd,
               COALESCE(t.months, 0) AS months,
               t.first_month, t.last_month,
               (SELECT SUM(COALESCE(amount_usd,0)) FROM trade_records
                 WHERE entity_id = e.entity_id AND partner_country = ?
                   AND lower(direction) IN ('e','export')) AS market_usd
          FROM entities e
          LEFT JOIN t ON t.entity_id = e.entity_id
          LEFT JOIN industries i ON i.industry = e.industry
          {clause}
         ORDER BY {order}
         LIMIT ? OFFSET ?
        """,
        [str(market).upper() if market else ""] + params + [int(limit), int(offset)],
    ).fetchall()

    facets = {
        "industries": [
            {"industry": r[0], "label_en": r[1]}
            for r in conn.execute(
                "SELECT e.industry, MIN(COALESCE(i.label_en, e.industry)) AS label_en "
                "FROM entities e LEFT JOIN industries i ON i.industry = e.industry "
                "WHERE e.industry IS NOT NULL AND e.industry != '' "
                "GROUP BY e.industry ORDER BY e.industry")
        ],
        "countries": [dict(r) for r in conn.execute(
            "SELECT country_code AS code, COUNT(*) AS entities FROM entities GROUP BY country_code")],
    }
    items = []
    for r in rows:
        d = dict(r)
        d["data_status"] = d.get("data_status") or "synthetic"
        d["currency"] = "USD"
        items.append(d)
    return {"items": items, "total": total, "limit": int(limit), "offset": int(offset),
            "sort": sort, "facets": facets}


def entity(conn, uid):
    row = _entity_row(conn, uid)
    if not row:
        return None
    profile = _profile(conn, row)
    series = _rows(conn, """SELECT month,
                                   SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
                                   SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd,
                                   COUNT(*) AS records
                            FROM trade_records WHERE entity_id = ? GROUP BY month ORDER BY month""",
                   (row["entity_id"],))
    profile["monthly"] = series
    profile["data_status"] = _data_status(row)
    profile["identity_status"] = row["identity_status"] or "none"

    # product mix for the dominant side only, shares recomputed inside that universe
    cov = profile.get("coverage") or {}
    dom = ("export" if (cov.get("export_usd") or 0) >= (cov.get("import_usd") or 0) else "import")
    dom_sql = ("lower(direction) IN ('e','export')" if dom == "export"
               else "lower(direction) IN ('i','import')")
    products = _rows(conn, """SELECT t.hs_chapter AS hs_chapter,
                                     COALESCE(h.label_vi, h.label, h.label_en) AS label,
                                     COALESCE(h.label_en, h.label) AS label_en,
                                     SUM(t.amount_usd) AS usd,
                                     ROUND(100.0 * SUM(t.amount_usd) /
                                           (SELECT SUM(x.amount_usd) FROM trade_records x
                                              WHERE x.entity_id = t.entity_id
                                                AND x.transit_flag = 0 AND x.amount_usd > 0
                                                AND %s), 1) AS share_pct
                              FROM trade_records t
                              LEFT JOIN hs_chapters h ON h.chapter = t.hs_chapter
                              WHERE t.entity_id = ? AND t.transit_flag = 0
                                AND t.amount_usd > 0 AND t.hs_chapter <> ''
                                AND %s
                              GROUP BY t.hs_chapter ORDER BY usd DESC LIMIT 6""" % (dom_sql, dom_sql),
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



# ---------------------------------------------------------------------------
# GTI Demo 1.0 — dashboard, network, deterministic intelligence report
# ---------------------------------------------------------------------------

_DASH_CACHE = {}


def _label(conn, table, key, code):
    """Reference labels in the three product languages (zh=label, en, vi)."""
    row = conn.execute(
        "SELECT * FROM %s WHERE %s = ?" % (table, key), (code,)).fetchone()
    if row is None:
        return {"label": code, "label_en": code, "label_vi": code}
    base = row["label"] or code
    return {"label": base,
            "label_en": row["label_en"] or base,
            "label_vi": row["label_vi"] or base}


def dashboard(conn, country="VN"):
    """Landing page. Vietnam-first by default; `country=None` gives the global view."""
    key = country or "*"
    if _DASH_CACHE.get(key):
        return _DASH_CACHE[key]

    scope = "" if not country else " AND country_code = ?"
    args = () if not country else (country,)

    def one(sql, extra=()):
        row = conn.execute(sql, tuple(extra) + args).fetchone()
        return row[0] if row else 0

    totals = {
        "entities": one("SELECT COUNT(*) FROM entities WHERE 1=1" + ("" if not country else " AND country_code = ?")),
        "entities_with_trade": one("SELECT COUNT(DISTINCT entity_id) FROM trade_records WHERE 1=1" + scope),
        "entities_with_bl": one("SELECT COUNT(DISTINCT entity_id) FROM bl_records WHERE 1=1" + scope.replace("country_code", "origin_country")),
        "trade_records": one("SELECT COUNT(*) FROM trade_records WHERE 1=1" + scope),
        "bl_records": one("SELECT COUNT(*) FROM bl_records WHERE 1=1" + scope.replace("country_code", "origin_country")),
        "buyers": one("SELECT COUNT(DISTINCT importer_id) FROM bl_records WHERE 1=1" + scope.replace("country_code", "origin_country")),
        "partner_countries": one("SELECT COUNT(DISTINCT partner_country) FROM trade_records "
                                 "WHERE partner_country <> ''" + scope),
        "relationships": one("SELECT COUNT(*) FROM (SELECT DISTINCT entity_id, partner_country "
                             "FROM trade_records WHERE partner_country <> ''" + scope + ")"),
        "value_usd": one("SELECT ROUND(SUM(amount_usd), 2) FROM trade_records "
                         "WHERE transit_flag = 0 AND amount_usd > 0" + scope),
        "months": one("SELECT COUNT(DISTINCT month) FROM trade_records WHERE 1=1" + scope),
        "first_month": one("SELECT MIN(month) FROM trade_records WHERE 1=1" + scope),
        "last_month": one("SELECT MAX(month) FROM trade_records WHERE 1=1" + scope),
    }
    totals["countries"] = one("SELECT COUNT(DISTINCT country_code) FROM entities") if not country else 1

    global_totals = {
        "entities": conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0],
        "trade_records": conn.execute("SELECT COUNT(*) FROM trade_records").fetchone()[0],
        "value_usd": round(conn.execute("SELECT SUM(amount_usd) FROM trade_records "
                                        "WHERE transit_flag = 0 AND amount_usd > 0").fetchone()[0] or 0, 2),
        "countries": conn.execute("SELECT COUNT(DISTINCT country_code) FROM entities").fetchone()[0],
    }

    by_country = []
    total_value = totals["value_usd"] or 1
    for row in conn.execute("""
            SELECT partner_country AS code, SUM(amount_usd) AS usd, COUNT(*) AS records,
                   COUNT(DISTINCT entity_id) AS entities
            FROM trade_records
            WHERE transit_flag = 0 AND amount_usd > 0 AND partner_country <> ''""" + scope + """
            GROUP BY partner_country ORDER BY usd DESC LIMIT 12""", args):
        lab = _label(conn, "countries", "code", row["code"])
        by_country.append({"code": row["code"], "usd": round(row["usd"], 2),
                           "records": row["records"], "entities": row["entities"],
                           "share_pct": round(100.0 * row["usd"] / total_value, 1),
                           "label": lab["label"], "label_en": lab["label_en"], "label_vi": lab["label_vi"]})

    chapters = []
    # the mix is shown for the side that dominates the period, so a chapter never
    # mixes exports and imports in one bar
    exp_usd = one("SELECT ROUND(SUM(amount_usd), 2) FROM trade_records "
                  "WHERE transit_flag = 0 AND amount_usd > 0 "
                  "AND lower(direction) IN ('e','export')" + scope)
    imp_usd = one("SELECT ROUND(SUM(amount_usd), 2) FROM trade_records "
                  "WHERE transit_flag = 0 AND amount_usd > 0 "
                  "AND lower(direction) IN ('i','import')" + scope)
    dom_export = (exp_usd or 0) >= (imp_usd or 0)
    dir_filter = (" AND lower(direction) IN ('e','export')" if dom_export
                  else " AND lower(direction) IN ('i','import')")
    chapters_total = conn.execute(
        "SELECT SUM(amount_usd) FROM trade_records WHERE transit_flag = 0 "
        "AND amount_usd > 0 AND hs_chapter <> ''" + scope + dir_filter, args).fetchone()[0]
    for row in conn.execute("""
            SELECT hs_chapter AS code, SUM(amount_usd) AS usd, COUNT(*) AS records
            FROM trade_records
            WHERE transit_flag = 0 AND amount_usd > 0 AND hs_chapter <> ''""" + scope + dir_filter + """
            GROUP BY hs_chapter ORDER BY usd DESC LIMIT 8""", args):
        lab = _label(conn, "hs_chapters", "chapter", row["code"])
        chapters.append({"code": row["code"], "usd": round(row["usd"], 2),
                         "records": row["records"],
                         "share_pct": round(100.0 * row["usd"] / (chapters_total or 1), 1),
                         "label": lab["label"], "label_en": lab["label_en"], "label_vi": lab["label_vi"]})

    monthly = [{"month": r["month"], "export": round(r["export"] or 0, 2),
                "import": round(r["import"] or 0, 2)}
               for r in conn.execute("""
            SELECT month,
                   SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export,
                   SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import
            FROM trade_records WHERE transit_flag = 0 AND amount_usd > 0""" + scope + """
            GROUP BY month ORDER BY month""", args)]

    # Featured: the eight core stories first, then the largest remaining companies.
    featured = []
    seen = set()
    for sql in (
        """SELECT e.uid, e.entity_id, e.legal_name AS name, e.english_name, e.country_code, e.province,
                  e.industry, e.data_status,
                  COALESCE(SUM(t.amount_usd), 0) AS usd, COUNT(t.record_id) AS records,
                  COUNT(DISTINCT t.partner_country) AS partners
           FROM entities e LEFT JOIN trade_records t ON t.entity_id = e.entity_id
           WHERE e.entity_id LIKE 'CORE%' GROUP BY e.uid ORDER BY e.entity_id LIMIT 8""",
        """SELECT e.uid, e.entity_id, e.legal_name AS name, e.english_name, e.country_code, e.province,
                  e.industry, e.data_status,
                  SUM(t.amount_usd) AS usd, COUNT(*) AS records,
                  COUNT(DISTINCT t.partner_country) AS partners
           FROM trade_records t JOIN entities e ON e.entity_id = t.entity_id
           WHERE t.transit_flag = 0 AND t.amount_usd > 0 AND e.entity_id NOT LIKE 'CORE%'
           """ + ("" if not country else "AND e.country_code = ?") + """
           GROUP BY e.uid ORDER BY usd DESC LIMIT 4""",
    ):
        cur = conn.execute(sql, args if "e.entity_id NOT LIKE" in sql else ())
        for row in cur:
            if row["uid"] in seen:
                continue
            seen.add(row["uid"])
            featured.append({"uid": row["uid"], "entity_id": row["entity_id"], "name": row["name"],
                             "english_name": row["english_name"], "country_code": row["country_code"],
                             "province": row["province"], "industry": row["industry"],
                             "data_status": row["data_status"], "usd": round(row["usd"] or 0, 2),
                             "records": row["records"], "partners": row["partners"]})
        if len(featured) >= 8:
            break

    top = by_country[0] if by_country else None
    insights = []
    if top:
        insights.append({"key": "top_partner", "code": top["code"], "share": top["share_pct"],
                         "label": top["label"], "label_en": top["label_en"]})
    insights.append({"key": "coverage", "value": totals["entities_with_trade"],
                     "total": totals["entities"]})
    insights.append({"key": "records", "value": totals["trade_records"],
                     "bl": totals["bl_records"]})
    if chapters:
        insights.append({"key": "top_chapter", "code": chapters[0]["code"],
                         "share": chapters[0]["share_pct"], "label": chapters[0]["label"],
                         "label_en": chapters[0]["label_en"]})

    value = {"scope": country or "GLOBAL", "totals": totals, "global_totals": global_totals,
             "by_country": by_country, "chapters": chapters, "monthly": monthly,
             "featured": featured, "insights": insights,
             "tiers": _tier_counts(conn), "data_status": "synthetic"}
    _DASH_CACHE[key] = value
    return value


def _tier_counts(conn):
    out = {}
    for row in conn.execute("SELECT identity_status, COUNT(*) AS n FROM entities GROUP BY 1"):
        out[row["identity_status"] or "none"] = row["n"]
    return out


def _network_edges(partners, suppliers, buyers):
    """One flat edge list so the UI can draw and explain every line the same way.

    Every edge carries its own direction and evidence type: a country line is an
    aggregate of customs rows, a buyer line is a bill of lading, a supplier line is
    an import-side customs row. `aggregate` marks the lines that are statistics
    rather than a transaction with a named company.
    """
    edges = []
    for p_ in partners:
        direction = p_["direction"]
        edges.append({
            "id": "c:" + p_["code"], "kind": "country", "code": p_["code"],
            "source": "center", "target": "c:" + p_["code"], "direction": direction,
            "label": p_["label"], "label_en": p_["label_en"], "label_vi": p_.get("label_vi"),
            "usd": p_["usd"], "export_usd": p_["export_usd"], "import_usd": p_["import_usd"],
            "records": p_["records"], "first": p_["first"], "last": p_["last"],
            "evidence": "customs_aggregate", "aggregate": True,
        })
    for sp in suppliers:
        edges.append({
            "id": "s:" + sp["uid"], "kind": "supplier", "code": sp["code"],
            "uid": sp["uid"], "name": sp["name"], "source": "s:" + sp["uid"], "target": "center",
            "direction": "import", "label": sp["name"], "label_en": sp["name"],
            "usd": sp["usd"], "records": sp["records"], "first": sp["first"], "last": sp["last"],
            "evidence": "customs_import", "aggregate": False,
        })
    for b in buyers:
        edges.append({
            "id": "b:" + b["buyer_id"], "kind": "buyer", "code": b["country_code"],
            "uid": b["buyer_id"], "name": b["name"], "source": "center", "target": "b:" + b["buyer_id"],
            "direction": "export", "label": b["name"], "label_en": b["name"],
            "usd": b["usd"], "records": b["bls"], "first": b["first"], "last": b["last"],
            "evidence": "bill_of_lading", "aggregate": False,
        })
    return edges


def network(conn, entity_uid, limit=40):
    """Observed trade relationships: partner countries, named buyers, named suppliers.

    A country node is a national aggregate; a buyer or supplier node exists only when
    a specific counterparty is named in the records. Unnamed import flow is therefore
    kept in the country aggregate and never turned into a mesh node.
    """
    ent = conn.execute("SELECT * FROM entities WHERE uid = ?", (entity_uid,)).fetchone()
    if ent is None:
        return None

    partners = []
    for row in conn.execute("""
            SELECT partner_country AS code,
                   SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd,
                   SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd,
                   SUM(amount_usd) AS usd, COUNT(*) AS records,
                   MIN(month) AS first, MAX(month) AS last
            FROM trade_records
            WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0 AND partner_country <> ''
            GROUP BY partner_country ORDER BY usd DESC LIMIT ?""",
                       (ent["entity_id"], limit)):
        lab = _label(conn, "countries", "code", row["code"])
        partners.append({"code": row["code"], "label": lab["label"], "label_en": lab["label_en"],
                         "label_vi": lab["label_vi"],
                         "usd": round(row["usd"], 2), "export_usd": round(row["export_usd"], 2),
                         "import_usd": round(row["import_usd"], 2), "records": row["records"],
                         "first": row["first"], "last": row["last"],
                         "direction": ("both" if row["export_usd"] and row["import_usd"]
                                       else ("export" if row["export_usd"] else "import"))})

    suppliers = []
    for row in conn.execute("""
            SELECT t.partner_entity_uid AS uid, t.partner_country AS code,
                   SUM(t.amount_usd) AS usd, COUNT(*) AS records,
                   MIN(t.month) AS first, MAX(t.month) AS last
            FROM trade_records t
            WHERE t.entity_id = ? AND t.transit_flag = 0 AND t.amount_usd > 0
              AND lower(t.direction) IN ('i','import')
              AND t.partner_entity_uid IS NOT NULL AND t.partner_entity_uid <> ''
            GROUP BY t.partner_entity_uid, t.partner_country
            ORDER BY usd DESC LIMIT ?""", (ent["entity_id"], limit)):
        lab = _label(conn, "countries", "code", row["code"])
        e = conn.execute("SELECT legal_name, english_name, native_name FROM entities WHERE uid = ?",
                         (row["uid"],)).fetchone()
        name = (e["english_name"] or e["legal_name"] or e["native_name"]) if e else None
        if not name:
            continue
        suppliers.append({"uid": row["uid"], "name": name, "code": row["code"],
                          "country_name": lab["label"], "country_name_en": lab["label_en"],
                          "label": name, "label_en": name, "label_vi": name,
                          "usd": round(row["usd"], 2), "records": row["records"],
                          "first": row["first"], "last": row["last"],
                          "direction": "import", "evidence": "customs_import", "aggregate": False})

    buyers = []
    for row in conn.execute("""
            SELECT b.buyer_id, b.name, b.city, b.state, b.country, b.country_code,
                   SUM(r.amount_usd) AS usd, COUNT(*) AS bls,
                   MIN(r.declaration_date) AS first, MAX(r.declaration_date) AS last
            FROM bl_records r JOIN buyers b ON b.buyer_id = r.importer_id
            WHERE r.entity_id = ?
            GROUP BY b.buyer_id ORDER BY usd DESC LIMIT ?""",
                       (ent["entity_id"], limit)):
        lab = _label(conn, "countries", "code", row["country_code"])
        buyers.append({"buyer_id": row["buyer_id"], "name": row["name"], "city": row["city"],
                       "state": row["state"], "country": row["country"],
                       "country_code": row["country_code"],
                       "country_name": lab["label"], "country_name_en": lab["label_en"],
                       "usd": round(row["usd"] or 0, 2), "bls": row["bls"],
                       "first": (row["first"] or "")[:7], "last": (row["last"] or "")[:7],
                       "direction": "export", "evidence": "bill_of_lading", "aggregate": False})

    agg = conn.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN lower(direction) IN ('e','export') THEN amount_usd ELSE 0 END), 0) AS export_usd,
               COALESCE(SUM(CASE WHEN lower(direction) IN ('i','import') THEN amount_usd ELSE 0 END), 0) AS import_usd,
               COUNT(DISTINCT month) AS months,
               MIN(month) AS first_month, MAX(month) AS last_month
          FROM trade_records WHERE entity_id = ?
        """, (ent["entity_id"],)).fetchone()
    edges = _network_edges(partners, suppliers, buyers)
    return {
        "center": {"uid": ent["uid"], "name": ent["legal_name"] or ent["name"],
                   "english_name": ent["english_name"], "country_code": ent["country_code"],
                   "province": ent["province"], "industry": ent["industry"],
                   "data_status": ent["data_status"],
                   "total_usd": round(float(agg["export_usd"]) + float(agg["import_usd"]), 2),
                   "export_usd": round(float(agg["export_usd"]), 2),
                   "import_usd": round(float(agg["import_usd"]), 2),
                   "months": int(agg["months"] or 0),
                   "first_month": agg["first_month"], "last_month": agg["last_month"]},
        "partners": partners, "suppliers": suppliers, "buyers": buyers,
        "edges": edges,
        "summary": {"countries": len(partners), "suppliers": len(suppliers),
                    "buyers": len(buyers),
                    "named_links": len(suppliers) + len(buyers)},
        "note": "country lines are customs aggregates; buyer lines are bills of lading; "
                "supplier lines are import-side customs rows. No node is invented "
                "without a named counterparty.",
    }


def report(conn, entity_uid):
    """A deterministic intelligence report: facts, findings, hypotheses, gaps."""
    ent = conn.execute(
        "SELECT * FROM entities WHERE uid = ?", (entity_uid,)).fetchone()
    if ent is None:
        return None
    prof = entity(conn, entity_uid)
    net = network(conn, entity_uid)
    rows = conn.execute("""
        SELECT month, SUM(amount_usd) AS usd FROM trade_records
        WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0
        GROUP BY month ORDER BY month""", (ent["entity_id"],)).fetchall()
    values = [r["usd"] for r in rows]
    months = len(values)
    total = sum(values)
    first, last = (rows[0]["month"], rows[-1]["month"]) if rows else (None, None)
    yoy = None
    by_month = {r["month"]: r["usd"] for r in rows}
    if last:
        def ytd(year, upto):
            return sum(v for m, v in by_month.items()
                       if m[:4] == str(year) and m[5:] <= upto)
        y = int(last[:4])
        cur, prev = ytd(y, last[5:]), ytd(y - 1, last[5:])
        if prev > 0:
            yoy = round(100.0 * (cur - prev) / prev, 1)

    facts = [
        {"k": "identity", "value": prof["identity_status"]},
        {"k": "data", "value": prof["data_status"]},
        {"k": "months", "value": (prof.get("coverage") or {}).get("months_with_data", months)},
        {"k": "period", "value": [first, last]},
        {"k": "total_usd", "value": round(total, 2)},
    ]
    findings = []
    if months:
        findings.append({"k": "avg_month", "value": round(total / months, 2)})
        findings.append({"k": "peak_month",
                         "value": rows[values.index(max(values))]["month"],
                         "usd": round(max(values), 2)})
        if yoy is not None:
            findings.append({"k": "yoy", "value": yoy})
    partners = net["partners"][:5]
    if partners:
        top = partners[0]
        findings.append({"k": "top_partner", "value": top["label_en"] or top["label"],
                         "share": round(100.0 * top["usd"] / total, 1) if total else 0})
        findings.append({"k": "partner_count", "value": len(net["partners"])})
    products = prof.get("products") or []
    if products:
        findings.append({"k": "top_product", "value": products[0]["label_en"] or products[0]["label"],
                         "share": products[0]["share_pct"]})

    hypotheses = []
    if len(values) >= 6:
        recent = values[-3:]
        base = values[-6:-3]
        if base and sum(base):
            trend = 100.0 * (sum(recent) - sum(base)) / sum(base)
            hypotheses.append({"k": "trend", "value": round(trend, 1)})
    if partners and total:
        share = 100.0 * partners[0]["usd"] / total
        if share >= 30:
            hypotheses.append({"k": "concentration", "value": round(share, 1),
                               "country": partners[0]["label_en"] or partners[0]["label"]})
    if net["buyers"]:
        top_buyer = net["buyers"][0]
        buyer_total = sum(b["usd"] for b in net["buyers"]) or 1
        hypotheses.append({"k": "buyer_share", "value": round(100.0 * top_buyer["usd"] / buyer_total, 1),
                           "name": top_buyer["name"]})

    gaps = []
    if not months:
        gaps.append({"k": "no_trade"})
    if months and months < 12:
        gaps.append({"k": "short_history", "value": months})
    if not net["buyers"]:
        gaps.append({"k": "no_bl"})
    gaps.append({"k": "synthetic"})
    if prof["identity_status"] != "verified":
        gaps.append({"k": "identity_unverified"})

    recommendations = []
    if partners:
        recommendations.append({"k": "expand", "country": partners[0]["label_en"] or partners[0]["label"]})
    if len(net["partners"]) >= 5:
        recommendations.append({"k": "diversify"})
    if not net["buyers"]:
        recommendations.append({"k": "evidence"})
    recommendations.append({"k": "verify"})

    return {"uid": ent["uid"], "name": prof["legal_name"] or prof["name"],
            "english_name": prof.get("english_name"),
            "country_code": ent["country_code"], "industry": ent["industry"],
            "province": ent["province"],
            "identity_status": prof["identity_status"], "data_status": prof["data_status"],
            "period": [first, last], "facts": facts, "findings": findings,
            "hypotheses": hypotheses, "recommendations": recommendations, "gaps": gaps,
            "products": products[:4], "partners": partners,
            "sources": prof.get("sources") or []}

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
