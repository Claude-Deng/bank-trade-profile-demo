# GTI AI V2.0 — Phase 1.1 Implementation

**What changed, file by file, and why**
Version: v2.0-phase1.1 · 2026-12-05

Everything below is additive: v1 (`/api/*`, `web/`) is unchanged, no table was dropped, no fact row
was rewritten. The demo database was migrated in place (`0003` → `0005`), with automatic backups.

---

## 1. Migrations

| Version | File | Effect |
|---|---|---|
| `0003_trust` | `gti/migrations/0003_trust.py` | Adds `data_sources.is_synthetic/trust_level/identity_evidence/license_scope/coverage_from/coverage_to`; `entities.data_status/identity_status`; `trade_records.data_status`; `bl_records.source_id/data_status`; `buyers.country_code/data_status`; `fx_rates.source_id/data_status`; `entity_identifiers.synthetic`. Backfills existing rows as synthetic. |
| `0004_identity_backfill` | `gti/migrations/0004_identity_backfill.py` | Recomputes `entities.identity_status` from identifier trust flags (`verified` / `synthetic_match` / `unverified` / `none`). Needed because `0003` derived the status before flagging identifiers. `0003` fixed at source too; this migration makes both orders safe. |
| `0005_reference_fill` | `gti/migrations/0005_reference_fill.py` | Adds HS chapters 25 and 69 and fills the missing Vietnamese chapter labels, so `v_hs_structure.label` is never empty for the VN dataset. |

Backups written by the runner: `backups/demo-20261205-122707.db`, `…-122720.db`, `…-123719.db`.

Result on `demo.db`:

```
entities.data_status      synthetic 1100
entities.identity_status  synthetic_match 1100 | verified 0
trade_records.data_status synthetic 50,282
bl_records.data_status    synthetic 3,157
fx_rates.data_status      synthetic 72
```

## 2. Identity tiers

`gti/geo.py`

```python
MATCH_TIERS = ("verified_exact", "synthetic_exact_match",
               "high_confidence", "possible_match", "unverified")
```

* A **name** can never exceed `high_confidence` (0.97 similarity is still a name).
* An **identifier** match returns `verified_exact` only when the issuing source is trusted;
  otherwise `synthetic_exact_match`.
* `TIER_RANK` gives the API a stable sort order.

`gti/repo.py`

* `_source_trust(conn)` loads `is_synthetic` / `trust_level` per `source_id`.
* `_trusted(source)` is true only for `source_verified` / `identity_verified` with `is_synthetic = 0`.
* `_score_entity()` now needs **identifier + same country + verified + trusted source** for
  `verified_exact`; synthetic sources fall to `synthetic_exact_match` with the reason
  `identifier matched, but the source is synthetic`.
* Every hit carries `explain_match`: `reason`, `identifier_verified`, `source_verified`,
  `is_synthetic`, `query_type`.

## 3. Search API

`GET /v1/entities/search`

| Parameter | Meaning |
|---|---|
| `q` | name, tax code or English name |
| `country` | ISO-2 filter (validated; unknown → 404) |
| `query_type` | `legal_name` / `native_name` / `english_name` / `tax_id` / `alias` |
| `match_type` | one of the five tiers |
| `limit` / `offset` | pagination, default 10 / 0 |

Response: `items`, `total`, `count`, `limit`, `offset`, `query_type`, `match_type`, `tiers`.

Each item exposes `data_status`, `identity_status`, `match_type`, `score`, `explain_match` and the
primary `identifiers` (MST/USCC), so a result row can show *why* it is ranked where it is.

## 4. Profile API

`GET /v1/entities/{uid}` adds:

* `data_status`, `identity_status`
* `products[]` — top HS chapters with `label` (Vietnamese), `label_en`, `share_pct`
* `partners[]` — top countries with `country_code`, `label`, `label_en`, `share_pct`
* `sources[]` — every source behind the entity, with `trust_level`, `is_synthetic`,
  `license_scope`, record counts and what it was used for

`GET /v1/entities/{uid}/shipments` (Phase 1.1 addition) returns buyers, lanes and recent B/L, or an
empty structure when the evidence layer does not cover the entity.

## 5. Coverage API

`GET /v1/coverage` now answers the question the page actually asks:

* per country: `enabled`, `data_status` distribution, `trade_records`, `first_month`, `last_month`,
  `bl_records`, `sources[]`, `note`
* global `tiers`: `verified`, `synthetic_match`, `unverified`, `none`

A configured-but-empty country (MY, TH, ID, PH, SG) returns its configuration **and** the fact that
it holds no data, instead of a zero row.

## 6. Vietnam-first front-end (new, independent of v1)

`web/v2/` — `index.html`, `v2.css`, `v2.js`. Mounted at `/v2/` from `app.py`; v1 stays at `/`.

* Default language Vietnamese, switchable to EN / 中文 (one dictionary, three languages).
* Search screen: one input, country selector, example chips, three-point explainer.
* Result list: match tier, data status and primary identifier on every row; paginated.
* Profile: identity card (MST + tier + data status), exports/imports, product mix, partners,
  source cards, shipments; every empty figure renders `—` with a sentence, never `0`.
* Coverage screen: what is configured, what is covered, what is estimated.
* A permanent header badge: *Dữ liệu tổng hợp · chỉ để trình diễn*.

## 7. Compatibility

* v1 `/api/*` unchanged in shape and still China-only (`V1_COUNTRY = "CN"`).
* v2 endpoints are additive; existing v2 response keys kept, new keys added.
* `scripts/migrate.py` stays the only writer of schema; it backs up non-empty files only.

## 8. Files touched

```
gti/migrations/0003_trust.py            new
gti/migrations/0004_identity_backfill.py new
gti/migrations/0005_reference_fill.py   new
gti/geo.py                              tiers, MATCH_TIERS, identifier_match
gti/repo.py                             trust, explain_match, pagination, labels, shipments
gti/api.py                              search params, coverage, shipments route
app.py                                  /v2 mount
web/v2/index.html, v2.css, v2.js        new
tests/test_phase1_1.py                  extended to 19 cases
docs/GTI_PHASE1_1_*.md                  this set
```
