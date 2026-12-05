# GTI AI V2.0 — Phase 1.1 Test Report

Version: v2.0-phase1.1 · 2026-12-05 · Database: `demo.db` (migrated in place, backups kept) ·
API: `http://127.0.0.1:8000` · UI: `http://127.0.0.1:8000/v2/`

Result: **66 automated checks — 66 pass, 0 fail, 0 not tested** (plus 7 manual UI checks).

---

## 1. Automated suites

| Suite | File | Checks | Result |
|---|---|---|---|
| Phase 1.1 data integrity | `tests/test_phase1_1.py` | 19 | 19 pass |
| Vietnam identity behaviour | `tests/test_identity_vi.py` | 14 | 14 pass |
| API contract | `tests/test_phase1_api.py` | 33 | 33 pass |

Run:

```bash
python scripts/migrate.py                    # applies 0000…0005 to a fresh or existing DB
GTI_BASE=http://127.0.0.1:8000 python tests/test_phase1_1.py
python tests/test_identity_vi.py
python tests/test_phase1_api.py
```

### 1.1 Phase 1.1 data integrity (19)

| # | Case | Observed |
|---|---|---|
| 00 | Fresh database can be built by migrations alone | `done: 6 migration(s) applied` |
| 01 | `entities` has `data_status` / `identity_status` | pass |
| 02 | `data_sources` has `is_synthetic` / `trust_level` / `license_scope` | pass |
| 03 | Synthetic MST can only reach `synthetic_exact_match` | `synthetic_exact_match` |
| 04 | An unverified MST produces no exact tier | no rows |
| 05 | A verified MST from a trusted source reaches `verified_exact` | `t-ver/verified_exact` |
| 06 | Same number in another country does not match | no rows |
| 07 | Similar name never produces an exact tier | `possible_match` |
| 08 | Same/near name is not auto-merged | `t-unv,t-ver,t-syn` |
| 09 | Profile carries sources with trust | `src_test_registry / registry / is_synthetic=false` |
| 10 | Profile carries `data_status` and `identity_status` | `synthetic/none` |
| 11 | Synthetic identifiers are flagged synthetic | `[1]` |
| 12 | Search pagination `limit/offset/total` | `total=58 got=2` |
| 13 | No `verified_exact` exists in the synthetic database | `total=0` |
| 14 | Demo entity is `synthetic` + `synthetic_match` | `synthetic/synthetic_match` |
| 15 | Synthetic FX is labelled | 36 rows |
| 16 | Coverage is per country; unconfigured country has no row | `MY=None` |
| 17 | Pagination and `explain_match` on HTTP | `status=200` |
| 18 | v1 regression (CN counts, registry, VN 404, resolve) | `meta=300 / entities=300 / vn=404 / resolve=200` |

### 1.2 Vietnam identity (14)

Cases cover: exact MST, branch MST (`-001`), MST with spaces, lower-case query, diacritics vs no
diacritics, English name, alias, unknown company (empty), CN USCC queried in VN (0 hits), VN MST
queried in CN (0 hits), and "name search never yields `verified_exact`" (empty).

### 1.3 API contract (33)

v1: `/api/meta`, `/api/resolve`, `/api/entities`, `/api/entity/{id}`, `/api/drilldown`, `/api/bl`,
`/api/hypotheses`, `/api/peers` — all 200 with the expected shapes.
v2: `/v1/meta`, `/v1/countries`, `/v1/countries/VN`, `/v1/coverage`, `/v1/entities/search`
(name / MST / paging), `/v1/entities/{uid}`, 404s for unknown entity and unknown country,
`/v1/fx` valid and invalid currency, `/v1/entities/{uid}/shipments`.

## 2. Database verification

```
schema_migrations: 0000_baseline, 0001_core, 0002_reference, 0003_trust,
                   0004_identity_backfill, 0005_reference_fill
entities            1,100   data_status synthetic 1,100
identity_status     synthetic_match 1,100 | verified 0 | unverified 0 | none 0
trade_records       50,282  data_status synthetic 50,282
bl_records          3,157   data_status synthetic 3,157  source_id synthetic 3,157
fx_rates            72      data_status synthetic 72    source src_syn_fx
entity_identifiers  USCC 300 | MST 800 | ERN 44 — synthetic 1,144
```

Idempotency: running `scripts/migrate.py` twice reports `database is up to date (6 migrations)` and
writes no second backup for an unchanged database.

## 3. API spot checks

| Call | Result |
|---|---|
| `GET /v1/entities/search?q=4455003715&country=VN` | 1 item, `synthetic_exact_match`, reason `identifier matched, but the source is synthetic` |
| `GET /v1/entities/search?q=Cà phê Mekong&country=VN` | 2 items, `high_confidence`, both `synthetic` |
| `GET /v1/entities/search?q=9772327883&country=CN` | 0 items (VN MST in CN) |
| `GET /v1/entities/vn-0011` | exports $4.01M, imports $249.3K, 36 months, products `Muối, đá, xi măng` 52.8% / `Sản phẩm gốm sứ` 47.2%, partners US 22.7% / JP 21.5% … |
| `GET /v1/entities/vn-0740` | `months_with_data=0`, no `$0` accepted: UI renders `—` and "Chưa có dữ liệu thương mại" |
| `GET /v1/coverage` | CN 300/299/30,122/2,625; VN 800/560/20,160/532; MY configured, no data |
| `GET /v1/countries/XX` | 404 |
| `GET /v1/coverage?country=ZZ` | 404 |

## 4. Manual UI checks (`/v2/`, 1500×950)

| # | Check | Result |
|---|---|---|
| U1 | Default language is Vietnamese, `html lang=vi` | pass |
| U2 | Example chip runs a search, results show tier + status + MST | pass |
| U3 | Profile of a covered entity shows products and partners in Vietnamese | pass |
| U4 | Profile of an uncovered entity shows `—`, "no trade records", and a B/L note | pass |
| U5 | Coverage page states "configured is not the same as covered" and shows 0 verified / 1,100 synthetic | pass |
| U6 | Language switch to EN translates the shell, tiers and notes | pass |
| U7 | Header badge is visible on every screen: synthetic data, demonstration only | pass |

Screenshots: `docs/shots/v2-01-home-vi.png` … `v2-07-profile-en.png`.

## 5. What was not tested

* Real data ingestion (no real feed exists yet) — deliberately out of scope.
* Authentication, tenant isolation, rate limiting — not implemented.
* Performance at 10⁵+ entities — not measured in this phase.
* Native Vietnamese review of the 122 interface strings — pending client review.
