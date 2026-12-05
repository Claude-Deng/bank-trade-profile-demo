"""Independent market demand model (GTI 5.0 / A1).

The 4.8 matrix derived a market's total import value from Vietnam's own
exports divided by a scenario share.  That made demand and share mutually
dependent: a "12% share of a 140M market" was one assumption counted twice.

This module generates market demand on its own: a per-market import base,
a per-product weight, seasonality, a slow trend and a small deterministic
noise term.  Vietnam's customs value is then *one origin inside* that total,
capped at MAX_VN_SHARE.  Nothing here reads trade_records.
"""
from __future__ import annotations

import hashlib
import math
from datetime import date

# monthly import base per (market, product-weight unit), USD millions
MARKET_BASE = {
    "US": 13.0,
    "CN": 10.5,
    "JP": 6.8,
    "DE": 6.2,
    "KR": 4.6,
    "IN": 4.2,
    "AU": 3.4,
    "NL": 3.1,
}

# monthly trend (fraction of the base added per month since 2024-01)
MARKET_GROWTH = {
    "US": 0.0022,
    "CN": 0.0030,
    "JP": 0.0006,
    "DE": 0.0010,
    "KR": 0.0012,
    "IN": 0.0035,
    "AU": 0.0020,
    "NL": 0.0010,
}

# fixed competitor split for the non-Vietnam remainder
COMPETITORS = {"CN": 0.33, "DE": 0.19, "JP": 0.18, "US": 0.15, "KR": 0.10, "TW": 0.05}

MAX_VN_SHARE = 0.45
ORIGIN_BASE_MONTH = "2024-01"


def _digest(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:12], 16)


def product_weight(hs6: str) -> float:
    """0.55 – 1.75, stable per product."""
    return 0.55 + (_digest("w:" + hs6) % 1200) / 1000.0


def season(period: str, market: str) -> float:
    month = int(period[5:7])
    phase = (_digest("s:" + market) % 628) / 100.0
    return 1.0 + 0.12 * math.sin(2 * math.pi * (month - 1) / 12.0 + phase)


def trend(period: str, market: str) -> float:
    months = (int(period[:4]) - 2024) * 12 + (int(period[5:7]) - 1)
    return max(0.55, 1.0 + MARKET_GROWTH.get(market, 0.0015) * months)


def noise(period: str, market: str, hs6: str) -> float:
    return 1.0 + ((_digest("n:%s:%s:%s" % (market, hs6, period)) % 1201) - 600) / 10000.0


def demand(market: str, hs6: str, period: str) -> float:
    """Modelled monthly import value of `hs6` into `market` (USD)."""
    base = MARKET_BASE.get(market, 3.0) * 1_000_000.0
    value = base * product_weight(hs6) * season(period, market) * trend(period, market) * noise(period, market, hs6)
    return round(max(value, 50_000.0), 2)


def cap_vn(customs_usd: float, total_usd: float) -> tuple[float, float]:
    """Return (vn_origin, overflow) with vn_origin <= MAX_VN_SHARE * total."""
    cap = MAX_VN_SHARE * total_usd
    if customs_usd <= cap:
        return round(customs_usd, 2), 0.0
    return round(cap, 2), round(customs_usd - cap, 2)
