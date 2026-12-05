"""Opportunity discovery — rule signals over the demo database.

The point of this module is to keep the analysis honest:

* every opportunity is derived from rows that exist in `demo.db`;
* the text is produced from numbers the rules measured, never from a prompt;
* a signal that the data cannot support is not emitted at all, and an entity with
  no trade records gets a single explicit "insufficient data" item.

Each opportunity carries five layers so the UI can keep them visibly apart:

    evidence     verified facts (counts, dates, values read from the database)
    finding      what the rule concluded from those facts
    hypothesis   what still needs to be checked before anyone acts
    action       a suggested next step, phrased as a step, not a promise
    gaps         what evidence is missing

All figures are synthetic demo data (`data_status = synthetic`).
"""

from __future__ import annotations

import sqlite3
import collections
from datetime import date

from . import peers as peerlib, relations

# thresholds kept in one place so the demo text and the rules cannot drift
TOP_PEER_MARKETS = 6
MIN_PEER_VALUE = 1_500_000.0
MIN_PEER_COUNT = 4
YOUNG_MARKET_MONTHS = 9
BUYER_IDLE_DAYS = 120
CONCENTRATION_SHARE = 0.45
SUPPLIER_SHARE = 0.45
MAX_OPPORTUNITIES = 4


def _rows(conn: sqlite3.Connection, sql: str, params=()) -> list[sqlite3.Row]:
    cur = conn.execute(sql, params)
    cur.row_factory = sqlite3.Row
    return cur.fetchall()


def _one(conn, sql, params=()):
    rows = _rows(conn, sql, params)
    return rows[0] if rows else None


def _months_between(a: str, b: str) -> int:
    ya, ma = int(a[:4]), int(a[5:7])
    yb, mb = int(b[:4]), int(b[5:7])
    return (yb - ya) * 12 + (mb - ma)


def _shift(month: str, months: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    m += months
    while m <= 0:
        m += 12
        y -= 1
    while m > 12:
        m -= 12
        y += 1
    return "%04d-%02d" % (y, m)


def _entity(conn, uid: str):
    return _one(conn, "SELECT * FROM entities WHERE uid = ?", (uid,))


def _latest_month(conn) -> str:
    row = _one(conn, "SELECT MAX(month) AS m FROM trade_records WHERE transit_flag = 0")
    return row["m"] if row and row["m"] else "2025-12"


def _window(conn, eid: str, latest: str):
    """Last 12 months and the 12 before that, for one entity."""
    start = _shift(latest, -11)
    prev_start = _shift(latest, -23)
    prev_end = _shift(latest, -12)
    row = _one(conn, """
        SELECT
          SUM(CASE WHEN month >= ? THEN amount_usd ELSE 0 END) AS last12,
          SUM(CASE WHEN month >= ? AND month <= ? THEN amount_usd ELSE 0 END) AS prev12,
          COUNT(DISTINCT CASE WHEN month >= ? THEN month END) AS months,
          MIN(month) AS first_month,
          MAX(month) AS last_month
        FROM trade_records
        WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0
          AND lower(direction) IN ('e', 'export')
    """, (start, prev_start, prev_end, start, eid))
    return row, start


def _months_with_data(conn, eid: str) -> int:
    row = _one(conn, """
        SELECT COUNT(DISTINCT month) AS n FROM trade_records
        WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0
          AND lower(direction) IN ('e','export','i','import')
    """, (eid,))
    return int(row["n"] or 0)


def _markets(conn, eid: str, start: str):
    """Markets with valid export activity; partner set comes from relations."""
    known = {m["code"] for m in relations.markets_all(conn, eid) if m["export_usd"] > 0}
    rows = _rows(conn, """
        SELECT partner_country AS code,
               SUM(CASE WHEN month >= ? THEN amount_usd ELSE 0 END) AS last12,
               SUM(amount_usd) AS total,
               COUNT(DISTINCT month) AS months,
               MIN(month) AS first_month,
               MAX(month) AS last_month
        FROM trade_records
        WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0
          AND lower(direction) IN ('e', 'export') AND partner_country <> ''
        GROUP BY partner_country
    """, (start, eid))
    return [r for r in rows if r["code"] in known and float(r["last12"] or 0) > 0]


PEER_INDUSTRY = {
    "Nội thất": "Gỗ và nội thất",
    "May mặc": "Dệt may",
    "Nông sản": "Gạo",
}


def _peer_markets(conn, industry: str, exclude_eid: str, months: int = 18):
    """Peer export value by market — one definition, shared with relations."""
    country = _one(conn, "SELECT country_code FROM entities WHERE entity_id = ?", (exclude_eid,))
    cc = country["country_code"] if country else "VN"
    rows = peerlib.market_stats(conn, cc, industry, exclude_eid, months=months)
    return [
        {"code": r["market"], "value": float(r["usd"] or 0), "peers": int(r["entities"] or 0)}
        for r in rows
    ]


def _buyers(conn, eid: str):
    """Only buyers named on bills of lading; no B/L means no buyer-level claim."""
    return [
        {"name": b["name"], "country_code": b["country_code"], "bls": b["bls"],
         "value": b.get("amount_usd", b.get("usd", 0)), "first_date": b["first_date"], "last_date": b["last_date"]}
        for b in relations.named_buyers(conn, eid)
    ]


def _suppliers(conn, eid: str):
    rows = relations.named_suppliers(conn, eid)
    return [
        {"name": r["name"], "country_code": r["code"], "uid": r["uid"],
         "value": r["usd"], "rows": r["records"]}
        for r in rows
    ]


def _alternative_suppliers(conn, eid: str, used: set[str], chapter: str, limit: int = 3):
    """Counterparties that already supply the same HS chapter to other demo companies."""
    return _rows(conn, """
        WITH dom AS (
            SELECT c.uid AS uid, t.hs_chapter AS ch, SUM(t.amount_usd) AS v
            FROM trade_records t
            JOIN entities c ON c.uid = t.partner_entity_uid
            WHERE c.entity_type = 'counterparty' AND lower(t.direction) IN ('i','import')
              AND t.amount_usd > 0 AND t.transit_flag = 0
              AND t.hs_chapter <> ''
            GROUP BY c.uid, t.hs_chapter
        ), main AS (
            SELECT uid, ch FROM dom d
            WHERE v = (SELECT MAX(v) FROM dom x WHERE x.uid = d.uid)
        )
        SELECT c.legal_name AS name, c.country_code, c.uid,
               COUNT(DISTINCT t.entity_id) AS users, SUM(t.amount_usd) AS value
        FROM trade_records t
        JOIN entities c ON c.uid = t.partner_entity_uid
        JOIN main m ON m.uid = c.uid
        WHERE c.entity_type = 'counterparty' AND t.hs_chapter = ? AND m.ch = ?
          AND lower(t.direction) IN ('i', 'import') AND t.entity_id <> ?
          AND t.amount_usd > 0 AND t.transit_flag = 0
        GROUP BY c.uid
        ORDER BY users DESC, value DESC
        LIMIT ?
    """, (chapter, chapter, eid, limit + len(used) + 3))


def _top_country(rows) -> str:
    if not rows:
        return ""
    counts = collections.Counter(a["country_code"] for a in rows)
    return counts.most_common(1)[0][0]


def _country_active(conn, eid: str, code: str, since: str) -> dict:
    row = _one(conn, """
        SELECT SUM(amount_usd) AS v, COUNT(DISTINCT month) AS m
        FROM trade_records
        WHERE entity_id = ? AND partner_country = ? AND month >= ?
          AND lower(direction) IN ('e', 'export') AND transit_flag = 0 AND amount_usd > 0
    """, (eid, code, since))
    return {"value": float(row["v"] or 0), "months": int(row["m"] or 0)}


def _pct(part: float, whole: float) -> int:
    if not whole:
        return 0
    return int(round(part * 100.0 / whole))


_BASE_CONF = {
    "market_growth": 0.84, "buyer_replace": 0.82, "buyer_concentration": 0.78,
    "supplier_substitution": 0.80, "buyer_evidence_gap": 0.74,
    "market_scale": 0.72, "market_whitespace": 0.62,
}


SUPPLIER_COVERAGE_TIERS = (
    (90.0, 1.00, None),
    (60.0, 0.90, "conf.supplier_coverage_partial"),
    (30.0, 0.78, "conf.supplier_coverage_low"),
    (0.0, 0.60, "conf.supplier_coverage_low"),
)


def supplier_coverage_factor(coverage_pct):
    """Map supplier identity coverage to (multiplier, factor-key or None)."""
    pct = float(coverage_pct or 0.0)
    for threshold, factor, key in SUPPLIER_COVERAGE_TIERS:
        if pct >= threshold:
            return factor, key
    return 0.60, "conf.supplier_coverage_low"


def _confidence(item, hs_synth_pct, identity_ok, buyer_coverage_pct, supplier_coverage_pct=None):
    """Deterministic confidence: source quality, identity, coverage, HS status."""
    score = _BASE_CONF.get(item["code"], 0.55)
    factors = [{"key": "conf.base", "value": round(score, 2)}]
    if hs_synth_pct >= 100.0:
        score *= 0.86
        factors.append({"key": "conf.hs_synthetic", "value": round(hs_synth_pct, 1)})
    if not identity_ok:
        score *= 0.93
        factors.append({"key": "conf.identity_simulated", "value": None})
    if item["code"].startswith("buyer") and buyer_coverage_pct < 50.0:
        score *= 0.88
        factors.append({"key": "conf.bl_coverage", "value": round(buyer_coverage_pct, 1)})
    if item["code"] == "supplier_substitution" and supplier_coverage_pct is not None:
        factor, key = supplier_coverage_factor(supplier_coverage_pct)
        score *= factor
        factors.append({"key": key or "conf.supplier_coverage_full",
                        "value": round(float(supplier_coverage_pct), 1)})
        if float(supplier_coverage_pct) < 60.0 and score > 0.62:
            score = 0.62
    level = "high" if score >= 0.66 else ("medium" if score >= 0.5 else "low")
    return {"score": round(score, 2), "level": level, "factors": factors}


def _unique(pairs):
    seen, out = set(), []
    for key, params in pairs:
        if key in seen:
            continue
        seen.add(key)
        out.append((key, params))
    return out


def discover(conn: sqlite3.Connection, uid: str) -> dict | None:
    ent = _entity(conn, uid)
    if ent is None:
        return None
    eid = ent["entity_id"]
    own_last = _one(conn, """
        SELECT MAX(month) AS m FROM trade_records
        WHERE entity_id = ? AND transit_flag = 0 AND amount_usd > 0
          AND lower(direction) IN ('e','export','i','import')
    """, (eid,))
    latest = (own_last["m"] if own_last and own_last["m"] else _latest_month(conn))
    window, start = _window(conn, eid, latest)
    months = int(window["months"] or 0)
    last12 = float(window["last12"] or 0)
    prev12 = float(window["prev12"] or 0)
    first_month = window["first_month"]
    last_month = window["last_month"]

    items: list[dict] = []
    markets = _markets(conn, eid, start) if months else []
    market_codes = {m["code"] for m in markets}
    total_market = sum(float(m["last12"]) for m in markets) or 1.0

    buyers = _buyers(conn, eid) if months else []
    suppliers = _suppliers(conn, eid) if months else []
    # where buyer-level evidence exists at all (B/L) and where it does not
    buyer_ev = relations.buyer_evidence(conn, eid) if months else {
        "markets": [], "markets_total": 0, "markets_with_bl": 0, "coverage_pct": 0.0}
    totals = relations.trade_totals(conn, eid)
    import_total = float(totals["import_usd"] or 0.0)
    named_supplier_total = sum(float(s["value"]) for s in suppliers)
    supplier_total = import_total or named_supplier_total or 1.0
    supplier_coverage_pct = round(100.0 * named_supplier_total / import_total, 1) if import_total else 0.0

    # ---------------------------------------------------------------- market growth
    young = [m for m in markets if int(m["months"]) <= YOUNG_MARKET_MONTHS
             and _months_between(m["first_month"], latest) < YOUNG_MARKET_MONTHS]
    if young:
        m = max(young, key=lambda r: float(r["last12"]))
        share = _pct(float(m["last12"]), total_market)
        items.append({
            "code": "market_scale",
            "type": "market_expansion",
            "market": m["code"],
            "score": float(m["last12"]),
            "evidence": [
                ("ev.market_first", {"market": m["code"], "month": m["first_month"], "months": int(m["months"])}),
                ("ev.market_value", {"market": m["code"], "value": float(m["last12"]), "share": share}),
                ("ev.total_export", {"value": last12, "months": months}),
            ],
            "finding": ("finding.market_scale", {"market": m["code"], "months": int(m["months"]), "share": share}),
            "hypothesis": ("hyp.market_scale", {"market": m["code"]}),
            "action": ("action.market_scale", {"market": m["code"]}),
            "gaps": [
                ("gap.no_contract", {"market": m["code"]}),
                ("gap.synthetic", {}),
            ],
        })

    # ---------------------------------------------------------------- market growth
    grown = []
    for m in markets:
        prev = _one(conn, """
            SELECT SUM(amount_usd) AS v FROM trade_records
            WHERE entity_id = ? AND partner_country = ? AND month >= ? AND month <= ?
              AND lower(direction) IN ('e','export') AND transit_flag = 0 AND amount_usd > 0
        """, (eid, m["code"], _shift(start, -12), _shift(start, -1)))
        prev_v = float(prev["v"] or 0)
        if prev_v > 0:
            after = float(m["last12"])
            grown.append({"code": m["code"], "prev": prev_v, "last": after,
                          "pct": round((after - prev_v) * 100.0 / prev_v, 1),
                          "share": _pct(after, total_market)})
    strong = [g for g in grown if g["pct"] >= 25 and g["share"] >= 8]
    if strong:
        g = max(strong, key=lambda r: r["last"] * r["pct"])
        items.append({
            "code": "market_growth",
            "type": "market_expansion",
            "market": g["code"],
            "score": g["last"],
            "evidence": [
                ("ev.growth", {"market": g["code"], "prev": g["prev"], "last": g["last"], "pct": g["pct"]}),
                ("ev.growth_share", {"market": g["code"], "share": g["share"],
                                     "total": total_market}),
            ],
            "finding": ("finding.market_growth", {"market": g["code"], "pct": g["pct"], "share": g["share"]}),
            "hypothesis": ("hyp.market_growth", {"market": g["code"]}),
            "action": ("action.market_growth", {"market": g["code"]}),
            "gaps": [("gap.demand", {"market": g["code"]}), ("gap.synthetic", {})],
        })

    # ---------------------------------------------------------------- whitespace
    if markets:
        peers = _peer_markets(conn, ent["industry"], eid)
        # a country the company already imports from is not an untapped market
        import_sources = {r["code"] for r in _rows(conn, """
            SELECT DISTINCT partner_country AS code FROM trade_records
            WHERE entity_id = ? AND lower(direction) IN ('i','import')""", (eid,))}
        candidates = [p for p in peers
                      if p["code"] not in market_codes
                      and p["code"] not in import_sources
                      and float(p["value"]) >= MIN_PEER_VALUE
                      and int(p["peers"]) >= MIN_PEER_COUNT][:TOP_PEER_MARKETS]
        if candidates:
            best = candidates[0]
            items.append({
                "code": "market_whitespace",
                "type": "market_expansion",
                "market": best["code"],
                "score": float(best["value"]),
                "evidence": [
                    ("ev.whitespace_peers", {"market": best["code"], "peers": int(best["peers"]),
                                             "value": float(best["value"]), "industry": ent["industry"]}),
                    ("ev.whitespace_window", {"months": peerlib.DEFAULT_WINDOW,
                                              "own_markets": len(markets)}),
                    ("ev.company_absent", {"market": best["code"], "markets": len(markets)}),
                    ("ev.alt_markets", {"n": len(candidates),
                                         "markets": ", ".join(c["code"] for c in candidates[:4])}),
                ],
                "finding": ("finding.whitespace", {"market": best["code"], "industry": ent["industry"]}),
                "hypothesis": ("hyp.whitespace", {"market": best["code"]}),
                "action": ("action.whitespace", {"market": best["code"], "peers": int(best["peers"])}),
                "gaps": [
                    ("gap.peer_evidence", {"market": best["code"]}),
                    ("gap.demand", {"market": best["code"]}),
                    ("gap.synthetic", {}),
                ],
            })

    # ---------------------------------------------------------------- buyer loss
    idle = [b for b in buyers if b["last_date"] and
            (date.fromisoformat(latest + "-28") - date.fromisoformat(b["last_date"])).days >= BUYER_IDLE_DAYS]
    if idle:
        b = idle[0]
        active = _country_active(conn, eid, b["country_code"], _shift(latest, -5))
        items.append({
            "code": "buyer_replace",
            "type": "buyer_opportunity",
            "market": b["country_code"],
            "score": float(b["value"]),
            "evidence": [
                ("ev.buyer_last", {"buyer": b["name"], "date": b["last_date"], "bls": int(b["bls"]),
                                   "value": float(b["value"])}),
                ("ev.market_still", {"market": b["country_code"], "value": active["value"],
                                     "months": active["months"]}),
                ("ev.buyers_n", {"n": len(buyers)}),
            ],
            "finding": ("finding.buyer_replace", {"buyer": b["name"], "market": b["country_code"]}),
            "hypothesis": ("hyp.buyer_replace", {"buyer": b["name"]}),
            "action": ("action.buyer_replace", {"market": b["country_code"]}),
            "gaps": [
                ("gap.no_contact", {"buyer": b["name"]}),
                ("gap.no_reason", {"buyer": b["name"]}),
                ("gap.synthetic", {}),
            ],
        })

    # ---------------------------------------------------------------- concentration
    if buyers and float(buyers[0]["value"]) / max(1.0, sum(float(b["value"]) for b in buyers)) >= CONCENTRATION_SHARE:
        b = buyers[0]
        total_b = sum(float(x["value"]) for x in buyers)
        share = _pct(float(b["value"]), total_b)
        items.append({
            "code": "buyer_concentration",
            "type": "buyer_opportunity",
            "market": b["country_code"],
            "score": float(b["value"]) * share / 100.0,
            "evidence": [
                ("ev.buyer_share", {"buyer": b["name"], "share": share, "value": float(b["value"]),
                                    "n": len(buyers)}),
                ("ev.buyer_total", {"value": total_b}),
            ],
            "finding": ("finding.buyer_concentration", {"buyer": b["name"], "share": share}),
            "hypothesis": ("hyp.buyer_concentration", {"market": b["country_code"]}),
            "action": ("action.buyer_concentration", {"market": b["country_code"]}),
            "gaps": [
                ("gap.no_contract", {"market": b["country_code"]}),
                ("gap.synthetic", {}),
            ],
        })

    # ---------------------------------------------------------------- supplier
    if suppliers and float(suppliers[0]["value"]) / supplier_total >= SUPPLIER_SHARE:
        top = suppliers[0]
        share = _pct(float(top["value"]), supplier_total)
        chapter_row = _one(conn, """
            SELECT hs_chapter FROM trade_records
            WHERE entity_id = ? AND lower(direction) IN ('i','import') AND partner_entity_uid = ?
            ORDER BY amount_usd DESC LIMIT 1
        """, (eid, top["uid"]))
        chapter = chapter_row["hs_chapter"] if chapter_row else ""
        if not chapter:
            fb = _one(conn, """
                SELECT hs_chapter FROM trade_records
                WHERE entity_id = ? AND lower(direction) IN ('i','import')
                  AND hs_chapter <> '' AND amount_usd > 0
                GROUP BY hs_chapter ORDER BY SUM(amount_usd) DESC LIMIT 1
            """, (eid,))
            chapter = fb["hs_chapter"] if fb else ""
        used = {s["uid"] for s in suppliers}
        alts = [a for a in _alternative_suppliers(conn, eid, used, chapter) if a["uid"] not in used][:3]
        items.append({
            "code": "supplier_substitution",
            "type": "supply_chain",
            "market": top["country_code"],
            "score": float(top["value"]) * share / 100.0,
            "evidence": [
                ("ev.supplier_share", {"supplier": top["name"], "market": top["country_code"],
                                       "share": share, "value": float(top["value"]), "n": len(suppliers)}),
                ("ev.supplier_total", {"value": supplier_total}),
                ("ev.supplier_coverage", {"share_of_import": round(
                    100.0 * float(top["value"]) / supplier_total, 1),
                    "share_of_named": round(100.0 * float(top["value"]) / (named_supplier_total or 1.0), 1),
                    "coverage": supplier_coverage_pct, "n": len(suppliers)}),
            ] + ([("ev.alt_suppliers", {"n": len(alts),
                                       "market": _top_country(alts)})] if alts else []),
            "finding": (("finding.supplier_substitution" if alts else "finding.supplier_single"),
                        {"supplier": top["name"], "share": share, "n": len(alts),
                         "market": top["country_code"]}),
            "hypothesis": (("hyp.supplier_substitution" if alts else "hyp.supplier_single"),
                           {"chapter": chapter, "market": top["country_code"]}),
            "action": (("action.supplier_substitution" if alts else "action.supplier_single"),
                       {"n": len(alts), "market": top["country_code"]}),
            "candidates": [
                {"uid": a["uid"], "name": a["name"], "country": a["country_code"],
                 "users": int(a["users"]), "value": round(float(a["value"] or 0), 2),
                 "verified": False}
                for a in alts
            ],
            "gaps": [
                ("gap.supplier_terms", {}),
        ("gap.supplier_coverage", {"coverage": round(supplier_coverage_pct, 1),
                                   "unallocated": round(max(0.0, import_total - named_supplier_total), 2)}),
                ("gap.candidate_unverified", {}),
                ("gap.synthetic", {}),
            ],
        })

    # ---------------------------------------------------------- buyer evidence
    # Trade exists in a market but no bill of lading names a buyer there. The
    # honest output is "insufficient buyer evidence", never "buyer lost".
    if months and buyer_ev["markets_total"] and buyer_ev["markets_with_bl"] < buyer_ev["markets_total"]:
        gap_markets = [m for m in buyer_ev["markets"] if m["state"] == "customs_only"]
        if gap_markets:
            gm = max(gap_markets, key=lambda m: m["export_usd"])
            items.append({
                "code": "buyer_evidence_gap",
                "type": "buyer_opportunity",
                "market": gm["market"],
                "score": float(gm["export_usd"]),
                "evidence": [
                    ("ev.buyer_gap", {"market": gm["market"], "value": gm["export_usd"],
                                      "with_bl": buyer_ev["markets_with_bl"],
                                      "total": buyer_ev["markets_total"]}),
                ],
                "finding": ("finding.buyer_evidence", {"market": gm["market"]}),
                "hypothesis": ("hyp.buyer_evidence", {"market": gm["market"]}),
                "action": ("action.buyer_evidence", {"market": gm["market"]}),
                "gaps": [
                    ("gap.buyer_evidence", {"market": gm["market"]}),
                    ("gap.synthetic", {}),
                ],
            })

    # ---------------------------------------------------------------- ordering
    # One item per story so a loud buyer number cannot hide the market story and
    # vice versa. Market first, then buyer, then supply; ties by score.
    priority = {"market_scale": 0, "market_growth": 1, "buyer_replace": 2,
                "supplier_substitution": 3, "buyer_concentration": 4,
                "market_whitespace": 5, "buyer_evidence_gap": 6}
    codes = [i["code"] for i in items]
    if "buyer_replace" in codes:
        items = [i for i in items if i["code"] != "buyer_concentration"]
    picked, seen = [], set()
    for it in sorted(items, key=lambda x: (priority.get(x["code"], 9), -x["score"])):
        group = "market" if it["code"].startswith("market") else (
            "buyer" if it["code"].startswith("buyer") else "supply")
        if group in seen:
            continue
        seen.add(group)
        picked.append(it)
    rest = sorted([i for i in items if i not in picked], key=lambda x: -x["score"])
    items = (picked + rest)[:MAX_OPPORTUNITIES]
    items.sort(key=lambda it: priority.get(it["code"], 9))
    for i, it in enumerate(items, start=1):
        it["id"] = "%s-opp-%d" % (eid, i)

    prov = relations.provenance(conn, eid)
    hs_synth = float(prov.get("hs_synthetic_share_pct") or 0.0)
    ident_ok = (ent["identity_status"] or "") == "verified_exact"
    bl_cov = float(buyer_ev["coverage_pct"] or 0.0)
    for it in items:
        it["confidence"] = _confidence(it, hs_synth, ident_ok, bl_cov,
                                       supplier_coverage_pct if it["code"] == "supplier_substitution" else None)
        gaps = list(it.get("gaps") or [])
        if hs_synth >= 100.0:
            gaps.append(("gap.hs_simulated", {}))
        if not ident_ok:
            gaps.append(("gap.identity_simulated", {}))
        it["gaps"] = _unique(gaps)

    return {
        "entity": {
            "uid": ent["uid"], "entity_id": ent["entity_id"],
            "name": ent["legal_name"] or ent["entity_name"],
            "english_name": ent["english_name"], "country_code": ent["country_code"],
            "industry": ent["industry"], "province": ent["province"],
            "data_status": ent["data_status"], "identity_status": ent["identity_status"],
        },
        "as_of": latest,
        "coverage": {
            "months": months, "last12_usd": last12, "prev12_usd": prev12,
            "yoy_pct": (round((last12 - prev12) * 100.0 / prev12, 1) if prev12 else None),
            "first_month": first_month, "last_month": last_month,
            "months_with_data": _months_with_data(conn, eid),
            "buyer_evidence": {
                "markets_total": buyer_ev["markets_total"],
                "markets_with_bl": buyer_ev["markets_with_bl"],
                "coverage_pct": buyer_ev["coverage_pct"],
            },
        },
        "insufficient": months == 0,
        "opportunities": items,
        "note": "rules over synthetic demo data; no opportunity is inferred without a row",
    }
