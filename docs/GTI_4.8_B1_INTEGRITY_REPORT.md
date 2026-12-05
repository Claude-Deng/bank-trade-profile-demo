# GTI 4.8-B.1 — Intelligence Engine Integrity & Evidence Validation

Baseline: `d72c278` (4.8-B). Scope: verification, API consistency, tests, report.
No data was generated or reshaped to make an algorithm pass; all numbers below come
from `demo.db` as it stands after `0020_buyer_attribution`.

## 1. Analysis window (PHASE 1)

`gti/engines/windows.py` — one window per request, anchored on the company's own
latest month.

- `SUPPORTED_MONTHS = (6, 12, 18, 24)`, default 18; anything else raises `ValueError`
  (API turns it into HTTP 400).
- `AnalysisWindow` exposes `reporting_country`, `months`, `start_month`, `end_month`,
  `company_latest_month`, `peer_latest_month`, `market_latest_month`,
  `buyer_latest_month`, and four `sources` entries with `available / latest_month /
  coverage_months / coverage_ratio / status`.
- Verified: `CORE01` 18 months → `2024-07..2025-12`; `cn-e0260` → `2025-04..2026-09`.
  Windows are not shared across countries with different data horizons.

## 2. Three different shares (PHASE 2)

| Metric | Scope | Function | Missing evidence |
| --- | --- | --- | --- |
| `country_origin_share` | country → market | `metrics.country_origin_share` | `status="not_computable"` |
| `company_market_share` | company → market | `metrics.company_market_share` | `value=None`, `reason="no_company_level_export_evidence"` |
| peer presence | peers → market | `metrics.peer_stats` | `peer_product_coverage_pct` reported beside the count |

`peer_product_coverage_pct` is a separate field, so "10 peers" can no longer be read as
"10 peers all trading this product". Company share is never filled with the country
number.

## 3. Buyers (PHASE 3)

`gti/engines/buyers.py` keeps two distinct relationships:

- `observed_company_buyer` — a purchase record names this company as supplier
  (`company_relationship="established"`).
- `market_buyer_candidate` — a buyer in the same market/HS6, explicitly
  `company_relationship="not_established"`; `match_level` states hs6/hs4/hs2/industry.

Concentration is computed on the company's export value and flagged `sample_based`.

**Data fix required to make "observed" real:** `0020_buyer_attribution` re-points every
synthetic purchase at the exporter that actually shipped that HS6 to that market in that
month (largest exporter wins). Before: `CORE01` had 0 observed buyers although 65
purchases existed against unrelated entities. After: `CORE01` → 65 purchases attributed,
`CORE04` → 13 observed buyers, `cn-e0260` → 5.

## 4. Suppliers (PHASE 4)

`gti/engines/suppliers.py` reports `total_import_usd`, `identified_import_usd`,
`unidentified_import_usd`, `coverage_ratio`, two shares (`identified_supplier_share_pct`
and `top_supplier_share_pct`) and `band`. Unknown import value is never distributed over
named suppliers. `CORE07`: total 11.4M, identified 8.4M, coverage ≈ 73%, `band=high`.

## 5. Scoring (PHASE 5)

`gti/engines/scoring.py`: seven dimensions (demand, growth, peer, product, buyer,
readiness, competition). Each normaliser returns `None` when its evidence is absent;
`combine()` returns `(score, score_coverage, used, missing)` and re-weights only over
available dimensions. No constant 60/80 values and no `market_total × 0.02` value.
A missing dimension is `None`, never `0`.

## 6. Confidence (PHASE 6)

Five factors: `completeness`, `evidence_directness`, `provenance`, `temporal_coverage`,
`cross_source` with weights 25/25/20/15/15; HS provenance is mapped
(`source_verified 1.0`, `transformed 0.9`, `synthetic_derived 0.8`,
`synthetic_inferred 0.55`, `unknown 0.35`). Output carries both the value and the
component breakdown; `band()` derives high/medium/low.

## 7. Opportunities (PHASE 7)

`gti/engines/rules.py` defines 13 rules (market_expansion, market_entry,
buyer_acquisition, buyer_diversification, buyer_replacement, product_expansion,
supplier_substitution, supplier_diversification, competitive_market_entry,
underpenetrated_market, buyer_concentration_risk, supplier_concentration_risk,
market_risk_warning). Every rule declares `required`, `supporting`, `missing`,
`rationale`, `actions`, `dims`; `evaluate()` emits both positive and negative
(`validation_status`) outcomes. Verified on `CORE01`: 16 opportunities across 4 types
after de-duplication.

## 8. Advisor (PHASE 8)

`gti/engines/advisor.py` builds five task views (executive_brief, market_brief,
opportunity_brief, risk_brief, company_profile) from the same result object, and
`route(question)` maps keywords to tasks. No LLM key → `llm_used=false` and the
deterministic narrative is used.

## 9. API consistency (PHASE 9)

- `GET /v1/intelligence/{uid}?months=&country=` — months ∈ {6,12,18,24} else HTTP 400
  `{"error":"unsupported_window"}`; `country` is passed into the engine, not just echoed
  (verified `months=24&country=CN` → `context.reporting_country="CN"`).
- `GET /v1/entities/{uid}/opportunities`, `/v1/advisor/{uid}?task=...` return the same
  `schema_version` / `engine_version` and the same numbers as `/v1/intelligence`.

## 10. Tests (PHASE 10)

`tests/test_engines_48b1.py` — 27 tests, all executed (not statically inspected):

- windows 6/12/18/24, company anchoring, four sources, illegal window, shift maths;
- three-share separation and `not_computable`;
- observed vs candidate buyers, named-supplier attribution, concentration flag;
- supplier coverage arithmetic and "unknown not pushed into named";
- `None` handling, coverage decreasing with missing dimensions, confidence bounds,
  unknown provenance lowering confidence;
- 13 rule specs, evidence declarations, evaluation output shape;
- five advisor tasks differing, router mapping;
- engine sections, no-trade company, audit fields, country switching, unknown uid.

Full suite (`scripts/run_tests.ps1`): **18 suites, all passed** (includes the 4.8-B
suite updated to the new contract, and the script-style API suites run against a live
server).

## 11. Status

| Item | Status |
| --- | --- |
| Window / shares / buyers / suppliers / scoring / confidence / rules / advisor | Implemented, tested |
| API months validation + country participation | Implemented, tested |
| Buyer attribution (migration `0020`) | Implemented, tested |
| Frontend consuming `/v1/intelligence` | **Not changed** — the company page still renders the 4.7 cards; the new payload is API-only |
| `gti/opportunity_engine.py`, `gti/advisor.py` legacy modules | Kept for compatibility, not retired |
| LLM narrative | Not enabled (no key configured) |

## 12. Deferred / known limits

1. Product-level peers remain HS6-only; `exact_product` is intentionally unavailable.
2. Market demand is synthetic (`provenance.demand = synthetic_generated`), so every
   demand-driven score is capped by provenance in the confidence model.
3. Buyer candidates come from the import sample, not from published buyer lists.
4. `0020` attributes purchases by "largest exporter of that HS6 to that market in that
   month"; ties are resolved deterministically but it is an inference, recorded in
   `supplier_identity_status`.
