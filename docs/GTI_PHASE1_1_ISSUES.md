# GTI AI V2.0 — Phase 1.1 Issues

Version: v2.0-phase1.1 · 2026-12-05 · Status vocabulary: **Fixed / Partial / Open / Not tested**

---

## 1. Fixed in this phase

| ID | Severity | Issue | Fix | Evidence |
|---|---|---|---|---|
| P0-1 | P0 | A synthetic identifier returned `verified_exact` | New tier `synthetic_exact_match`; `_score_entity` requires a trusted source for `verified_exact` | tests 03/05/13; API spot check |
| P0-2 | P0 | Five data states collapsed into one | `data_status` on every fact table, `trust_level`/`is_synthetic`/`license_scope` on sources, `synthetic` flag on identifiers | migrations 0003/0004, tests 01/02/09/10/11/15 |
| P1-1 | P1 | 10-digit identifiers collided between MY/TH/SG and VN | Patterns keyed by country; scoring requires the candidate's country to equal the entity's | test 06; identity case 11a/11b |
| P1-2 | P1 | Name similarity could reach the top tier | Names cap at `high_confidence`; `verified_exact` needs an identifier | tests 07/08, identity case 12 |
| P1-3 | P1 | Unknown or disabled country returned 500 or an empty result | `_require_country` → 404; coverage/filters validate the code | API checks `/v1/countries/XX`, `/v1/coverage?country=ZZ` |
| P1-4 | P1 | HS labels were empty for the VN dataset (chapters 25/69 and 9 missing VI labels) | Migration `0005_reference_fill` adds the chapters and labels | profile shows `Muối, đá, xi măng` / `Sản phẩm gốm sứ` |
| P2-1 | P2 | Coverage showed zeros for countries that are merely configured | Coverage returns `enabled` + "no data" note instead of a zero row | test 16, UI check U5 |
| P2-2 | P2 | "No record" rendered as `$0` | UI renders `—` plus an explanatory sentence | UI check U4 |

## 2. Partial

| Item | State | What remains |
|---|---|---|
| ERN coverage | 44 of 800 Vietnamese entities carry an ERN; all others carry MST only | Real registry data will decide whether both numbers are needed; the schema already separates them |
| FX data | 72 rows, 36 per pair, source `src_syn_fx`, modelled on SBV central rates | Replace with the real SBV series; `fx_rates.source_id` and `data_status` are in place |
| Match thresholds | 0.97 / 0.62 chosen from the synthetic set | Calibrate against a labelled sample before promising precision to a bank |
| Vietnamese copy | 122 interface strings, plus three documents | Native review of the 30 highest-risk sentences (tiers, data status, disclaimers) |
| B/L layer | Covers 55 of 800 VN entities | Widen once a real bill-of-lading feed is licensed |

## 3. Open (deliberately out of scope for Phase 1.1)

| ID | Item | Why it matters | Suggested phase |
|---|---|---|---|
| O-1 | No authentication, no tenant isolation | One deployment must serve several banks without data bleed | Phase 2 |
| O-2 | No ingestion pipeline | The platform still runs on generated data | Phase 2 |
| O-3 | v1 remains China-only by design | Acceptable while the v2 page is the demo surface | Phase 2 (or retire v1) |
| O-4 | No audit log of queries | Banks will ask who looked at which company | Phase 2 |
| O-5 | No monitoring / alerting | A data feed that stops is currently silent | Phase 3 |

## 4. Not tested

* Scale: 10⁵ entities, 4×10⁷ trade rows (needs pre-computed peer ranks, columnar store).
* Real-data edge cases: mixed currencies, missing months, duplicate B/L numbers.
* Browser matrix: Chromium only (ego browser, 1500×950); Firefox/Safari untouched.

## 5. Risks the client should know before the demo

1. **Every figure is synthetic.** The header badge says so; the data dictionary says so; any
   printed screenshot must carry the same sentence.
2. **A tier is not a credit opinion.** `verified_exact` will mean "this identifier came from a
   trusted registry", not "this company is creditworthy".
3. **Coverage is not quality.** 36 months of Vietnamese records exist per entity, but they are
   generated; the coverage page counts months, not truth.
