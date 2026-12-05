"""Data-driven scoring and confidence (4.8-B.1, Phase 5 & 6).

Every dimension is a function of observed inputs.  There are no constant
"product fit 70" values: if the inputs for a dimension are missing the value is
``None`` and the remaining weights are renormalised (``None != 0``).
"""

from __future__ import annotations

import math
from typing import Any, Dict, Optional, Tuple

WEIGHTS: Dict[str, float] = {
    "demand": 0.22,
    "growth": 0.14,
    "peer": 0.14,
    "product": 0.12,
    "buyer": 0.16,
    "readiness": 0.12,
    "competition": 0.10,
}

CONF_WEIGHTS: Dict[str, float] = {
    "completeness": 0.25,
    "evidence_directness": 0.25,
    "provenance": 0.20,
    "temporal_coverage": 0.15,
    "cross_source": 0.15,
}

# One place for the reference scales; documented in the 4.8-B.1 report.
DEMAND_REF_USD = 50_000_000.0
PEER_REF = 40.0
GROWTH_FLOOR, GROWTH_CEIL = -0.30, 0.50
HS_PROVENANCE_FACTOR = {
    "source_verified": 1.00,
    "transformed": 0.94,
    "synthetic_inferred": 0.78,
    "synthetic_curated": 0.80,
    "unknown": 0.45,
}
HIGH, MEDIUM = 0.66, 0.50


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, float(v)))


def band(confidence: float) -> str:
    if confidence >= HIGH:
        return "high"
    if confidence >= MEDIUM:
        return "medium"
    return "low"


def log_scale(value_usd: Optional[float], reference: float = DEMAND_REF_USD) -> Optional[float]:
    if value_usd is None:
        return None
    if value_usd <= 0:
        return 0.0
    return round(clamp(100.0 * math.log1p(value_usd) / math.log1p(reference)), 1)


def growth_score(growth_ratio: Optional[float]) -> Optional[float]:
    if growth_ratio is None:
        return None
    span = GROWTH_CEIL - GROWTH_FLOOR
    return round(clamp((growth_ratio - GROWTH_FLOOR) / span * 100.0), 1)


def peer_score(peer_count: int, peer_usd: Optional[float], coverage_pct: Optional[float]) -> Optional[float]:
    if peer_count <= 0:
        return 0.0
    count_part = clamp(100.0 * math.log1p(peer_count) / math.log1p(PEER_REF))
    value_part = log_scale(peer_usd, 20_000_000.0) if peer_usd else 0.0
    cov_part = 50.0 if coverage_pct is None else clamp(coverage_pct)
    return round(0.45 * count_part + 0.35 * (value_part or 0.0) + 0.20 * cov_part, 1)


def product_score(overlap_ratio: Optional[float], hs_level: Optional[str]) -> Optional[float]:
    if overlap_ratio is None:
        return None
    level_factor = {"hs6": 1.0, "hs4": 0.85, "hs2": 0.6, "industry": 0.4}.get(hs_level or "hs6", 0.6)
    return round(clamp(overlap_ratio * 100.0 * level_factor), 1)


def buyer_score(existing_usd: float, existing_count: int, potential_count: int, company_export_usd: float) -> Optional[float]:
    if company_export_usd <= 0:
        return None
    if existing_count > 0:
        coverage = clamp(existing_usd / company_export_usd * 100.0)
        breadth = clamp(existing_count * 12.0)
        return round(0.7 * coverage + 0.3 * breadth, 1)
    if potential_count > 0:
        return round(min(35.0, 8.0 + potential_count * 4.0), 1)
    return 0.0


def readiness_score(active_months: int, window_months: int, markets: int, records: int) -> Optional[float]:
    if window_months <= 0:
        return None
    continuity = clamp(active_months / float(window_months) * 100.0)
    breadth = clamp(math.log1p(markets) / math.log1p(10) * 100.0)
    depth = clamp(math.log1p(records) / math.log1p(400) * 100.0)
    return round(0.5 * continuity + 0.3 * breadth + 0.2 * depth, 1)


def competition_score(origin_count: Optional[int], top_origin_share: Optional[float], peer_count: int) -> Optional[float]:
    """Higher means more contested.  Rules decide whether that is good or bad."""
    if origin_count is None:
        return None
    diversity = clamp(math.log1p(origin_count) / math.log1p(12) * 100.0)
    concentration = clamp(top_origin_share or 0.0)
    peers = clamp(peer_count * 2.0)
    return round(0.4 * diversity + 0.35 * concentration + 0.25 * peers, 1)


def combine(dims: Dict[str, Optional[float]]) -> Tuple[float, float, Dict[str, Optional[float]], list]:
    total_w = 0.0
    acc = 0.0
    used: Dict[str, Optional[float]] = {}
    missing = []
    for key, weight in WEIGHTS.items():
        value = dims.get(key)
        if value is None:
            missing.append(key)
            used[key] = None
            continue
        total_w += weight
        acc += weight * clamp(value)
        used[key] = round(clamp(value), 1)
    if total_w == 0:
        return 0.0, 0.0, used, missing
    return round(acc / total_w, 1), round(total_w, 3), used, missing


def confidence(
    completeness: Optional[float] = None,
    peer_strength: Optional[float] = None,
    hs_provenance: Optional[str] = None,
    evidence: Optional[float] = None,
    *,
    evidence_directness: Optional[float] = None,
    temporal_coverage: Optional[float] = None,
    cross_source: Optional[float] = None,
) -> Tuple[float, Dict[str, Any]]:
    """Backward-compatible positional form plus the new five-factor form."""
    parts = {
        "completeness": clamp(completeness if completeness is not None else 0.0, 0, 1),
        "evidence_directness": clamp(
            evidence_directness if evidence_directness is not None else (evidence if evidence is not None else 0.0), 0, 1
        ),
        "provenance": HS_PROVENANCE_FACTOR.get(hs_provenance or "unknown", 0.45),
        "temporal_coverage": clamp(temporal_coverage if temporal_coverage is not None else 0.0, 0, 1),
        "cross_source": clamp(cross_source if cross_source is not None else 0.0, 0, 1),
    }
    value = round(sum(CONF_WEIGHTS[k] * v for k, v in parts.items()), 3)
    return value, {k: round(v, 3) for k, v in parts.items()}
