"""Unified intelligence engine (GTI 4.8-B).

One deterministic pipeline that produces every number the product shows for a
company: profile, markets, peers, opportunities and the advisor briefs.  The
engine never invents a figure: all values come from the relations layer, the
product catalogue and the synthetic market-demand matrix.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional

SCHEMA_VERSION = "gti-4.8b"
ENGINE_VERSION = "gti-4.8b.1"
VALID_EXPORT = "lower(COALESCE(t.direction,'')) IN ('e','export')"
VALID_IMPORT = "lower(COALESCE(t.direction,'')) IN ('i','import')"


def _d(obj):
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    if isinstance(obj, list):
        return [_d(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _d(v) for k, v in obj.items()}
    return obj


@dataclass
class Context:
    entity_id: str
    uid: str
    name: str
    country_code: str
    industry: str
    months: int
    start_month: Optional[str]
    end_month: Optional[str]
    reporting_country: str
    scenario: str = "gti-4.8"

    def to_dict(self):
        return asdict(self)


@dataclass
class Profile:
    export_usd: float = 0.0
    import_usd: float = 0.0
    total_usd: float = 0.0
    records: int = 0
    markets: int = 0
    buyers: int = 0
    suppliers: int = 0
    products: int = 0
    first_month: Optional[str] = None
    last_month: Optional[str] = None
    hs_synthetic_share_pct: float = 0.0
    data_status: str = "synthetic"

    def to_dict(self):
        return asdict(self)


@dataclass
class MarketView:
    market: str
    label: Optional[str]
    export_usd: float
    share_pct: float
    records: int
    first_month: Optional[str]
    last_month: Optional[str]
    growth_pct: Optional[float]
    demand_usd: Optional[float]
    origin_usd: Optional[float]
    peers: int
    own_present: bool
    buyers: int

    def to_dict(self):
        return asdict(self)


@dataclass
class PeerGroup:
    level: str
    peers: int
    usd: float
    markets: int
    note: Optional[str] = None

    def to_dict(self):
        return asdict(self)


@dataclass
class Opportunity:
    type: str
    market: Optional[str]
    hs6: Optional[str]
    score: float
    confidence: float
    band: str
    evidence: Dict[str, Any] = field(default_factory=dict)
    gaps: List[str] = field(default_factory=list)
    provenance: str = "synthetic_generated"
    rule: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class AdvisorTask:
    task: str
    sections: Dict[str, List[str]]

    def to_dict(self):
        return asdict(self)


def to_dict(value):
    return _d(value)
