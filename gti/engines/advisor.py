"""Five advisor tasks with different data selections (4.8-B.1, Phase 8).

The advisor never computes a number: it reads the engine result and *selects*
what each task needs.  Answers carry the evidence references they came from, and
when no LLM is configured the deterministic sections are returned unchanged.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

TASKS = ("executive_brief", "market_brief", "opportunity_brief", "risk_brief", "company_profile")

ROUTING = (
    (("buyer", "buyers", "customer", "customers", "client"), "opportunity_brief"),
    (("risk", "risks", "threat", "exposure", "concentration"), "risk_brief"),
    (("enter", "entry", "market", "markets", "expand", "expansion"), "market_brief"),
    (("summar", "profile", "overview of the company", "who is"), "company_profile"),
    (("executive", "brief", "board", "management"), "executive_brief"),
)


def route(question: Optional[str]) -> str:
    if not question:
        return "executive_brief"
    q = question.lower()
    for keys, task in ROUTING:
        if any(k in q for k in keys):
            return task
    return "executive_brief"


def _money(v: Optional[float]) -> str:
    return "n/a" if v is None else format(round(v, 0), ",.0f") + " USD"


def _pct(v: Optional[float]) -> str:
    return "n/a" if v is None else ("%.1f%%" % v)


def build(result: Dict[str, Any]) -> Dict[str, Any]:
    """result is the engine payload; returns five tasks + routing metadata."""
    tasks = {
        "executive_brief": _executive(result),
        "market_brief": _market(result),
        "opportunity_brief": _opportunity(result),
        "risk_brief": _risk(result),
        "company_profile": _profile(result),
    }
    return {"tasks": tasks, "llm_used": False, "narrative": None}


def answer(result: Dict[str, Any], question: Optional[str] = None) -> Dict[str, Any]:
    task = route(question)
    payload = build(result)
    return {
        "task": task,
        "question": question,
        "sections": payload["tasks"][task]["sections"],
        "evidence": payload["tasks"][task]["evidence"],
        "llm_used": False,
        "narrative": None,
    }


def _section(facts: List[str], findings: List[str], hypotheses: List[str],
             recommendations: List[str], gaps: List[str], evidence: List[str]) -> Dict[str, Any]:
    return {
        "sections": {
            "facts": facts or ["no verified fact in this window"],
            "findings": findings or ["no finding cleared the evidence threshold"],
            "hypotheses": hypotheses or ["nothing to hypothesise"],
            "recommendations": recommendations or ["collect more evidence before acting"],
            "gaps": gaps or ["none recorded"],
        },
        "evidence": evidence,
    }


def _top_opps(result: Dict[str, Any], n: int = 3) -> List[Dict[str, Any]]:
    return [o for o in result.get("opportunities", [])][:n]


def _executive(result: Dict[str, Any]) -> Dict[str, Any]:
    p, w = result["profile"], result["window"]
    top = _top_opps(result, 3)
    facts = [
        "Window %s..%s (%d months, %s reporting)." % (w.get("start_month"), w.get("end_month"), w.get("months", 18), w.get("reporting_country")),
        "Window export value %s; import value %s." % (_money(p["export_usd"]), _money(p["import_usd"])),
        "Markets with exports: %d; named buyers: %d; suppliers: %d." % (p["markets"], p["buyers"], p["suppliers"]),
    ]
    findings = [
        "%s (%s) scores %.1f with %s confidence." % (o["type"], o.get("market") or "portfolio", o["score"], o["band"])
        for o in top
    ]
    recs = ["%s: %s" % (o["type"], "; ".join(o["recommended_actions"][:1])) for o in top[:2]]
    gaps = ["%s: %s" % (g, "missing") for g in result.get("gaps", [])]
    return _section(facts, findings, ["Peer activity is a signal of access, not proof of demand."],
                    recs, gaps, [o["type"] for o in top])


def _market(result: Dict[str, Any]) -> Dict[str, Any]:
    markets = sorted(result.get("markets", []), key=lambda m: -(m.get("demand_usd") or 0))[:4]
    facts = []
    for m in markets:
        facts.append(
            "%s: demand %s, reporting-country origin share %s, company share %s, peers %d."
            % (m["market"], _money(m.get("demand_usd")),
               _pct((m.get("country_origin_share") or {}).get("value")),
               _pct((m.get("company_market_share") or {}).get("value")),
               (m.get("peer") or {}).get("peer_count", 0))
        )
    findings = [o["type"] + " in " + str(o.get("market")) for o in _top_opps(result, 3) if o.get("market")]
    gaps = [g for g in result.get("gaps", [])]
    return _section(facts, findings, ["Origin share describes the country, not the company."],
                    ["Validate pricing and channel before entry."], gaps,
                    ["markets"])


def _opportunity(result: Dict[str, Any]) -> Dict[str, Any]:
    opps = _top_opps(result, 5)
    facts = [
        "%s%s: score %.1f, confidence %.2f (%s), rule %s."
        % (o["type"], " · " + str(o.get("market")) if o.get("market") else "",
           o["score"], o["confidence"], o["band"], o["rule"])
        for o in opps
    ]
    findings = [
        "%s requires %s." % (o["type"], ", ".join(o.get("required_evidence") or [])) for o in opps[:3]
    ]
    recs = []
    for o in opps[:3]:
        recs.extend(o.get("recommended_actions") or [])
    gaps = sorted({g for o in opps for g in (o.get("missing_evidence") or [])})
    return _section(facts, findings, ["Candidates are candidates until a purchase is observed."],
                    recs, gaps, [o["type"] for o in opps])


def _risk(result: Dict[str, Any]) -> Dict[str, Any]:
    p = result["profile"]
    bc = result["buyers"]["concentration"]
    sc = result["suppliers"]["concentration"]
    risks = []
    if bc.get("band") in ("high", "medium"):
        risks.append("buyer concentration (%s, top %s of sample)" % (bc["band"], _pct(bc.get("top_buyer_share_pct"))))
    if sc.get("band") in ("high", "medium"):
        risks.append("supplier concentration (%s, top %s of imports)" % (sc["band"], _pct(sc.get("top_supplier_share_pct"))))
    falling = [m["market"] for m in result["markets"] if (m.get("growth") or {}).get("growth_pct") is not None
               and (m["growth"]["growth_pct"] or 0) <= -10]
    if falling:
        risks.append("market decline in " + ", ".join(falling[:3]))
    if result["provenance"]["hs"] != "source_verified":
        risks.append("classification provenance is %s" % result["provenance"]["hs"])
    facts = [
        "Import value %s across %d identified suppliers (%s coverage)."
        % (_money(sc.get("total_import_usd")), sc.get("identified_supplier_count", 0), _pct((sc.get("coverage_ratio") or 0) * 100)),
        "Buyer sample: %d buyers, %s identified share."
        % (bc.get("buyer_count", 0), _pct(bc.get("identified_share_pct"))),
    ]
    return _section(facts, risks or ["no concentration band above medium"],
                    ["Concentration on a sample is a signal, not a complete customer list."],
                    ["Qualify a backup supplier.", "Diversify the buyer base."],
                    ["complete_customer_list", "supplier_contracts"], ["buyers", "suppliers"])


def _profile(result: Dict[str, Any]) -> Dict[str, Any]:
    p = result["profile"]
    prov = result["provenance"]
    facts = [
        "Entity %s (%s), industry %s." % (result["company"]["name"], result["company"]["country_code"],
                                          result["company"]["industry"] or "n/a"),
        "Lifetime exports %s; window exports %s." % (_money(result["lifetime"]["export_usd"]), _money(p["export_usd"])),
        "Products exported: %d; markets: %d." % (p["products"], p["markets"]),
        "Data provenance: HS %s, demand %s." % (prov["hs"], prov["demand"]),
    ]
    return _section(facts, [], ["Profile is descriptive; opportunities are separate."],
                    ["Review the opportunity brief for actions."], result.get("gaps", []), ["profile"])
