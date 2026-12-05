# GTI 4.8-B — Unified Intelligence Engine & Output Consistency

Baseline: `a1710f8` (4.8-A.1). This change introduces one deterministic engine
that produces every company number the product shows. No new data source, no
LLM dependency, no front-end rewrite.

## 1. What was merged

| Before | After |
| --- | --- |
| `gti/opportunity_engine.py` scored 4 opportunity types with fixed `product=80` / `readiness=60` | `gti/engines/engine.py` scores **13 families** from computed dimensions |
| `gti/peer_intel.py` exposed peers per HS6 with mixed window rules | engine calls it once, passes one window/country down |
| `gti/advisor.py` had one template | engine emits **5 advisor tasks** from the same facts |
| API `/v1/opportunities-v2`, `/v1/advisor` computed separately | new `/v1/intelligence/{uid}` returns everything from one build |

Legacy endpoints and modules are kept unchanged for compatibility; they are no
longer the source of truth for the new surface.

## 2. Package layout

```
gti/engines/__init__.py   dataclasses (Context, Profile, MarketView, PeerGroup,
                          Opportunity, AdvisorTask), SCHEMA_VERSION="gti-4.8b"
gti/engines/scoring.py    WEIGHTS, CONF_WEIGHTS, combine(), confidence(), band()
gti/engines/engine.py     build(conn, uid, months=18) — the only pipeline
tests/test_engines_48b.py 20 behavioural tests
```

### Score dimensions (independent, 0–100)

`demand 0.22 · growth 0.14 · peer 0.14 · product 0.12 · buyer 0.16 ·
readiness 0.12 · competition 0.10` — missing dimensions are dropped and the
remaining weights are renormalised, which is why a thin market cannot inherit a
high score from one strong dimension.

### Confidence (independent of score)

`completeness 0.34 · peer_strength 0.26 · provenance 0.22 · evidence 0.18`
with HS provenance factors `source_verified 1.00 / transformed 0.94 /
synthetic_inferred 0.78 / unknown 0.45`. Bands: `high ≥ 0.66`, `medium ≥ 0.50`.

## 3. Opportunity families (13)

`export_expansion`, `market_entry`, `buyer_acquisition`, `buyer_diversification`,
`buyer_replacement`, `supplier_substitution`, `supplier_consolidation`,
`product_opportunity`, `unserved_demand`, `peer_white_space`, `competitor_gap`,
`underpenetrated_market`, `buyer_concentration` (risk-flavoured), plus the
weak-signal fallback that is *not* emitted when evidence is missing.

Each opportunity carries `score`, `confidence`, `band`, `evidence` (the
dimensions actually used), `gaps` and `rule` so the UI can explain it.

## 4. Window and provenance

* One window per build: `months` (default 18) anchored on the company's own last
  month; `context.start_month` / `end_month` are returned and reused by every
  downstream calculation.
* `profile` is window-scoped; `lifetime` reports all-history totals so the
  numbers still reconcile with the relations layer (`lifetime.export_usd ==
  relations.coverage.export_usd`).
* `provenance.hs` is derived from `trade_records.hs_code_status`; synthetic
  demand rows stay `synthetic_generated`.

## 5. Endpoint

```
GET /v1/intelligence/{uid}?months=18
→ { schema, engine, context, company, window, profile, lifetime, markets,
    peers, opportunities, advisor, gaps, provenance, counts }
```

404 for unknown uid; `months` clamped to 6–36.

## 6. Tests (actually executed)

```
tests/test_engines_48b.py .... 20 passed
scripts/run_tests.ps1 ........ 17 suites, all passed
```

Coverage of the new suite: schema, unknown uid, window shape, profile ↔
relations reconciliation, market export/share sums, sort order, peer
self-exclusion, score/confidence ranges and band mapping, duplicate keys,
no-data company, CN company, determinism, counts, five advisor tasks with five
sections, advisor reusing profile totals, provenance presence, demand ≤ market
total, peer presence.

## 7. Verified examples (demo.db, 18-month window)

| Company | Markets | Opportunities | Window export |
| --- | --- | --- | --- |
| CORE01 | 9 | 18 | 23,486,568.44 |
| CORE04 | 8 | 12 | 19,092,197.73 |
| CORE08 | 0 | 0 | 0 |
| cn-e0260 | 12 | 9 | 16,181,033.93 |

## 8. Not done in this slice

1. The web UI still reads the legacy endpoints; switching `renderCompany()`
   to `/v1/intelligence` is the next front-end task.
2. `gti/opportunity_engine.py` and `gti/advisor.py` remain as compatibility
   shims; removing them is safe once the UI is switched.
3. `buyer_replacement` needs purchase recency per buyer, which the synthetic
   matrix does not yet carry; the rule is present but currently only fires when
   a named buyer disappears from the window.
