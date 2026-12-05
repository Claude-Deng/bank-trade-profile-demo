"""The single intelligence pipeline (4.8-B.1).

One window, one set of metrics, one scoring path.  `build()` returns every
number the product shows, with the scope of each metric made explicit.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from gti import relations
from gti.engines import AdvisorTask, Context, Profile, SCHEMA_VERSION, to_dict
from gti.engines import advisor as advisor_mod
from gti.engines import risk_signals
from gti.engines import buyers as buyers_mod
from gti.engines import metrics
from gti.engines import rules as rules_mod
from gti.engines import scoring
from gti.engines import suppliers as suppliers_mod
from gti.engines import windows

ENGINE_VERSION = "gti-4.8b.1"


def _rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def _one(conn, sql, params=()):
    r = conn.execute(sql, params).fetchone()
    return r[0] if r else None


def _entity(conn, uid: str) -> Optional[Dict[str, Any]]:
    return next(iter(_rows(
        conn,
        "SELECT entity_id, uid, entity_name, country_code, industry FROM entities "
        "WHERE uid=? OR entity_id=?",
        (uid, uid),
    )), None)


def _company_products(conn, entity_id: str):
    return metrics.company_products(conn, entity_id)


def _origin_stats(conn, market: str, hs6s, start: str, end: str):
    if not hs6s:
        return {"origin_count": None, "top_origin_share_pct": None, "top_origin": None}
    rows = _rows(
        conn,
        "SELECT origin_country, SUM(import_value_usd) AS usd FROM market_import_stats "
        "WHERE scenario_id='gti-4.8' AND market_country=? AND period BETWEEN ? AND ? "
        "AND hs6 IN (%s) GROUP BY origin_country ORDER BY usd DESC" % ",".join("?" * len(hs6s)),
        tuple([market, start, end] + list(hs6s)),
    )
    total = sum(float(r["usd"] or 0) for r in rows)
    if total <= 0:
        return {"origin_count": len(rows), "top_origin_share_pct": None, "top_origin": None}
    return {
        "origin_count": len(rows),
        "top_origin": rows[0]["origin_country"],
        "top_origin_share_pct": round(float(rows[0]["usd"] or 0) / total * 100, 2),
    }


def _overlap(conn, entity_id: str, market: str, hs6s, start: str, end: str) -> Optional[float]:
    if not hs6s:
        return None
    rows = _rows(
        conn,
        "SELECT hs6, SUM(import_value_usd) AS usd FROM market_import_stats "
        "WHERE scenario_id='gti-4.8' AND market_country=? AND period BETWEEN ? AND ? "
        "AND hs6 IN (%s) GROUP BY hs6" % ",".join("?" * len(hs6s)),
        tuple([market, start, end] + list(hs6s)),
    )
    if not rows:
        return 0.0
    covered = {r["hs6"] for r in rows if float(r["usd"] or 0) > 0}
    return round(len(covered) / float(len(hs6s)), 3)


def _profile(conn, entity_id: str, window, rel) -> Profile:
    s, e = window.start_month, window.end_month
    agg = _rows(
        conn,
        "SELECT SUM(CASE WHEN lower(COALESCE(direction,'')) IN ('e','export') THEN amount_usd ELSE 0 END) AS exp, "
        "SUM(CASE WHEN lower(COALESCE(direction,'')) IN ('i','import') THEN amount_usd ELSE 0 END) AS imp, "
        "SUM(amount_usd) AS total, COUNT(*) AS records, "
        "COUNT(DISTINCT CASE WHEN lower(COALESCE(direction,'')) IN ('e','export') THEN partner_country END) AS markets "
        "FROM trade_records WHERE entity_id=? AND month BETWEEN ? AND ? "
        "AND amount_usd>0 AND COALESCE(transit_flag,0)=0",
        (entity_id, s, e),
    )
    agg = agg[0] if agg else {}
    first = _one(conn, "SELECT MIN(month) FROM trade_records WHERE entity_id=? AND month IS NOT NULL", (entity_id,))
    prov = rel.get("provenance") or {}
    return Profile(
        export_usd=round(float(agg.get("exp") or 0), 2),
        import_usd=round(float(agg.get("imp") or 0), 2),
        total_usd=round(float(agg.get("total") or 0), 2),
        records=int(agg.get("records") or 0),
        markets=int(agg.get("markets") or 0),
        buyers=len(rel.get("buyers") or []),
        suppliers=len(rel.get("suppliers") or []),
        products=len(rel.get("chapters") or []),
        first_month=first,
        last_month=e,
        hs_synthetic_share_pct=round(float(prov.get("hs_synthetic_share_pct") or 0), 1),
        data_status="synthetic",
    )


def build(conn, uid: str, months: int = 18, country: Optional[str] = None) -> Optional[Dict[str, Any]]:
    ent = _entity(conn, uid)
    if not ent:
        return None
    country = (country or ent["country_code"] or "VN").upper()
    window = windows.resolve(conn, ent["entity_id"], country, months)
    rel = relations.for_entity(conn, ent["uid"]) or {}
    profile = _profile(conn, ent["entity_id"], window, rel)
    products = _company_products(conn, ent["entity_id"])
    hs6s = [p["hs6"] for p in products]

    suppliers = suppliers_mod.concentration(conn, ent["entity_id"], window.start_month, window.end_month)
    suppliers_alt = suppliers_mod.alternatives(
        conn, ent["entity_id"], country, hs6s, window.start_month, window.end_month,
        {s["supplier_uid"] for s in suppliers.get("suppliers") or []},
    )
    suppliers["alternatives"] = suppliers_alt

    existing = buyers_mod.company_buyers(conn, ent["entity_id"], window.start_month, window.end_month)
    existing_ids = {b["buyer_id"] for b in existing}
    markets_all = sorted({m.get("code") or m.get("market") for m in rel.get("markets") or []})
    potential = buyers_mod.market_candidates(
        conn, ent["entity_id"], hs6s, markets_all, window.start_month, window.end_month, existing_ids
    )
    buyer_conc = buyers_mod.concentration(conn, ent["entity_id"], window.start_month, window.end_month, profile.export_usd)

    active_months = int(_one(
        conn,
        "SELECT COUNT(DISTINCT month) FROM trade_records WHERE entity_id=? AND month BETWEEN ? AND ? "
        "AND amount_usd>0 AND COALESCE(transit_flag,0)=0",
        (ent["entity_id"], window.start_month, window.end_month),
    ) or 0)
    dim_readiness = scoring.readiness_score(active_months, window.months, profile.markets, profile.records)

    market_rows: List[Dict[str, Any]] = []
    for market in markets_all:
        demand = metrics.market_import(conn, market, window.start_month, window.end_month, hs6s=hs6s)
        origin_usd = metrics.country_origin(conn, market, country, window.start_month, window.end_month, hs6s=hs6s)
        origin_share = metrics.country_origin_share(conn, market, country, window.start_month, window.end_month, hs6s=hs6s)
        company_usd = metrics.company_export_to(conn, ent["entity_id"], market, window.start_month, window.end_month)
        share = metrics.company_market_share(conn, ent["entity_id"], market, window.start_month, window.end_month, hs6s)
        growth = metrics.market_growth(conn, market, hs6s, window.end_month)
        peer = metrics.peer_stats(conn, ent["entity_id"], country, hs6s, market, window.start_month, window.end_month)
        origins = _origin_stats(conn, market, hs6s, window.start_month, window.end_month)
        overlap = _overlap(conn, ent["entity_id"], market, hs6s, window.start_month, window.end_month)
        here_potential = [b for b in potential if b["market"] == market]
        here_existing = [b for b in existing if b["market"] == market]

        dims = {
            "demand": scoring.log_scale(demand),
            "growth": scoring.growth_score((growth.get("growth_pct") or 0) / 100.0) if growth.get("growth_pct") is not None else None,
            "peer": scoring.peer_score(peer["peer_count"], peer["peer_export_usd"], peer.get("peer_product_coverage_pct")),
            "product": scoring.product_score(overlap, "hs6"),
            "buyer": scoring.buyer_score(sum(b["purchase_usd"] for b in here_existing),
                                         len({b["buyer_id"] for b in here_existing}),
                                         len(here_potential), company_usd),
            "readiness": dim_readiness,
            "competition": scoring.competition_score(origins.get("origin_count"), origins.get("top_origin_share_pct"),
                                                     peer["peer_count"]),
        }
        row = {
            "market": market,
            "company_export_usd": company_usd,
            "share_pct": round(company_usd / profile.export_usd * 100, 1) if profile.export_usd else 0.0,
            "demand_usd": demand,
            "origin_usd": origin_usd,
            "country_origin_share": origin_share,
            "company_market_share": share,
            "growth": growth,
            "peer": peer,
            "product_overlap_ratio": overlap,
            "existing_buyer_count": len({b["buyer_id"] for b in here_existing}),
            "potential_buyer_count": len(here_potential),
            "origins": origins,
            "dimensions": {k: (None if v is None else round(v, 1)) for k, v in dims.items()},
        }
        for key, value in dims.items():
            row["_dim_" + key] = value
        # A2 — buyer evidence must carry its type and its sample base.
        existing_ids_row = {b["buyer_id"] for b in here_existing}
        cutoff = windows.shift(window.end_month, -6)
        departed = [b for b in here_existing
                    if b.get("market") == row["market"]
                    and b.get("last_month") and b["last_month"] <= cutoff]
        sample_buyers = []
        if row.get("_hs6"):
            sample_buyers = buyers_mod.market_candidates(
                conn, ent["entity_id"], [row["_hs6"]], [row["market"]],
                window.start_month, window.end_month, existing_ids_row)
        row["buyer_evidence"] = {
            "observed_customers": len(existing_ids_row),
            "market_sample_buyers": len({b["buyer_id"] for b in sample_buyers}),
            "departed_customers": len(departed),
            "evidence_type": "observed_customer" if existing_ids_row else (
                "market_sample" if sample_buyers else "none"),
            "sample_based": True,
        }
        row["_departed_customers"] = len(departed)
        row["_buyer_evidence_type"] = row["buyer_evidence"]["evidence_type"]
        row["_dim_buyer"] = row["_dim_buyer"]
        market_rows.append(row)

    facts = {
        "ctx": {"entity_id": ent["entity_id"], "uid": ent["uid"], "country": country},
        "window": window.to_dict(),
        "profile": to_dict(profile),
        "markets": market_rows,
        "buyers": {"existing": existing, "potential": potential, "concentration": buyer_conc},
        "suppliers": {"concentration": suppliers, "alternatives": suppliers_alt},
        "gaps": [],
        "_dim_readiness": dim_readiness,
        "_product_strength": scoring.log_scale(sum(p["hs6"] for p in []), 1) if False else None,
        "_gap_hs6": None,
    }

    raw_opps = rules_mod.evaluate(facts)

    opps: List[Dict[str, Any]] = []
    for o in raw_opps:
        dims = o.pop("dims")
        score, coverage, used, missing = scoring.combine(dims)
        hs_prov = (rel.get("provenance") or {}).get("hs") or "unknown"
        completeness = min(1.0, sum(1 for k, v in used.items() if v is not None) / float(len(used) or 1))
        temporal = min(1.0, (window.sources["company_trade"]["coverage_ratio"] or 0))
        cross = 0.0
        if (window.sources["market_demand"]["available"]):
            cross += 0.5
        if existing:
            cross += 0.3
        if suppliers.get("identified_supplier_count"):
            cross += 0.2
        directness = 0.85 if o["type"] in ("market_expansion", "underpenetrated_market",
                                            "buyer_acquisition", "buyer_diversification",
                                            "buyer_replacement", "buyer_concentration_risk") else 0.55
        conf, components = scoring.confidence(
            completeness, None, hs_prov, None,
            evidence_directness=directness, temporal_coverage=temporal, cross_source=cross,
        )
        o.update({
            "score": score,
            "score_coverage": coverage,
            "dimensions": used,
            "missing_dimensions": missing,
            "confidence": conf,
            "confidence_components": components,
            "band": scoring.band(conf),
        })
        opps.append(o)

    seen = {}
    for o in opps:
        key = (o["type"], o.get("market"), o.get("hs6"))
        if key not in seen or o["score"] > seen[key]["score"]:
            seen[key] = o
    ordered = sorted(seen.values(), key=lambda o: (-o["confidence"], -o["score"]))[:20]

    gaps = []
    if (rel.get("provenance") or {}).get("hs") != "source_verified":
        gaps.append("hs_classification")
    if not window.sources["market_demand"]["available"]:
        gaps.append("demand_data")
    if not existing:
        gaps.append("buyer_evidence")
    if not suppliers.get("identified_supplier_count"):
        gaps.append("supplier_identity")
    if (buyer_conc.get("coverage_ratio") or 0) < 0.5 and buyer_conc.get("buyer_count"):
        gaps.append("partial_buyer_coverage")

    result: Dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "schema_version": SCHEMA_VERSION,
        "engine": ENGINE_VERSION,
        "engine_version": ENGINE_VERSION,
        "context": to_dict(Context(
            entity_id=ent["entity_id"], uid=ent["uid"], name=ent["entity_name"],
            country_code=country, industry=ent.get("industry") or "",
            months=months, start_month=window.start_month, end_month=window.end_month,
            reporting_country=country,
        )),
        "company": {"uid": ent["uid"], "entity_id": ent["entity_id"], "name": ent["entity_name"],
                    "country_code": country, "industry": ent.get("industry") or ""},
        "window": window.to_dict(),
        "profile": to_dict(profile),
        "lifetime": {
            "export_usd": round(float((rel.get("coverage") or {}).get("export_usd") or 0), 2),
            "import_usd": round(float((rel.get("coverage") or {}).get("import_usd") or 0), 2),
            "total_usd": round(float((rel.get("coverage") or {}).get("total_usd") or 0), 2),
        },
        "products": products,
        "markets": sorted(market_rows, key=lambda m: (-m["company_export_usd"], -(m["demand_usd"] or 0))),
        "peers": {
            "levels": {"exact_product": "unavailable", "hs6": "available", "hs4": "available",
                       "hs2": "available", "industry": "available"},
            "note": "peers are same reporting-country companies sharing HS6 in the window",
        },
        "buyers": {
            "existing": existing[:50],
            "potential": potential[:50],
            "concentration": buyer_conc,
            "relationship_rules": {
                "observed_company_buyer": "purchase record names this company as supplier",
                "market_buyer_candidate": "market sample only, relationship not established",
            },
        },
        "suppliers": {
            "concentration": suppliers,
            "alternatives": suppliers_alt,
            "rules": {"named": "partner_entity_uid on an import record", "unknown": "import without a named counterparty"},
        },
        "risk_signals": risk_signals.build(
            conn, ent["entity_id"],
            [{"market": m["market"], "export_usd": m["company_export_usd"]} for m in market_rows],
            departed=sum((m.get("buyer_evidence") or {}).get("departed_customers", 0) for m in market_rows)),
        "opportunities": ordered,
        "gaps": gaps,
        "provenance": {"hs": (rel.get("provenance") or {}).get("hs") or "unknown",
                       "demand": "synthetic_generated",
                       "buyers": "synthetic_generated",
                       "suppliers": "synthetic_generated"},
        "counts": {"markets": len(market_rows), "opportunities": len(ordered),
                   "existing_buyers": len(existing), "potential_buyers": len(potential),
                   "named_suppliers": suppliers.get("identified_supplier_count", 0)},
    }
    result["advisor"] = advisor_mod.build(result)
    return result
