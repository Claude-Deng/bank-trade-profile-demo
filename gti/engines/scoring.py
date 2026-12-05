"""Scoring and confidence primitives for the unified engine (4.8-B).

Every opportunity exposes *independent* score dimensions and a confidence that
is derived from data quality, not from the opportunity size.  Weights live in
one place so rules cannot drift apart.
"""

from __future__ import annotations

from typing import Dict, Optional

# Score dimensions (0..100).  `score` is their weighted mean, rounded to 1dp.
WEIGHTS: Dict[str, float] = {
    "demand": 0.22,
    "growth": 0.14,
    "peer": 0.14,
    "product": 0.12,
    "buyer": 0.16,
    "readiness": 0.12,
    "competition": 0.10,
}

# Confidence dimensions (0..1).
CONF_WEIGHTS: Dict[str, float] = {
    "completeness": 0.34,
    "peer_strength": 0.26,
    "provenance": 0.22,
    "evidence": 0.18,
}

HS_PROVENANCE_FACTOR = {
    "source_verified": 1.00,
    "transformed": 0.94,
    "synthetic_inferred": 0.78,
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


def combine(dims: Dict[str, Optional[float]]) -> float:
    """Weighted mean over the dimensions that are actually present."""
    total_w = 0.0
    acc = 0.0
    for key, weight in WEIGHTS.items():
        value = dims.get(key)
        if value is None:
            continue
        total_w += weight
        acc += weight * clamp(value)
    if total_w == 0:
        return 0.0
    return round(acc / total_w, 1)


def confidence(
    completeness: float,
    peer_strength: float,
    hs_provenance: str,
    evidence: float,
) -> float:
    parts = {
        "completeness": clamp(completeness, 0, 1),
        "peer_strength": clamp(peer_strength, 0, 1),
        "provenance": HS_PROVENANCE_FACTOR.get(hs_provenance, 0.45),
        "evidence": clamp(evidence, 0, 1),
    }
    total = sum(CONF_WEIGHTS[k] * v for k, v in parts.items())
    return round(total, 3)
