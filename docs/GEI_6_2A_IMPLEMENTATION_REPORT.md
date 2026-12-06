# GEI 6.2-A — Implementation Report

## 1. What was changed

- **Enterprise profile rebuilt around 10 windows** (`web/v2/profile.js`): Enterprise Overview, Company Profile, Ownership & Control, Management & Key People, Group & Related Entities, Relationship Network, Legal & Compliance, Intellectual Property, Licences & Permits, Business & Trade. Overview is the default and is addressable at `#/entity/{uid}/overview`.
- **New Enterprise Overview window** composed only from existing endpoints: identity and verification strip, eight KPIs (related companies, shareholders, key people, legal & risk events, IP, licences, trade months, partner countries), trade trend (export vs import), product mix, five most recent events, relations summary (top shareholders, key people, group members) and a link into the AI advisor. No new data is invented; empty values render `—`.
- **Relationship Network is now a real tab** and its depth control (1-hop / 2-hop) is wired inside the pane.
- **Navigation duplication removed**: Risk, Monitor and Trade no longer render inner `.subtabs`; the left submenu is the single source of navigation.
- **i18n**: added 21 keys × 3 languages for the overview window (`tab.overview`, `tab.graph`, `ov.kpi.*`, `ov.recent*`, `ov.relations*`, `ov.group.note`, `ov.ai.open`, `risk.col.*`).
- **Style stability**: overview cards are excluded from page-enter animation so KPI grids render consistently.

## 2. Mapping (old → new)

| Old | New |
|---|---|
| Company Intelligence (entity header + trade KPIs) | Enterprise Search + Enterprise Overview tab |
| Registration | Company Profile + Ownership & Control |
| People | Management & Key People (+ Person Search) |
| Group | Group & Related Entities |
| Corporate Graph (unreachable) | Relationship Network tab |
| Risk & Events | Legal & Compliance |
| Licences & IP | split into Intellectual Property and Licences & Permits |
| Trade | Business & Trade (7 subpages unchanged) |

## 3. Asset preservation

- All API routers are unchanged; only `/v1/*` reads are used.
- Trade endpoints, HS classification, partner/buyer/supplier data, graph algorithm, AI engine and provenance fields are untouched.
- No table dropped, no record rewritten; no data regenerated in this change.
- Legacy routes `#/companies`, `#/watchlist`, `#/report/{uid}`, `#/opportunities/{uid}` still resolve (NAVMAP).

## 4. What is **not** done yet (honest gaps)

- Enterprise Search / Person Search / Group Search: filters, result counts, pagination and query-state restore are **not** implemented in this change (API supports `limit/offset/q/country`, but the UI does not expose them yet).
- Advisor: still routes to the report page for the six-layer output; task selection UI not built.
- Data Coverage: category matrix not built.
- Trade record rows still have no per-record detail drawer (no record-level endpoint).
- Risk event rows on the global risk pages open the company, not an event drawer.
- Full three-language visual pass at 390px was only spot-checked on dashboard/entity/watchlist.

## 5. Tests

- New `tests/test_ia_62a.py`: 10 tests — 10-window order, overview default and content, graph tab registration, no duplicate subtabs, i18n keys ×3, directory endpoints (risk/trade/persons/groups), advisor six sections.
- Full suite: see `docs/GEI_6_2A_TEST_RESULTS.txt`.
- API checks run against the local uvicorn on `127.0.0.1:8000`.
- CI: GitHub Actions run id recorded in the final message.

## 6. Files

- `web/v2/profile.js` (overview pane, 10 tabs, chart hydration)
- `web/v2/app.js` (removed inner subtabs on risk/monitor/trade; risk table headers via i18n)
- `web/v2/i18n.js` (overview keys, risk columns)
- `web/v2/app.css` (overview card stability)
- `web/v2/index.html` (asset version → `?v=157`)
- `tests/test_ia_62a.py`
- `docs/GEI_6_2A_UX_IA_AUDIT.md`, this report
