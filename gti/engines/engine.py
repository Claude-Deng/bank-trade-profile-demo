"""The single intelligence pipeline (GTI 4.8-B).

`build()` is the only place that turns raw rows into product numbers.  Every
surface (API, advisor, front-end) reads this object so the same company cannot
show two different totals.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from gti import relations
from gti.engines import (
    AdvisorTask,
    Context,
    MarketView,
    Opportunity,
    PeerGroup,
    Profile,
    SCHEMA_VERSION,
    to_dict,
)
from gti.engines import scoring

SCENARIO = "gti-4.8"
HS6_LEN = 6


def _row(conn, sql, params=()):
    cur = conn.execute(sql, params)
    row = cur.fetchone()
    return dict(row) if row is not None else None


def _rows(conn, sql, params=()):
    cur = conn.execute(sql, params)
    return [dict(r) for r in cur.fetchall()]


def _ctx(conn, uid: str, months: int) -> Optional[Context]:
    e = _row(
        conn,
        "SELECT entity_id, uid, entity_name, country_code, industry FROM entities WHERE uid=? OR entity_id=?",
        (uid, uid),
    )
    if not e:
        return None
    win = _row(
        conn,
        "SELECT MAX(month) AS latest FROM trade_records WHERE entity_id=? AND month IS NOT NULL",
        (e["entity_id"],),
    ) or {}
    latest = win.get("latest")
    start = None
    if latest:
        y, m = int(latest[:4]), int(latest[5:7])
        idx = y * 12 + (m - 1) - (months - 1)
        start = "%04d-%02d" % (idx // 12, idx % 12 + 1)
    return Context(
        entity_id=e["entity_id"],
        uid=e["uid"],
        name=e["entity_name"],
        country_code=e["country_code"] or "VN",
        industry=e.get("industry") or "",
        months=months,
        start_month=start,
        end_month=latest,
        reporting_country=e["country_code"] or "VN",
    )


def _profile(conn, ctx: Context, rel: Dict[str, Any]) -> Profile:
    start = ctx.start_month or "0000-00"
    end = ctx.end_month or "9999-99"
    agg = _row(
        conn,
        "SELECT SUM(CASE WHEN lower(COALESCE(direction,'')) IN ('e','export') THEN amount_usd ELSE 0 END) AS export_usd, "
        "SUM(CASE WHEN lower(COALESCE(direction,'')) IN ('i','import') THEN amount_usd ELSE 0 END) AS import_usd, "
        "SUM(amount_usd) AS total_usd, COUNT(*) AS records, "
        "COUNT(DISTINCT CASE WHEN lower(COALESCE(direction,'')) IN ('e','export') THEN partner_country END) AS markets "
        "FROM trade_records WHERE entity_id=? AND month BETWEEN ? AND ? "
        "AND amount_usd > 0 AND COALESCE(transit_flag,0)=0",
        (ctx.entity_id, start, end),
    ) or {}
    prov = rel.get("provenance") or {}
    first = _row(
        conn,
        "SELECT MIN(month) AS first FROM trade_records WHERE entity_id=? AND month IS NOT NULL",
        (ctx.entity_id,),
    ) or {}
    return Profile(
        export_usd=round(float(agg.get("export_usd") or 0), 2),
        import_usd=round(float(agg.get("import_usd") or 0), 2),
        total_usd=round(float(agg.get("total_usd") or 0), 2),
        records=int(agg.get("records") or 0),
        markets=int(agg.get("markets") or 0),
        buyers=len(rel.get("buyers") or []),
        suppliers=len(rel.get("suppliers") or []),
        products=len(rel.get("chapters") or []),
        first_month=first.get("first"),
        last_month=ctx.end_month,
        hs_synthetic_share_pct=round(float(prov.get("hs_synthetic_share_pct") or 0), 1),
        data_status="synthetic",
    )


def _own_markets(conn, ctx: Context, rel: Dict[str, Any]) -> List[Dict[str, Any]]:
    start = ctx.start_month or "0000-00"
    rows = _rows(
        conn,
        "SELECT partner_country AS market, SUM(amount_usd) AS usd, COUNT(*) AS records, "
        "MIN(month) AS first_month, MAX(month) AS last_month "
        "FROM trade_records WHERE entity_id=? AND month>=? AND amount_usd>0 AND COALESCE(transit_flag,0)=0 "
        "AND lower(COALESCE(direction,'')) IN ('e','export') GROUP BY partner_country",
        (ctx.entity_id, start),
    )
    total = sum(float(r["usd"] or 0) for r in rows) or 1.0
    prev = _rows(
        conn,
        "SELECT partner_country AS market, SUM(amount_usd) AS usd FROM trade_records "
        "WHERE entity_id=? AND month>=? AND month<? AND amount_usd>0 AND COALESCE(transit_flag,0)=0 "
        "AND lower(COALESCE(direction,'')) IN ('e','export') GROUP BY partner_country",
        (ctx.entity_id, _shift(start, -rows_and_months(conn, ctx)), start),
    )
    prev_map = {r["market"]: float(r["usd"] or 0) for r in prev}
    out = []
    for r in rows:
        market = r["market"]
        cur = float(r["usd"] or 0)
        base = prev_map.get(market, 0.0)
        growth = round((cur - base) / base * 100, 1) if base > 0 else None
        out.append(
            {
                "market": market,
                "export_usd": round(cur, 2),
                "share_pct": round(cur / total * 100, 1),
                "records": int(r["records"] or 0),
                "first_month": r["first_month"],
                "last_month": r["last_month"],
                "growth_pct": growth,
            }
        )
    return sorted(out, key=lambda x: -x["export_usd"])


def rows_and_months(conn, ctx: Context) -> int:
    r = _row(
        conn,
        "SELECT COUNT(DISTINCT month) AS n FROM trade_records WHERE entity_id=? AND month BETWEEN ? AND ?",
        (ctx.entity_id, ctx.start_month or "0000-00", ctx.end_month or "9999-99"),
    ) or {}
    return max(int(r.get("n") or 0), 1)


def _shift(month: str, back: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + back
    return "%04d-%02d" % (idx // 12, idx % 12 + 1)


def _demand(conn, ctx: Context) -> Dict[str, Dict[str, Any]]:
    """Demand by market for the company's own HS6 products in the window."""
    rows = _rows(
        conn,
        "SELECT s.market_country AS market, SUM(s.import_value_usd) AS demand_usd, "
        "SUM(CASE WHEN s.origin_country=? THEN s.import_value_usd ELSE 0 END) AS origin_usd "
        "FROM market_import_stats s "
        "JOIN products pd ON pd.hs6 = s.hs6 "
        "JOIN company_products cp ON cp.product_id = pd.product_id AND cp.entity_id=? "
        "WHERE s.scenario_id=? AND s.period BETWEEN ? AND ? "
        "GROUP BY s.market_country",
        (ctx.reporting_country, ctx.entity_id, SCENARIO, ctx.start_month, ctx.end_month),
    )
    return {
        r["market"]: {
            "demand_usd": round(float(r["demand_usd"] or 0), 2),
            "origin_usd": round(float(r["origin_usd"] or 0), 2),
        }
        for r in rows
    }


def _peer_presence(conn, ctx: Context, peers: Dict[str, Any]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for product in peers.get("products") or []:
        for m in product.get("top_markets") or []:
            counts[m["market"]] = max(counts.get(m["market"], 0), int(m["peers"] or 0))
    return counts


def _buyers_by_market(conn, ctx: Context) -> Dict[str, List[Dict[str, Any]]]:
    rows = _rows(
        conn,
        "SELECT b.destination_country AS market, b.buyer_id, COALESCE(bu.name, b.buyer_id) AS buyer_name, "
        "SUM(b.purchase_amount_usd) AS usd, MIN(b.period) AS first_month, MAX(b.period) AS last_month, "
        "COUNT(*) AS n FROM buyer_purchases b LEFT JOIN buyers bu ON bu.buyer_id = b.buyer_id "
        "WHERE b.scenario_id=? AND b.period IS NOT NULL "
        "GROUP BY b.destination_country, b.buyer_id",
        (SCENARIO,),
    )
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(r["market"], []).append(r)
    for market in out:
        out[market].sort(key=lambda x: -float(x["usd"] or 0))
    return out


def _supplier_rows(conn, ctx: Context, rel: Dict[str, Any]) -> List[Dict[str, Any]]:
    return rel.get("suppliers") or []


def _hs_provenance(conn, ctx: Context) -> str:
    r = _row(
        conn,
        "SELECT SUM(CASE WHEN hs_code_status='source_verified' THEN 1 ELSE 0 END) AS verified, "
        "SUM(CASE WHEN hs_code_status='synthetic_inferred' THEN 1 ELSE 0 END) AS synth, "
        "SUM(CASE WHEN hs_code_status='unknown' THEN 1 ELSE 0 END) AS unknown_, COUNT(*) AS total "
        "FROM trade_records WHERE entity_id=?",
        (ctx.entity_id,),
    ) or {}
    total = int(r.get("total") or 0)
    if not total:
        return "unknown"
    if int(r.get("verified") or 0) == total:
        return "source_verified"
    if int(r.get("synth") or 0) == total:
        return "synthetic_inferred"
    if int(r.get("unknown_") or 0) == total:
        return "unknown"
    return "transformed"


def _confidence(completeness: float, peers: int, hs: str, evidence: float) -> tuple:
    peer_strength = min(1.0, peers / 40.0)
    c = scoring.confidence(completeness, peer_strength, hs, evidence)
    return round(c, 3), scoring.band(c)


def _mk(ctx, type_, market, hs6, dims, completeness, peers, hs, evidence, rule, gaps=None):
    score = scoring.combine(dims)
    conf, band = _confidence(completeness, peers, hs, evidence)
    return Opportunity(
        type=type_,
        market=market,
        hs6=hs6,
        score=score,
        confidence=conf,
        band=band,
        evidence={k: v for k, v in dims.items() if v is not None},
        gaps=list(gaps or []),
        provenance="synthetic_generated" if hs == "synthetic_inferred" else hs,
        rule=rule,
    )


def build(conn, uid: str, months: int = 18) -> Optional[Dict[str, Any]]:
    ctx = _ctx(conn, uid, months)
    if ctx is None:
        return None
    rel = relations.for_entity(conn, ctx.uid) or {}
    profile = _profile(conn, ctx, rel)
    hs = _hs_provenance(conn, ctx)
    from gti import peer_intel

    peers = peer_intel.product_peers(conn, ctx.uid, months=months)
    peer_markets = _peer_presence(conn, ctx, peers)
    demand = _demand(conn, ctx)
    own = _own_markets(conn, ctx, rel)
    own_map = {m["market"]: m for m in own}
    buyers = _buyers_by_market(conn, ctx)
    suppliers = _supplier_rows(conn, ctx, rel)
    completeness = 1.0 if profile.records else 0.0

    markets: List[MarketView] = []
    for market in list(own_map) + [m for m in demand if m not in own_map] + [m for m in peer_markets if m not in own_map and m not in demand]:
        o = own_map.get(market, {})
        d = demand.get(market, {})
        buyers_here = buyers.get(market, [])
        markets.append(
            MarketView(
                market=market,
                label=None,
                export_usd=round(float(o.get("export_usd") or 0), 2),
                share_pct=round(float(o.get("share_pct") or 0), 1),
                records=int(o.get("records") or 0),
                first_month=o.get("first_month"),
                last_month=o.get("last_month"),
                growth_pct=o.get("growth_pct"),
                demand_usd=d.get("demand_usd"),
                origin_usd=d.get("origin_usd"),
                peers=int(peer_markets.get(market, 0)),
                own_present=bool(o),
                buyers=len(buyers_here),
            )
        )

    opps: List[Opportunity] = []
    for mv in markets:
        demand_usd = mv.demand_usd or 0.0
        origin_usd = mv.origin_usd or 0.0
        presence = (origin_usd / demand_usd * 100) if demand_usd > 0 else None
        completeness_m = 1.0 if demand_usd > 0 else 0.6
        peer_dim = min(100.0, mv.peers * 2.5)
        demand_dim = min(100.0, (demand_usd / 50_000_000.0) * 100) if demand_usd else None
        comp_dim = min(100.0, presence) if presence is not None else None

        if mv.own_present and (mv.growth_pct or 0) >= 15 and mv.share_pct >= 5:
            opps.append(_mk(ctx, "export_expansion", mv.market, None,
                            {"demand": demand_dim, "growth": min(100.0, (mv.growth_pct or 0) * 2),
                             "peer": peer_dim, "product": 70, "readiness": 80 if mv.buyers else 60,
                             "competition": comp_dim},
                            completeness_m, mv.peers, hs, 0.7 if mv.buyers else 0.5,
                            "growth_share"))
        if (not mv.own_present) and demand_usd > 0 and mv.peers >= 3:
            opps.append(_mk(ctx, "market_entry", mv.market, None,
                            {"demand": demand_dim, "peer": peer_dim, "product": 65,
                             "readiness": 55, "competition": 60},
                            1.0, mv.peers, hs, 0.6, "demand_and_peers"))
        if mv.own_present and mv.buyers == 0 and origin_usd > 0:
            opps.append(_mk(ctx, "buyer_acquisition", mv.market, None,
                            {"demand": demand_dim, "buyer": 45, "peer": peer_dim,
                             "product": 65, "readiness": 55},
                            0.8, mv.peers, hs, 0.35, "no_named_buyer",
                            gaps=["buyer_evidence"]))
        if mv.own_present and len(buyers.get(mv.market) or []) == 1:
            only = (buyers.get(mv.market) or [])[0]
            opps.append(_mk(ctx, "buyer_diversification", mv.market, None,
                            {"buyer": 40, "demand": demand_dim, "peer": peer_dim, "readiness": 60},
                            0.8, mv.peers, hs, 0.45, "single_named_buyer"))
            opps.append(_mk(ctx, "buyer_concentration", mv.market, None,
                            {"buyer": 85, "demand": demand_dim, "peer": peer_dim, "readiness": 50},
                            0.8, mv.peers, hs, 0.5, "concentration_risk",
                            gaps=["buyer_contact"]))
        if presence is not None and demand_usd > 0 and presence < 5 and mv.peers >= 3:
            opps.append(_mk(ctx, "underpenetrated_market", mv.market, None,
                            {"demand": demand_dim, "peer": peer_dim, "competition": 70,
                             "product": 60, "readiness": 55},
                            1.0, mv.peers, hs, 0.55, "low_origin_share"))
        if demand_usd > 0 and mv.peers >= 3 and not mv.own_present:
            opps.append(_mk(ctx, "peer_white_space", mv.market, None,
                            {"peer": peer_dim, "demand": demand_dim, "readiness": 50},
                            1.0, mv.peers, hs, 0.5, "peers_present_self_absent"))
        if demand_usd >= 20_000_000 and presence is not None and presence < 3:
            opps.append(_mk(ctx, "competitor_gap", mv.market, None,
                            {"demand": demand_dim, "competition": 75, "readiness": 45},
                            1.0, mv.peers, hs, 0.45, "large_market_weak_share"))
        if demand_usd > 0 and mv.own_present and (mv.growth_pct or 0) < -10:
            opps.append(_mk(ctx, "competitor_gap", mv.market, None,
                            {"demand": demand_dim, "growth": 20, "competition": 40, "readiness": 40},
                            1.0, mv.peers, hs, 0.4, "declining_share"))

    prods = (peers.get("products") or [])[:3]
    for p in prods:
        d_total = sum((demand.get(m["market"], {}) or {}).get("demand_usd", 0) for m in p.get("top_markets") or [])
        opps.append(_mk(ctx, "product_opportunity", None, p.get("hs6"),
                        {"product": min(100.0, (p.get("peer_usd") or 0) / 1_000_000 * 20),
                         "demand": min(100.0, d_total / 50_000_000 * 100) if d_total else None,
                         "peer": min(100.0, (p.get("levels", {}).get("hs6") or 0) * 2.5)},
                        1.0, int(p.get("levels", {}).get("hs6") or 0), hs, 0.5, "product_peer_depth"))
        if p.get("own_usd") and not (p.get("top_markets") or []):
            pass

    import_total = profile.import_usd
    if suppliers and import_total > 0:
        top = max(float(s.get("amount_usd") or 0) for s in suppliers)
        share = top / import_total * 100
        if share >= 45:
            opps.append(_mk(ctx, "supplier_substitution", None, None,
                            {"competition": 70, "readiness": 55,
                             "product": min(100.0, share)},
                            1.0, 0, hs, 0.5, "supplier_concentration",
                            gaps=["supplier_contract"]))
            opps.append(_mk(ctx, "supplier_consolidation", None, None,
                            {"competition": 50, "readiness": 50}, 1.0, 0, hs, 0.45,
                            "supplier_concentration_risk"))
        elif len(suppliers) >= 3 and share < 35:
            opps.append(_mk(ctx, "supplier_consolidation", None, None,
                            {"readiness": 60, "competition": 40}, 1.0, len(suppliers), hs, 0.4,
                            "fragmented_supply"))

    unserved = [mv for mv in markets if not mv.own_present and (mv.demand_usd or 0) > 0]
    if unserved:
        mv = max(unserved, key=lambda m: m.demand_usd or 0)
        opps.append(_mk(ctx, "unserved_demand", mv.market, None,
                        {"demand": min(100.0, (mv.demand_usd or 0) / 50_000_000 * 100),
                         "peer": min(100.0, mv.peers * 2.5), "readiness": 45},
                        1.0, mv.peers, hs, 0.45, "no_export_but_demand"))

    markets.sort(key=lambda m: (-m.export_usd, -(m.demand_usd or 0)))

    dedup: Dict[tuple, Opportunity] = {}
    for o in opps:
        key = (o.type, o.market, o.hs6)
        if key not in dedup or o.score > dedup[key].score:
            dedup[key] = o
    ordered = sorted(dedup.values(), key=lambda o: (-o.confidence, -o.score))[:20]

    gaps = []
    if hs != "source_verified":
        gaps.append("hs_classification")
    if not demand:
        gaps.append("demand_data")
    if not buyers:
        gaps.append("buyer_evidence")
    if not suppliers:
        gaps.append("supplier_identity")

    advisor = _advisor(ctx, profile, markets, ordered, gaps)
    return {
        "schema": SCHEMA_VERSION,
        "engine": "gti-4.8b.1",
        "context": to_dict(ctx),
        "company": {"uid": ctx.uid, "entity_id": ctx.entity_id, "name": ctx.name,
                    "country_code": ctx.country_code, "industry": ctx.industry},
        "window": {"months": months, "start": ctx.start_month, "end": ctx.end_month},
        "profile": to_dict(profile),
        "lifetime": {
            "export_usd": round(float((rel.get("coverage") or {}).get("export_usd") or 0), 2),
            "import_usd": round(float((rel.get("coverage") or {}).get("import_usd") or 0), 2),
            "total_usd": round(float((rel.get("coverage") or {}).get("total_usd") or 0), 2),
        },
        "markets": [to_dict(m) for m in markets],
        "peers": peers,
        "opportunities": [to_dict(o) for o in ordered],
        "advisor": advisor,
        "gaps": gaps,
        "provenance": {"hs": hs, "demand": "synthetic_generated",
                       "buyers": "synthetic_generated", "suppliers": "synthetic_generated"},
        "counts": {"markets": len(markets), "opportunities": len(ordered),
                   "peers": sum(int((p.get("levels") or {}).get("hs6") or 0) for p in peers.get("products") or [])},
    }


def _advisor(ctx, profile, markets, opps, gaps) -> Dict[str, Any]:
    top = opps[:3]
    facts = [
        "Export value in the window: %s USD." % format(profile.export_usd, ",.0f"),
        "Import value in the window: %s USD." % format(profile.import_usd, ",.0f"),
        "Markets with recorded exports: %d." % profile.markets,
    ]
    findings = [
        "%s scores %.1f (%s confidence) in %s." % (o.type.replace("_", " "), o.score, o.band, o.market or "portfolio")
        for o in top
    ] or ["No opportunity cleared the evidence threshold in this window."]
    hyp = [
        "Peer activity is a signal of access, not proof of demand.",
        "Named buyers are a sample of purchases, not an intent list.",
    ]
    recs = [
        "Qualify %s before committing capacity." % (top[0].market or "the top corridor")
    ] if top else ["Collect more trade evidence before acting."]
    tasks = {}
    for name in ("executive_brief", "market_brief", "opportunity_brief", "risk_brief", "company_profile"):
        tasks[name] = {
            "task": name,
            "sections": {
                "facts": facts,
                "findings": findings,
                "hypotheses": hyp,
                "recommendations": recs,
                "gaps": ["%" + g for g in gaps] or ["none recorded"],
            },
        }
    return {"tasks": tasks, "llm_used": False, "narrative": None}
