# GTI 4.8 — Intelligence Engine Refinement (Phase 1 audit + first fixes)

Baseline: `849f095` (4.4–4.7). This file records what was actually changed in 4.8,
not what is planned. It will be extended phase by phase.

## 1. Audit (verified against the code, not against previous reports)

| Module | Current implementation | Problem found | Status |
|---|---|---|---|
| 4.4 data | `0017_market_intelligence.py` builds demand only from months where VN already exported to that market | markets with no VN export get no demand rows; whitespace cannot distinguish "no peers, real demand" | **open (P0)** |
| 4.4 buyers | `buyer_purchases` written in `_buyer_purchases()` | supplier linkage not validated end-to-end | **open (P1)** |
| 4.5 peers | `peer_intel.py` hardcoded `country_code = 'VN'` in 7 places | non-VN companies got VN peers | **fixed** |
| 4.5 levels | `exact_product` returned the HS6 count | fake "exact product" evidence | **fixed** (level now 0, `EXACT_PRODUCT_AVAILABLE = False`) |
| 4.6 engine | 4 opportunity types, `product`/`readiness` fixed (80/60), value = `market_total × 0.02` | 4 of 8 types missing; fixed dimensions; fabricated value | **open (P0)** |
| 4.6 confidence | uses coverage only | not independent from score; no provenance weighting | **open (P1)** |
| 4.7 advisor | single `company_report` template, English prose | no task router, no numeric verification | **open (P0)** |
| tests | `test_market_intel_47.py` depends on repository `demo.db` | not isolated | **open (P1)** |

## 2. Changes made in this phase

`gti/peer_intel.py`
- `_window_start(conn, months, country)`, `_own_products(..., country)`,
  `_peer_rows(..., country)`, `product_peers(..., country=None)`,
  `peer_markets(..., country=None)`; the default is the company's own
  `entities.country_code`, and the parameter can be overridden per request.
- `exact_product` is disabled until a verified catalogue match exists;
  `EXACT_PRODUCT_AVAILABLE = False`, `LEVELS` no longer advertises it.

Verified: `vn-core-01` → 43 HS6 peers, all Vietnamese; `cn-e0260` → 53 HS6 peers,
all Chinese (first peer Fujian RunZe Electronics). `exact_product = 0` for both.

## 3. Tests

`tests/test_market_intel_47.py` extended to 14 checks, including
"peer country follows company" and "exact product not faked".
`scripts/run_tests.ps1`: 15 suites, all pass, exit code 0.

## 4. Not done in this phase (explicitly)

- 4.8-A full demand matrix (target markets × product catalogue × months × origins).
- 4.8-A buyer/supplier referential integrity and purchase caps.
- 4.8-C eight opportunity types, dimension scoring, independent confidence,
  value ranges.
- 4.8-D task router and numeric verification.
- 4.8-E front-end consistency, 4.8-F isolated test databases and end-to-end suite.

## 5. Why

The remaining work replaces the data generator, the scoring model and the advisor
contract; it cannot be finished inside one working window without shipping
half-verified code. It is scheduled phase by phase per Part 10 of the brief.
