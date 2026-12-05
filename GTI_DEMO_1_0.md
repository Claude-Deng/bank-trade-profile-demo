# GTI Demo 1.0 — Frontend Transformation

**Scope**: turn the Phase 1.1 Vietnam prototype into a product surface for investors and channel
partners. No rewrite, no framework, no schema change, no real data.

- Status: **implemented**, pending final review
- Default language: **English** (VI / ZH available in the header)
- Entry point: `http://127.0.0.1:8000/v2/`
- Dataset: `demo.db`, 1,100 entities (CN 300 + VN 800), 50,282 trade records, 3,157 B/L,
  all flagged `synthetic`

---

## 1. What changed

| Area | Before (Phase 1.1) | After (Demo 1.0) |
|---|---|---|
| Shell | single-column prototype page | dark navy rail + top bar (search, language, synthetic badge), light canvas |
| Pages | search, profile, coverage | Global Dashboard, Company Intelligence, Relationship Network, AI Intelligence Report, Data Coverage, Company register |
| Charts | none | hand-rolled SVG: corridor map, flow chart, bars, donut, network graph |
| Language | VI default, 3 languages | **EN default**, VI / ZH switchable, ~200 keys per language |
| API | `/v1/entities`, `/v1/coverage`… | + `/v1/dashboard`, `/v1/entities` (paged register), `/v1/entities/{uid}/network`, `/v1/entities/{uid}/report` |
| Prompting/AI | none | the report is **deterministic**: facts, findings, hypotheses, recommendations are computed, never generated |

## 2. Reused, not rewritten

- `app.py` v1 routes and pages (`/`, `/api/...`) — untouched
- `gti/db.py`, `gti/geo.py`, `gti/config.py`, migrations, `demo.db` — untouched
- `gti/repo.py` entity / search / coverage logic — reused; new functions added alongside
- `web/v2/` older prototype kept at `/v2/legacy` — the new shell lives in `web/v2/`

## 3. New endpoints

| Endpoint | Purpose |
|---|---|
| `GET /v1/dashboard` | KPI totals, 12 partner countries, 8 HS chapters, 45-month flow, featured companies, insight strings, tier counts |
| `GET /v1/entities?q=&country=&industry=&sort=&limit=&offset=` | company register with facets (countries, industries), capped at 200 per page |
| `GET /v1/entities/{uid}/network` | centre entity, partner countries (export/import/records/first/last), named buyers from B/L |
| `GET /v1/entities/{uid}/report` | verified facts, analytical findings, hypotheses, recommendations, data gaps |

All four return 404 for an unknown uid and never invent a figure: every number comes from a SQL
aggregate over `trade_records` / `bl_records`, or is omitted.

## 4. Design system

- Navy `#0B2740` rail, teal `#22A6B3` accent, warm synthetic badge `#F3E3C3`
- Type: system UI stack, numbers in tabular figures, uppercase micro-labels
- Cards, KPI strip, chips, tables, drawer-less full pages, print stylesheet for the report

## 5. Tests

Each test file is a self-contained script (no pytest dependency):

```
python tests/test_phase1_api.py     # 33 checks, 0 failed
python tests/test_identity_vi.py    # 14 cases, 0 failed
python tests/test_phase1_1.py       # 17 passed, 2 not tested (HTTP cases need GTI_BASE)
python tests/test_demo10.py         # 24 checks, 0 failed  (new in Demo 1.0)
```

Plus manual smoke on the five pages at 1600×1000 (Chrome, ego browser) in EN / VI / ZH.

## 6. Known limitations

1. Map is schematic (equirectangular projection with simplified land shapes), not cartographic.
2. No authentication, no tenant isolation — the demo is a single local instance.
3. Network graph is limited to 40 partner countries + named buyers; no pan/zoom persistence.
4. `direction` is stored as `E/I` for the legacy CN dataset and `export/import` for VN; all queries
   normalise it, but the raw column stays heterogeneous.
5. Report recommendations are rule-based sentences, not an LLM output.
6. Data coverage stops at 2025-12 (VN) and 2026-09 (CN) because the synthetic generator stops there.

## 7. Run

```
cd D:\harnessspaces\bank_demo_data
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/v2/`. `GTI_DB` overrides the database path.

## 8. Screenshots

`docs/shots/demo10/` — dashboard, company, network, report, coverage, register (English, 1600×1000).
