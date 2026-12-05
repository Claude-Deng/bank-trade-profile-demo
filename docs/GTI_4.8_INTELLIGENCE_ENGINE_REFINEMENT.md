# GTI 4.8 — Intelligence Engine Refinement (Phase 1 audit + first fixes)

Baseline: `849f095` (4.4–4.7). This file records what was actually changed in 4.8,
not what is planned. It will be extended phase by phase.

## 1. Audit (verified against the code, not against previous reports)

| Module | Current implementation | Problem found | Status |
|---|---|---|---|
| 4.4 data | `0017_market_intelligence.py` builds demand only from months where VN already exported to that market | markets with no VN export get no demand rows; whitespace cannot distinguish "no peers, real demand" | **fixed in 4.8-A** |
| 4.4 buyers | `buyer_purchases` written in `_buyer_purchases()` | supplier linkage not validated end-to-end | **fixed in 4.8-A** |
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

## 4. Phase 4.8-A — data consistency (done)

`gti/migrations/0018_market_matrix.py` replaces the 4.4 rows with a complete matrix:

- grid: 8 markets × 26 catalogue HS6 × 18 months = **3,744 combinations**;
- rows: **16,388** origin rows, every combination has at least VN + one competitor;
- where VN exports exist, the VN row keeps the customs value and the total is
  `vn / share` (share 0.18-0.38, deterministic by hash);
- where VN does not export, the total is modelled from the market's monthly import
  mass × product weight × deterministic trend/seasonality; **1,861 combinations
  (49.7%) now carry demand with zero VN presence**, which is what makes
  "demand without peers" answerable;
- origins always sum to the market total (16,388 rows, 0 mismatches), totals are
  strictly positive, and the scenario is idempotent (deletes `gti-4.4` first);
- `buyer_purchases` rebuilt for the same scenario: **3,655 rows**, buyer must be
  located in the destination market (0 orphans, 0 cross-country), and purchases
  are capped below the market×HS×month import value (0 over-cap); corporate
  supplier links are left null instead of being invented;
- `products.product_description` filled for all **26** products, with commercial
  names for the 12 core HS6 and a generic synthetic description for the rest.

`gti/peer_intel.py::whitespace()` now unions peer markets with demand markets and
classifies A (peers + demand), B (demand only), C (peers only), D (weak).
CORE01 → CN/IN = A, AU = B; CORE04 → AU/DE/NL = A, IN = B; CORE07 → CN/AU/KR = A,
IN/NL = B.

Tests: `tests/test_data_48a.py` 12 checks (grid completeness, origin sums, VN row
equals customs for the catalogue, demand-without-VN count, positive totals,
trends in both directions, buyer referential integrity, buyer cap, catalogue,
idempotent rebuild, single scenario, whitespace A/B/C). Full runner: **16 suites,
all pass, exit 0** (test_market_intel_47 VN-customs check narrowed to the
catalogue HS6, which is the level the matrix is defined on).

## 5. Not done in this phase (explicitly)

- 4.8-B peer engine (HS hierarchy weighting, related-product evidence, competitor set).
- 4.8-C opportunity engine (8 types, score/confidence/value decomposition).
- 4.8-D advisor task router and numeric verification.
- 4.8-E frontend consistency (dashboard / company / relations / opportunity numbers).
- 4.8-F isolated test database and eight-company end-to-end.
- 4.8-A buyer/supplier referential integrity and purchase caps.
- 4.8-C eight opportunity types, dimension scoring, independent confidence,
  value ranges.
- 4.8-D task router and numeric verification.
- 4.8-E front-end consistency, 4.8-F isolated test databases and end-to-end suite.

## 5. Why

The remaining work replaces the data generator, the scoring model and the advisor
contract; it cannot be finished inside one working window without shipping
half-verified code. It is scheduled phase by phase per Part 10 of the brief.
