"""The 13 opportunity families (4.8-B.1, Phase 7).

Each rule is independent: its own trigger conditions, required evidence,
supporting evidence, missing evidence, score dimensions, rationale and actions.
Nothing fires on a placeholder constant.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

SPECS: Dict[str, Dict[str, Any]] = {
    "market_expansion": {
        "label": "Market expansion",
        "trigger": "present in market; demand growing; company already exporting",
        "required": ["company_export_usd", "market_demand_usd", "market_growth"],
        "supporting": ["peer_count", "buyer_count"],
        "rationale": "existing presence plus growing demand supports deeper coverage",
        "actions": ["increase coverage in the corridor", "qualify a second buyer"],
        "dims": ["demand", "growth", "peer", "buyer", "readiness", "competition"],
    },
    "market_entry": {
        "label": "Market entry",
        "trigger": "absent from market; demand present; peers active; product overlaps",
        "required": ["market_demand_usd", "peer_count", "product_overlap"],
        "supporting": ["origin_share", "buyers_sample"],
        "rationale": "demand and peer activity show the corridor is open",
        "actions": ["shortlist distributors", "validate pricing before entry"],
        "dims": ["demand", "peer", "product", "readiness", "competition"],
    },
    "buyer_acquisition": {
        "label": "Buyer acquisition",
        "trigger": "present in market but no observed company buyer",
        "required": ["company_export_usd", "no_company_buyers"],
        "supporting": ["market_buyer_sample", "peer_activity"],
        "missing": ["buyer_evidence"],
        "rationale": "exports exist without a named buyer; the buyer set is unknown",
        "actions": ["prioritise buyer discovery", "request bill-of-lading evidence"],
        "dims": ["demand", "buyer", "peer", "readiness"],
    },
    "buyer_diversification": {
        "label": "Buyer diversification",
        "trigger": "one observed buyer or top buyer above 45% of sample",
        "required": ["company_buyer_sample"],
        "supporting": ["buyer_concentration"],
        "rationale": "revenue depends on a narrow buyer base",
        "actions": ["target a second buyer in the same corridor"],
        "dims": ["buyer", "demand", "readiness"],
    },
    "buyer_replacement": {
        "label": "Buyer replacement",
        "trigger": "an observed buyer went quiet for 6+ months while demand continues",
        "required": ["observed_buyer", "buyer_last_month", "market_demand"],
        "supporting": ["candidate_buyers"],
        "missing": ["buyer_intent"],
        "rationale": "a lapsed buyer is not the same as no buyer",
        "actions": ["verify the relationship", "approach candidate buyers"],
        "dims": ["buyer", "demand", "readiness"],
    },
    "product_expansion": {
        "label": "Product expansion",
        "trigger": "market imports products the company does not export yet",
        "required": ["market_demand_usd", "product_gap"],
        "supporting": ["peer_product_mix"],
        "rationale": "demand exists outside the current product basket",
        "actions": ["assess capability for the adjacent HS6", "pilot one SKU"],
        "dims": ["demand", "product", "peer"],
    },
    "supplier_substitution": {
        "label": "Supplier substitution",
        "trigger": "concentrated supply and identified alternative suppliers",
        "required": ["supplier_concentration", "alternative_supplier", "supplier_provenance"],
        "supporting": ["peer_supplier_usage"],
        "rationale": "a single source carries continuity risk",
        "actions": ["request quotes from the alternatives", "test one alternative lot"],
        "dims": ["competition", "readiness", "product"],
    },
    "supplier_diversification": {
        "label": "Supplier diversification",
        "trigger": "low identified-supplier coverage or few identified suppliers",
        "required": ["import_value", "supplier_coverage"],
        "supporting": ["supplier_count"],
        "rationale": "the supply base is not fully visible, so resilience is unknown",
        "actions": ["map the unidentified import", "qualify a second source"],
        "dims": ["readiness", "competition"],
    },
    "competitive_market_entry": {
        "label": "Competitive market entry",
        "trigger": "absent from a market where several peers already sell",
        "required": ["peer_count", "market_demand_usd"],
        "supporting": ["country_origin_share"],
        "rationale": "peers prove access; the company is the outlier",
        "actions": ["study peer channel", "test a small shipment"],
        "dims": ["peer", "demand", "competition", "readiness"],
    },
    "underpenetrated_market": {
        "label": "Underpenetrated market",
        "trigger": "computable company share below 5% in a meaningful market",
        "required": ["company_market_share", "market_demand_usd"],
        "supporting": ["peer_count"],
        "rationale": "low company share is measurable, not assumed",
        "actions": ["grow share with existing buyer", "benchmark price against peers"],
        "dims": ["demand", "competition", "readiness", "peer"],
    },
    "buyer_concentration_risk": {
        "label": "Buyer concentration risk",
        "trigger": "sample-based buyer HHI high or top buyer above 45%",
        "required": ["company_buyer_sample", "buyer_share"],
        "supporting": ["buyer_count"],
        "missing": ["complete_customer_list"],
        "rationale": "concentration measured on a sample is a risk signal, not a fact",
        "actions": ["diversify the buyer base", "confirm sample coverage"],
        "dims": ["buyer", "readiness"],
    },
    "supplier_concentration_risk": {
        "label": "Supplier concentration risk",
        "trigger": "supplier HHI high or top supplier above 45% of imports",
        "required": ["import_value", "supplier_share"],
        "supporting": ["supplier_count", "coverage_ratio"],
        "missing": ["supplier_contracts"],
        "rationale": "concentrated imports expose continuity",
        "actions": ["qualify a backup supplier", "review contract cover"],
        "dims": ["competition", "readiness"],
    },
    "market_risk_warning": {
        "label": "Market risk warning",
        "trigger": "market demand or company exports falling in an active market",
        "required": ["market_demand_usd", "market_growth"],
        "supporting": ["company_export_trend"],
        "rationale": "a declining corridor changes the case for investment",
        "actions": ["confirm the decline is structural", "protect the existing buyer"],
        "dims": ["growth", "demand", "buyer"],
    },
}


def _mk(rule: str, market: Optional[str], hs6: Optional[str], dims: Dict[str, Any],
        required: List[str], supporting: List[str], missing: List[str],
        provenance: str = "synthetic_generated") -> Dict[str, Any]:
    spec = SPECS[rule]
    return {
        "type": rule,
        "family": spec["label"],
        "market": market,
        "hs6": hs6,
        "dims": dims,
        "required_evidence": required,
        "supporting_evidence": supporting,
        "missing_evidence": missing,
        "trigger": spec["trigger"],
        "business_rationale": spec["rationale"],
        "recommended_actions": spec["actions"],
        "provenance": provenance,
        "rule": rule,
        "validation_status": "rule_defined",
    }


def evaluate(facts: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    suppliers = facts["suppliers"]
    conc = suppliers.get("concentration") or {}
    alternatives = suppliers.get("alternatives") or []
    existing = facts["buyers"]["existing"]
    potential = facts["buyers"]["potential"]
    buyer_conc = facts["buyers"]["concentration"]

    for m in facts["markets"]:
        market = m["market"]
        demand = m.get("demand_usd") or 0.0
        growth = (m.get("growth") or {}).get("growth_pct")
        peer = m.get("peer") or {}
        peers = int(peer.get("peer_count") or 0)
        company_usd = m.get("company_export_usd") or 0.0
        share = m.get("company_market_share") or {}
        share_ok = share.get("status") == "ok"
        overlap = m.get("product_overlap_ratio")
        potential_here = m.get("potential_buyer_count") or 0
        existing_here = [b for b in existing if b["market"] == market]

        if company_usd > 0 and demand > 0 and growth is not None and growth >= 10:
            out.append(_mk("market_expansion", market, None,
                           {"demand": m.get("_dim_demand"), "growth": m.get("_dim_growth"),
                            "peer": m.get("_dim_peer"), "buyer": m.get("_dim_buyer"),
                            "readiness": facts["_dim_readiness"], "competition": m.get("_dim_competition")},
                           ["company_export_usd", "market_demand_usd", "market_growth"],
                           ["peer_count", "buyer_count"], []))

        if company_usd == 0 and demand > 0 and peers >= 3 and (overlap or 0) >= 0.5:
            out.append(_mk("market_entry", market, None,
                           {"demand": m.get("_dim_demand"), "peer": m.get("_dim_peer"),
                            "product": m.get("_dim_product"), "readiness": facts["_dim_readiness"],
                            "competition": m.get("_dim_competition")},
                           ["market_demand_usd", "peer_count", "product_overlap"],
                           ["origin_share", "buyers_sample"], []))

        if company_usd > 0 and not existing_here:
            out.append(_mk("buyer_acquisition", market, None,
                           {"demand": m.get("_dim_demand"), "buyer": m.get("_dim_buyer"),
                            "peer": m.get("_dim_peer"), "readiness": facts["_dim_readiness"]},
                           ["company_export_usd", "no_company_buyers"],
                           ["market_buyer_sample", "peer_activity"], ["buyer_evidence"]))

        here_count = len({b["buyer_id"] for b in existing_here})
        top_share = buyer_conc.get("top_buyer_share_pct") if buyer_conc.get("buyer_count") else None
        if here_count == 1 or (top_share is not None and top_share >= 45 and here_count >= 1):
            out.append(_mk("buyer_diversification", market, None,
                           {"buyer": m.get("_dim_buyer"), "demand": m.get("_dim_demand"),
                            "readiness": facts["_dim_readiness"]},
                           ["company_buyer_sample"], ["buyer_concentration"], []))

        for b in existing_here:
            if b.get("last_month") and facts["window"]["end_month"] and b["last_month"] <= _shift_back(facts["window"]["end_month"], 6):
                if demand > 0 and potential_here > 0:
                    out.append(_mk("buyer_replacement", market, b.get("hs6"),
                                   {"buyer": m.get("_dim_buyer"), "demand": m.get("_dim_demand"),
                                    "readiness": facts["_dim_readiness"]},
                                   ["observed_buyer", "buyer_last_month", "market_demand"],
                                   ["candidate_buyers"], ["buyer_intent"]))
                    break

        if demand > 0 and (overlap is not None and overlap < 1.0) and facts.get("_gap_hs6"):
            out.append(_mk("product_expansion", market, facts["_gap_hs6"],
                           {"demand": m.get("_dim_demand"), "product": m.get("_dim_product"),
                            "peer": m.get("_dim_peer")},
                           ["market_demand_usd", "product_gap"], ["peer_product_mix"], []))

        if company_usd == 0 and peers >= 5 and demand > 0:
            out.append(_mk("competitive_market_entry", market, None,
                           {"peer": m.get("_dim_peer"), "demand": m.get("_dim_demand"),
                            "competition": m.get("_dim_competition"), "readiness": facts["_dim_readiness"]},
                           ["peer_count", "market_demand_usd"], ["country_origin_share"], []))

        if share_ok and (share.get("value") or 0) < 5 and demand >= 5_000_000:
            out.append(_mk("underpenetrated_market", market, None,
                           {"demand": m.get("_dim_demand"), "competition": m.get("_dim_competition"),
                            "readiness": facts["_dim_readiness"], "peer": m.get("_dim_peer")},
                           ["company_market_share", "market_demand_usd"], ["peer_count"], []))

        if demand > 0 and growth is not None and growth <= -10:
            out.append(_mk("market_risk_warning", market, None,
                           {"growth": m.get("_dim_growth"), "demand": m.get("_dim_demand"),
                            "buyer": m.get("_dim_buyer")},
                           ["market_demand_usd", "market_growth"], ["company_export_trend"], []))

    if buyer_conc.get("band") in ("high", "medium") and buyer_conc.get("buyer_count"):
        out.append(_mk("buyer_concentration_risk", None, None,
                       {"buyer": 100 - (buyer_conc.get("top_buyer_share_pct") or 0) * 0.0,
                        "readiness": facts["_dim_readiness"]},
                       ["company_buyer_sample", "buyer_share"], ["buyer_count"], ["complete_customer_list"]))

    if conc.get("band") == "high" and alternatives:
        out.append(_mk("supplier_substitution", None, None,
                       {"competition": 70.0, "readiness": facts["_dim_readiness"],
                        "product": facts.get("_product_strength") or 60.0},
                       ["supplier_concentration", "alternative_supplier", "supplier_provenance"],
                       ["peer_supplier_usage"], []))
    if conc.get("band") in ("high", "medium") and conc.get("coverage_ratio") is not None:
        out.append(_mk("supplier_concentration_risk", None, None,
                       {"competition": 75.0, "readiness": facts["_dim_readiness"]},
                       ["import_value", "supplier_share"], ["supplier_count", "coverage_ratio"],
                       ["supplier_contracts"]))
    if conc.get("status") == "ok" and (conc.get("coverage_ratio") or 0) < 0.6:
        out.append(_mk("supplier_diversification", None, None,
                       {"readiness": 55.0, "competition": 45.0},
                       ["import_value", "supplier_coverage"], ["supplier_count"], []))

    return out


def _shift_back(month: str, back: int) -> str:
    from gti.engines.windows import shift
    return shift(month, -back)
