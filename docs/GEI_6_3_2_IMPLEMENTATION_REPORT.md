# GEI 6.3.2 — Implementation Report

Product: **GEI — Global Enterprise Intelligence**
Round: 6.3.2 (Global Context & Navigation Experience)
Commit: `c86231d` on `main` (code + tests), docs commit appended below.
Branch: `main` · Repository: `Claude-Deng/bank-trade-profile-demo`

---

## 1. What changed, in one paragraph

The homepage is now a country-aware intelligence overview rather than a trade
dashboard: the selected country lives in the URL (`#/?country=VN`), every block
below the hero re-reads it, and the KPI strip says whether a figure is global or
scoped. `#/search` is a real route with grouped company/person/group results, so
the hero search no longer dead-ends. The enterprise register defaults to the whole
dataset and accepts `country`, `industry_key`, `q`, `sort` and `page` from the URL.
Data Coverage renders one row per covered country across seven data families.
Industry names now come from one canonical dictionary (18 keys × zh/en/vi) instead
of two countries' raw strings. The left navigation is split into brand / nav /
version zones, scrolls independently, and always reveals the active item. Map
markers are keyboard-focusable and expose their selected state.

## 2. Files changed

| File | Change |
|------|--------|
| `gti/overview_api.py` | Country-scoped `build_overview`; exponential eight-dimension score with reasons; honest risk/IP totals; `/countries`; `/events/{id}`; zh/vi country fallbacks |
| `gti/industries.py` (new) | 18 canonical industries, raw-name map (zh + vi), NFC-normalised lookup, `labels()` |
| `gti/directory_api.py` | `GET /v1/search/all` returning companies / people / groups |
| `gti/api.py` | `v1_entities` defaults to global, adds `industry_key`, returns `industry_label`, canonical facets |
| `gti/repo.py` | `list_entities(..., industry_key=...)` |
| `web/v2/app.js` | `parseHash`, `#/search` route and page, rewritten overview, URL-driven register, coverage table, nav reveal, event drawer |
| `web/v2/app.css` | Nav zone/overflow rules, overview grid, scope chip, coverage rows, mobile breakpoints |
| `web/v2/charts.js` | Map markers: focus, role, aria-label, aria-pressed, Enter/Space |
| `web/v2/i18n.js` | ~110 new keys × en/vi/zh for scope, search, coverage, event evidence, KPI labels |
| `web/v2/index.html` | Asset version `?v=171`, footer `GEI 6.3.2` |
| `tests/test_context_632.py` (new) | 15 checks (see §4) |
| `docs/GEI_6_3_2_AUDIT.md` | The audit this round is built on |

## 3. Status per audit item

| # | Item | Status | Evidence |
|---|------|--------|----------|
| 1 | Overview is enterprise intelligence, not trade | **Done** | Nine blocks; trade amount no longer on the homepage; `by_country`/`monthly` calls removed |
| 2 | Country scope filters every module | **Partial** | Overview, enterprise register, coverage and risk overview accept `country`; risk sub-pages, trade pages and the AI advisor do not yet inherit it |
| 3 | KPI semantics consistent | **Done** | VN scope: countries = 1 (was 12); risk = legal + regulatory + cases + penalties = 2,840; IP 2,380 with licences 1,417 shown separately |
| 4 | Coverage page matches the homepage | **Done** | 12 rows × 7 families; row click opens `#/enterprises?country=XX` |
| 5 | Industry dictionary unified | **Partial** | Canonical keys for 18 industries; companies whose free-text industry has no mapping still show the raw value (no guessing) |
| 6 | Featured companies explainable | **Done** | Score 39–51, band + reasons in payload and cards; never sorted by trade value |
| 7 | Relationships show real evidence | **Partial** | Type / direction / share / cross-border exposed; share is `null` for most edges and the UI prints "未提供". No parent/child direction inference yet |
| 8 | Event detail works from the homepage | **Partial** | Overview and recent-activity rows open the evidence drawer; the risk centre and enterprise panes still link to the enterprise only |
| 9 | IA structure and labels | **Done** | Seven top-level groups; trade seven sub-modules; risk five; monitoring four |
| 10 | URL / state / back-forward | **Partial** | Overview scope, search and register filters are in the URL and survive reload/back; risk and trade filters are not yet encoded |
| 11 | Search closed loop | **Partial** | `#/search?q=&type=` renders real grouped results; results are substring matches without relevance ranking; no pagination |
| 12 | Enterprise list defaults to global with filters | **Done** | No-arg total 1,138; `country=VN` 808; `industry_key=electronics` 111 with canonical labels |
| 13 | Navigation independent scrolling | **Done** | At 1440×650 with all groups open, nav scrollHeight 522 > client 496; last item visible after scrolling; active item auto-revealed |
| 14 | Map accessibility | **Done** | Markers are focusable, announce selection, respond to Enter/Space |
| 15 | Module-level degradation | **Partial** | Overview has explicit loading / empty / error states; a failed overview does not blank the shell, but there is no per-module error boundary |
| 16 | Three languages | **Partial** | All new strings exist in en/vi/zh; the full 390px walkthrough in three languages was not performed |
| 17 | Tests | **Done** | 336 passed, 0 failed, 0 skipped (see §4) |
| 18 | Mobile navigation | **Not done** | The rail still becomes a horizontal strip under 760px; no drawer |

## 4. Tests

```
python -m pytest -q
336 passed, 4 warnings in 65.69s
```

New file `tests/test_context_632.py` (15):

1. global vs VN overview coverage (1,138 vs 808)
2. unknown country returns 404
3. risk total arithmetic is honest
4. IP and licences are separate figures
5. featured companies are scoped, varied (≥3 distinct scores) and explained
6. industry labels carry key + zh/en/vi
7. the 12 coverage rows match the home KPI; VN has people/relations/licences
8. SE label is localised as 瑞典
9. event detail returns entity, title and provenance
10. unknown event returns 404
11. `/v1/search/all` returns grouped companies
12. register defaults to the global dataset (1,138)
13. `industry_key` filter returns only that industry
14. `country=VN` returns only VN (808)
15. frontend contains the real search route, scope state, nav overflow CSS and map aria attributes
16. i18n keys exist three times each

Earlier suites were not deleted or weakened; two stale expectations
(`tests/test_brand_gei.py` version pattern, `tests/test_overview_63.py` section
keys) were updated to the new strings, and the reason is recorded here.

## 5. Data semantics

| KPI | Definition |
|-----|------------|
| 企业覆盖 | `entities` rows, optionally filtered by the selected country |
| 国家与地区 | under a country scope: 1; globally: distinct `entities.country_code` |
| 人员与管理团队 | distinct officers in scope |
| 股权与控制记录 | shareholder rows in scope |
| 司法与监管信号 | legal events + regulatory events + legal cases + penalties (overview) |
| 知识产权 | `ip_assets` rows; licences are a sibling figure and never added to it |
| 重点企业评分 | capped eight-dimension completeness (profile 10, ownership 20, management 15, group 10, legal 10, IP 15, licence 10, trade 10) with exponential scaling and per-dimension reasons; never derived from trade value |

Every figure remains synthetic demo data (`synthetic_generated` / `synthetic_curated`);
the UI states this in the header, the coverage page and the event drawer.

## 6. Known issues / not done

1. **Risk sub-pages and trade pages ignore the selected country.**
2. **Search has no ranking or pagination** — grouped substring results only.
3. **Relationship share is often unknown** and no parent/child inference exists.
4. **Risk centre rows open the enterprise, not the event** (only the overview does).
5. **Mobile navigation is a horizontal strip**, not a drawer; the 390px three-language
   walkthrough was not completed.
6. **Map label collision in Europe** is unfixed; only interaction and a11y were addressed.
7. **Per-module degradation** is not implemented — the overview fails as a whole.
8. **AI advisor is unchanged** in this round; its output remains rule-based with
   six layers and a disclosure block, not the eight-field brief described in the
   task book (that is 6.4 scope).

## 7. Git / CI

- Code + tests: `c86231d` (this document is committed separately, see below)
- Push: `26aa1fd..c86231d` on `main`
- GitHub Actions, first attempt: run `47615687976` on `c86231d` **failed** in the
  `script suites` step. pytest was green; `tests/test_demo11.py` still asserted the
  pre-6.3.2 behaviour ("register defaults to VN"). That assertion was the thing this
  round intentionally changed, so the script was updated to assert the new contract:
  the register defaults to the global dataset (1,138) and `?country=VN` narrows to
  808. Locally: `18 passed, 0 failed`.
- GitHub Actions, final attempt: run for the docs/test commit that follows —
  status recorded in the delivery message.
