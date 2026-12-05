# GTI AI V2.0 — Phase 1.1 Audit

**Data integrity and Vietnam intelligence foundation — what was wrong before this phase**
Version: v2.0-phase1.1 · 2026-12-05 · Scope: `demo.db`, `gti/`, `app.py`, `web/v2/`

This audit records the state of the system **before** the Phase 1.1 changes, the evidence for each
finding, and the business impact. The fixes themselves are in `GTI_PHASE1_1_IMPLEMENTATION.md`;
test evidence is in `GTI_PHASE1_1_TEST_REPORT.md`.

---

## 1. What existed at the start

| Component | State |
|---|---|
| Database | `demo.db`, 10.85 MB, 15 tables, 10 views, migrations `0000`–`0002` |
| Entities | 1,100 (China 300 synthetic, Vietnam 800 synthetic) |
| Trade records | 50,282 (CN 30,122 for 2025-01…2026-09; VN 20,160 for 2023-01…2025-12) |
| Bills of lading | 3,157 (CN 2,625, VN 532) |
| Identifiers | USCC 300, MST 800, ERN 44 — all `verification_status='verified'` |
| Sources | `src_syn_cn`, `src_syn_vn`, `src_syn_fx` — all `source_type='synthetic'` |
| API | v1 `/api/*` (CN only), v2 `/v1/*` (multi-country) |
| Front-end | v1 `web/` (CN, three languages), no v2 page |

---

## 2. Findings

### P0-1 — A synthetic identifier produced `verified_exact`

`gti/repo.py::_score_entity()` required three things before granting the top tier: the identifier
pattern matched, the identifier belonged to the same country as the entity, and
`entity_identifiers.verification_status = 'verified'`. It never asked **where the identifier came
from**.

Every identifier in the database was written by `gti/datasets/vn_demo.py` from `src_syn_vn`
(`source_type='synthetic'`, `reliability_status='synthetic'`). So for all 800 Vietnamese and 300
Chinese entities the system answered:

```
match_type: "verified_exact"
reason:     "identifier 4455003715 verified (MST, VN)"
```

The evidence line was true as data and false as a claim: no registry had verified anything. A bank
reading `verified_exact` would treat a generated number as a confirmed identity.

**Impact:** the one label the product relies on to separate "I found it" from "this is the company"
was being awarded to generated data. Blocks any real use of the tier.

### P0-2 — Five different data states collapsed into one

There was no way to express:

1. data exists,
2. data came from a named source,
3. that source supplied an identifier,
4. that identifier was verified by a reliable source,
5. the data may be used for commercial analysis.

`data_sources` had a `source_type` and a `reliability_status` column but nothing consumed them at
row level; `entities`, `trade_records`, `bl_records`, `fx_rates` had no status column at all.
`bl_records` did not even carry a `source_id`.

**Impact:** a page could show "imports from the United States, 22.7%" without any way to say that
the figure is synthesised, or that the B/L layer never covered this entity.

### P1-1 — Identifier patterns collided across countries

MY NIB, TH SSM and SG UEN are 10-digit numeric, the same shape as a Vietnamese MST. The pattern
map in `repo._patterns()` keyed by code, so the last country loaded won the pattern and could
answer for the wrong country. Fixed in Phase 1 for the resolver table, but the scoring path still
trusted any candidate that matched a pattern.

### P1-2 — Name similarity could reach the top tier

`gti/geo.py::match_type()` returned `"exact"` for a normalised-score ≥ 0.97, without an identifier.
Two companies with the same legal name (the VN dataset contains several) were therefore reported as
the same entity at the highest confidence.

### P1-3 — `/v1` accepted any country string

`/v1/countries/XX` raised `CountryConfigError` → HTTP 500; coverage and search accepted unknown or
disabled countries and silently returned empty sets, which reads as "no data for Malaysia" rather
than "Malaysia is not configured".

---

## 3. Consequences for the product

| Question a bank asks | Could the system answer it before 1.1? |
|---|---|
| Is this the company I think it is? | No — `verified_exact` was synthetic |
| Where did this number come from? | Partially — source name only, no row-level status |
| Is this missing or zero? | No — same rendering for both |
| Is this country covered? | No — configured and covered looked alike |
| Can I export this for analysis? | No — no licence/permission field at row level |

---

## 4. What Phase 1.1 had to change

1. Introduce a trust vocabulary and store it per row (`data_status`, `trust_level`,
   `license_scope`, `is_synthetic`).
2. Add a tier between "identifier matched" and "identity verified": `synthetic_exact_match`.
3. Make the resolver require a **trusted source** before returning `verified_exact`.
4. Expose status, source and match reason on every API response that carries a figure.
5. Give the front-end a page that can say all of this in Vietnamese, without a code change.
6. Keep v1 untouched and keep the demo database migratable in place.
