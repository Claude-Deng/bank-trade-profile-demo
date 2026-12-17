"""4.7 — AI commercial advisor.


The advisor never invents numbers: it receives a pre-computed context built from
the intelligence engines and renders it into Fact → Finding → Hypothesis →
Recommendation → Data gap. When an LLM is configured (``GTI_LLM_*``) its prose is
used; otherwise the deterministic template below is the answer, so the product
keeps working with no model at all.
"""

import json
import re
import os
import urllib.request
from . import opportunity_engine, peer_intel, relations
import sqlite3


def _ensure_row(conn):
    try:
        if conn.row_factory is not sqlite3.Row:
            conn.row_factory = sqlite3.Row
    except Exception:
        pass
    return conn


TASKS = ("company_report", "market_analysis", "buyer_discovery",
         "buyer_loss", "expansion_strategy", "executive_brief")


def _co(conn, uid):
    _ensure_row(conn)
    return conn.execute(
        "SELECT uid, entity_id, entity_name, display_name_en, industry, country_code "
        "FROM entities WHERE (uid=? OR entity_id=?) AND entity_type='company' LIMIT 1",
        (uid, uid)).fetchone()


def build_context(conn, uid, months=18):
    _ensure_row(conn)
    c = _co(conn, uid)
    if c is None:
        return {}
    prof = relations.for_entity(conn, uid) if hasattr(relations, "for_entity") else {}
    peers = peer_intel.product_peers(conn, uid, months)
    ws = peer_intel.whitespace(conn, uid, months)
    opp = opportunity_engine.discover(conn, uid, months)
    return {"entity": {"uid": c["uid"], "name": c["display_name_en"] or c["entity_name"],
                       "industry": c["industry"], "country": c["country_code"]},
            "coverage": prof.get("coverage", {}) if isinstance(prof, dict) else {},
            "peers": peers, "whitespace": ws, "opportunities": opp,
            "window_months": months}


def _facts(ctx):
    out = ["No registry or filing verification has been performed for these records."]
    cov = ctx.get("coverage") or {}
    if cov.get("months"):
        out.append(f"Exports {cov.get('months')} months, total {cov.get('export_usd', 0):,.0f} USD.")
    for p in (ctx.get("peers") or {}).get("products", [])[:2]:
        out.append(f"HS {p['hs6']}: own {p['own_usd']:,.0f} USD, {p['levels']['hs6']} HS6 peers.")
    for m in (ctx.get("whitespace") or {}).get("markets", [])[:3]:
        out.append(f"Market {m['market']} not entered, {m['peer_count']} peers, demand "
                   f"{m['demand_usd']:,.0f} USD (origin VN).")
    return out


def _report(ctx, task):
    opps = (ctx.get("opportunities") or {}).get("opportunities", [])
    top = opps[:3]
    facts = _facts(ctx)
    findings = [f"{o['opportunity_type']} in {o['target_market'] or 'domestic/supply'}: "
                f"score {o['opportunity_score']}, confidence {o['confidence_band']}" for o in top]
    gaps = sorted({g["key"] for o in opps for g in o.get("data_gaps", [])})
    risks = []
    for o in top:
        for g in o.get("data_gaps", []):
            if g.get("key") in ("gap_candidate_unverified", "gap_buyer_evidence", "gap_theoretical"):
                risks.append("Opportunity in %s rests on %s." % (o.get("target_market") or "supply side", g.get("key")))
    if not opps:
        risks.append("No opportunity passed the evidence threshold; acting now would be speculative.")
    risks.append("Provenance note: conclusions must not be presented as verified market facts.")
    return {
        "task": task,
        "entity": ctx.get("entity"),
        "sections": [
            {"key": "fact", "kind": "fact", "title": "Observed evidence", "lines": facts or ["No trade evidence."]},
            {"key": "finding", "kind": "finding", "title": "Analytical findings", "lines": findings or ["No opportunity passed the evidence threshold."]},
            {"key": "risk", "kind": "risk", "title": "Risks and limitations", "lines": risks[:6]},
            {"key": "hyp", "kind": "hypothesis", "title": "Hypotheses to validate",
             "lines": ["Peer activity is a signal of market access, not proof of demand.",
                       "Buyer records are a sample of purchases; they do not imply intent."]},
            {"key": "rec", "kind": "recommendation", "title": "Recommended next steps",
             "lines": [f"Contact buyers already importing HS {top[0]['target_hs6']} in {top[0]['target_market']}" if top else "Collect more trade evidence before acting."]},
            {"key": "gap", "kind": "gap", "title": "Data gaps", "lines": gaps or ["none recorded"]},
        ],
        "evidence_level": "synthetic",
        "disclosures": [
            "Company, trade and legal records are reported from the dataset and have not been externally registered or verified.",
            "No external verification was performed for this report.",
            "Recommendations are rule-based and must be validated before any commercial action.",
        ],
        "rule_version": opportunity_engine.RULE_VERSION,
    }


_NUM = re.compile(r"\d[\d,\.]*")


def _numbers(text):
    out = set()
    for token in _NUM.findall(text or ""):
        try:
            out.add(round(float(token.replace(",", "")), 2))
        except ValueError:
            pass
    return out


def _llm_safe(text, allowed_text):
    """Reject LLM prose that cites numbers absent from the computed evidence."""
    if not text:
        return None
    allowed = _numbers(allowed_text)
    cited = _numbers(text)
    return text if cited <= allowed else None


def _llm(prompt):
    base = os.environ.get("GTI_LLM_BASE")
    key = os.environ.get("GTI_LLM_KEY")
    model = os.environ.get("GTI_LLM_MODEL")
    if not (base and key and model):
        return None
    body = json.dumps({"model": model, "temperature": 0,
                       "messages": [{"role": "system", "content": "You are a trade analyst. Use only the numbers provided."},
                                    {"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())["choices"][0]["message"]["content"]
    except Exception:
        return None


def advise(conn, uid, task="company_report", months=18, question=None):
    _ensure_row(conn)
    if task not in TASKS:
        task = "company_report"
    ctx = build_context(conn, uid, months)
    if not ctx:
        return {}
    report = _report(ctx, task)
    text = _llm(json.dumps({"task": task, "question": question, "context": ctx}, default=str)[:12000])
    allowed = " ".join([str(x) for sec in report["sections"] for x in sec["lines"]])
    safe = _llm_safe(text, allowed)
    report["narrative"] = safe
    report["llm_used"] = bool(safe)
    if text and not safe:
        report["disclosures"].append("LLM narrative discarded: it cited numbers not present in the computed evidence.")
    if question:
        report["question"] = question
    return report
