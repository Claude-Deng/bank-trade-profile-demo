# GTI 6.0 — Stabilization Report

**Product:** GTI — Global Enterprise Intelligence
**Version:** 6.0
**Scope of this task:** CI/test environment, product positioning, data provenance, generator integrity, relationship integrity, AI advisor contract, UX verification, delivery report.
**Constraint honoured:** existing database was not rebuilt; no unrelated module was rewritten; no failing test was deleted; no claim of registry verification is made anywhere.

---

## 1. CI and test environment (Phase 1)

### Root causes found

| Symptom | Root cause |
|---|---|
| CI could not import `fastapi.testclient` | `requirements.txt` listed only 4 runtime packages; Starlette 1.10's `TestClient` requires `httpx2`, which CI installed ad hoc |
| CI Python and local Python differed | CI used 3.11, local runtime is 3.14.7 |
| `INTERNALERROR> SystemExit: 0` | `tests/test_core_consistency.py` calls `sys.exit()` at module import |
| `fixture 'tmp' not found` | `tests/test_phase1_1.py` assumed `tmp`/`conn` fixtures that never existed |

### Changes

- `requirements.txt`: bounded ranges (fastapi, uvicorn, openpyxl, pypinyin).
- New `requirements-dev.txt`: `-r requirements.txt`, `pytest>=9,<10`, `httpx2>=2.18,<3`.
- `.github/workflows/ci.yml`: Python 3.14, install dev requirements, print versions, run `scripts/migrate.py` twice (idempotency), `pytest -q`, then each of the 7 script suites.
- `conftest.py` (repo root): `pytest_ignore_collect` for script-style suites.
- `tests/conftest.py`: real `tmp` and `conn` fixtures (temporary DB + migrations + scenario build).

### Evidence

- Fresh venv `D:\Dev\temp\venv-gti` (Python 3.14.7, fastapi 0.165.2, starlette 1.10.0, httpx2 2.18.0): `/v1/meta` → 200; full pytest → **281 passed** at the time of the change.
- Empty-database migration run twice: 32 migrations applied, second run prints `database is up to date`.
- GitHub Actions execution itself was **not observed** from this workstation (no branch run visible); the workflow file is committed and the same commands pass locally.

---

## 2. Product positioning (Phase 2)

GTI is now presented as **Global Enterprise Intelligence**, not "Global Trade Intelligence".

| Module | Status in this build |
|---|---|
| Global Enterprise Overview | Implemented (dashboard, map, trade flow, product mix) |
| Company Intelligence | Implemented (7 tabs: overview, registration & ownership, people & group, risk & events, licences & IP, corporate graph, business & trade) |
| Corporate Relationship Network | Implemented (ownership / executive / subsidiary graph, trade network) |
| AI Intelligence Advisor | **Partially implemented**: rule-based six-layer analysis with optional LLM narration, no multi-turn chat |
| Opportunities | Implemented (rule-based scoring with confidence and gaps) |
| Watchlist | Implemented (browser-local) |
| Data Coverage | Implemented (per-country coverage, provenance, identity tiers) |
| Legal & Compliance | Data and pages implemented, but **synthetic**: cases/penalties are generated demo records |

Files changed: `web/v2/i18n.js` (nav, brand, hero, tabs), `web/v2/index.html` (brand line, footer), `app.py` (OpenAPI title/version/description), `README.md` (positioning + module table), legacy `web/` marked as old demo.

---

## 3. Data provenance system (Phase 3)

Allowed classifications: `official_verified`, `public_source`, `synthetic_curated`, `synthetic_generated`, `synthetic_inferred`, `unknown`.

- Migration `0032_provenance_standard` adds `source_type`, `verification_status`, `confidence`, `evidence_description`, `as_of` to entities, IP, legal cases, penalties, licences, shareholders, officers, trade records and events; backfills by `source_id` (`src_syn%` → synthetic), CORE companies → `synthetic_curated` (0.95), trade rows → `synthetic_inferred`.
- Migration `0033_provenance_normalise` clamps statuses to `verified / unverified / inferred` (plus `synthetic`) and floors confidence for inferred trade rows.
- `gti/provenance.py`: labels in three languages, `describe(row)`, `summary(conn)`; `GET /v1/provenance` returns distributions.
- UI: company overview now shows a **Data provenance** card (source type, verification status, confidence, as-of, evidence sentence).

**Honest statement:** there is **no** official-verified data in this demo. Every company, trade record, case, penalty, licence and IP item is synthetic or synthetic-inferred. Nothing in this build has been checked against a registry.

---

## 4. Generator integrity (Phase 4)

`gti/gen_deep.py` had duplicated definitions (the later `_persons/_cases/_penalties/_licenses/_title_fix` shadowed earlier ones) and a duplicate `title_fix` key.

- Removed the shadowed definitions; `build()` now calls `_title_fix()` once and `_final_titles()` once.
- `_final_titles()` now returns the real count of updated rows.
- Idempotency verified by running the generator twice on a copy: identical counts (`companies 1108, ip 3292, persons 3500, cases 727, penalties 270, licences 2042, titles 3292`), no duplicate-key errors, no row growth.
- `0030_ip_titles` normalises IP titles to "<entity name> · <type>"; double-prefixed titles = 0.
- `0031_supplier_country` fills `buyer_purchases.supplier_country` from the supplier entity.

---

## 5. Relationship integrity (Phase 5)

Audit of `entity_relations` (6,782 edges): self-loops 0, dangling sources 0, dangling targets 0, null relation types 0; types are executive 2,865 / subsidiary 2,074 / shareholder 1,843.

`gti/profile_api.py::corporate_graph` now drops unresolved endpoints and self-loops, de-duplicates by `rel_id`, sorts by weight, and adds `direction` (in/out) and `kind` (executive/subsidiary/shareholder) to every edge. Nodes must carry a uid and be `company` or `person`; no node is created from a bare name.

Trade network checked for `vn-core-01`, `vn-core-07`, `cn-e0260`: no duplicate `(source, target, kind)` edges; country edge count equals `summary.countries`; supplier edges point at `center` with direction `import`, buyer edges leave `center` with direction `export`.

New test file `tests/test_relations_integrity.py` (6 tests) covers these guarantees.

---

## 6. AI advisor contract (Phase 6)

`gti/advisor.py` now returns six layers:

1. `facts` — computed from the database, first line declares synthetic provenance;
2. `finding` — deterministic observations from the engines;
3. `risk` — evidence gaps, concentration/coverage risks, and the standing "synthetic data" risk;
4. `hyp` — hypotheses that still need validation;
5. `rec` — recommended next actions;
6. `gap` — explicit data gaps.

`disclosures` (three lines) is always returned. When `GTI_LLM_*` is configured, narration is accepted only if every number it mentions exists in the computed context; otherwise the text is discarded and a disclosure line is added (`gti/advisor.py::_llm_safe`).

UI: report page now also renders **Risks and limitations** and **Data disclosures** cards, pulled from `/advisor`.

---

## 7. Front-end verification (Phase 7)

Checked with the ego browser at 1600×1000 and 390×844:

- Dashboard (EN/ZH), company overview (ZH), registration & ownership (ZH), people & group, risk & events, licences & IP, corporate graph, business & trade;
- drawers for IP / case / penalty / licence / shareholder / executive / group member / change / event;
- person page (intro, education, career, masked ID);
- group page (members, stake, trade, risk);
- report page with risks and disclosures;
- mobile: rail collapses to a horizontal strip, KPI grid becomes two columns, tables scroll inside their cards, `document.scrollWidth == viewport width` on dashboard, company, watchlist.

No JavaScript console errors were observed on the checked pages (`window.__errs` empty).

---

## 8. Tests and delivery (Phase 8)

- Full pytest: **287 passed, 0 failed, 4 warnings** (warnings are a GBK decode warning from a subprocess in one script-style test and FastAPI `on_event` deprecation).
- Script suites (run earlier via `scripts/run_tests.ps1`): core 24, demo11 18, demo12 13, demo13 23, demo14 31, demo15 15, demo16 33 — all passing.
- New in this task: `tests/test_relations_integrity.py` (6), provenance assertions in `tests/test_deep_content_6.py`, six-layer advisor assertion in `tests/test_market_intel_47.py`.

### Known limitations (not fixed in this task)

1. **No official verification**: `official_verified` count is 0; every record is synthetic. The UI badges say so, but a reader must not treat any figure as market fact.
2. **AI Advisor is not a chatbot**: it is a deterministic rule engine plus optional single-shot LLM narration; there is no multi-turn conversation, no tool call loop.
3. **Legal/Compliance data is fabricated** (case numbers, courts, penalties) and labelled synthetic.
4. **GitHub Actions status not verified** from this machine; the workflow may still need a first run in the repository.
5. **Legacy `web/` demo** remains in the repository for reference; it is not wired into the new app.
6. Supplier identity coverage is partial: 36% of purchase rows resolve to a named supplier; the rest carry `unknown_supplier` by design.

### Commit

`feat(gti-6.0): product positioning, provenance, generator and relationship integrity, six-layer advisor`
