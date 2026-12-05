# GTI 5.0 — Execution Report

Baseline: `0065abd` (W3 complete). Each batch below records what changed, how it was
verified, and what is still open. Status words are used strictly:

- **Implemented & verified** — code + automated test executed in this session
- **Implemented, not independently verified** — code shipped, test missing/weak
- **Not implemented** — explicitly deferred
- **Abandoned** — decided against, with reason

---

## A1 — Market demand must not be derived from Vietnam's exports

### What was wrong

`gti/migrations/0018_market_matrix.py` wrote `import_value_usd` for the Vietnam origin as
the customs export value and made the *market total* the dependent variable:

```python
total = actual / share          # share = 0.18–0.38, derived from the same customs data
vn_row = actual
```

Demand, market size and “Vietnam share” were therefore one number in three costumes.
A company could never look small relative to its market, because the market was
constructed from what Vietnam (and this company) already shipped.

### What changed

- **`gti/market_model.py` (new)** — demand is a function of market and product only:
  `MARKET_BASE` (monthly import base per market), `MARKET_GROWTH`, `product_weight(hs6)`,
  `season()`, `trend()`, `noise()`; `demand(market, hs6, period)` returns USD;
  `cap_vn(customs, total)` returns `(vn_value, overflow)` with `MAX_VN_SHARE = 0.45`.
- **`gti/migrations/0024_market_demand_rebuild.py` (new)** — rebuilds every
  `(market, hs6, month)` combination:
  - `total = market_model.demand(...)`
  - `vn = min(customs, 0.45 × total)`, overflow recorded in `vn_overflow_usd`
  - remaining origins split by their previous weights, last row absorbs rounding
  - `customs_vn_usd` keeps the declared value so the migration is re-runnable
  - new columns: `demand_method`, `vn_overflow_usd`, `vn_origin_usd`, `customs_vn_usd`
- **`gti/consistency.py` (new)** — machine-readable cross-source checks
  (`hs_all_synthetic`, `market_origin_vs_declared`) exposed on `/v1/intelligence`
  as `consistency`; a number is never shown without saying which source produced it.
- **`tests/test_market_demand_5a.py` (new, 12 tests)** — total equals the model,
  origin sum equals total with ≥2 origins, VN share capped, totals positive,
  **changing `customs_vn_usd` by 10× does not move the market total**,
  migration idempotent, `demand_method` populated, overflow identity,
  seasonality/trend bounds, different HS6 produce different demand.
- **`tests/test_data_48a.py::test_03_vn_equals_customs`** — old assertion encoded the
  circular definition; now asserts `vn ≤ customs` and `vn == min(customs, 45% × total)`.

### Data result (demo.db)

| Metric | Before A1 | After A1 |
|---|---|---|
| Market combinations | 3,744 @ 18m | **4,992 @ 18m** |
| `SUM(import_value_usd)` | 8.02e9 | **39.72e9** |
| VN share of imports | 18–38% by construction | **max 45.0%, avg 3.3%** |
| Combinations without VN exports | 1,861 | **2,481** |
| Capped origins | 0 | **16** (overflow recorded) |
| `demand_method` | none | `modelled` (0 nulls) |

Backups: `backups/demo-20261206-011801.db` (before), `backups/demo-20261206-011920.db` (after).

### Opportunity score movement (top 1, 18-month window)

| Entity | Before A1 | After A1 |
|---|---|---|
| CORE01 | `market_expansion JP` 71.4 / high | `underpenetrated_market US` 88.7 / high |
| CORE04 | `market_expansion CN` 64.3 / high | `underpenetrated_market US` 84.2 / high |
| CORE07 | `market_expansion JP` 72.5 / high | `underpenetrated_market US` 85.5 / high |

`market_expansion` no longer leads for these three because its demand dimension was
previously fed by the company's own exports; it still appears lower in the list.
This is a genuine change in the evidence, not a bug, and is recorded here deliberately.

### Verification

```
python -m pytest tests/test_market_demand_5a.py -q      → 12 passed
python -m pytest tests/test_data_48a.py -q              → 12 passed
powershell -File scripts/run_tests.ps1                  → 19 suites, all passed
```

### Still open for A1

- Frontend badge for `consistency` is **not implemented** (API field exists; the
  company page still renders the pre-5.0 intelligence cards).
- `company_export_usd` is compared only as a subset invariant; a real
  “company share of market” still needs an explicit company-level series.
