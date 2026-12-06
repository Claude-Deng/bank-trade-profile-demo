# GEI 6.2-A — UX / IA Audit

Date: 2026-12-06 · Scope: `web/v2` shell, router, profile tabs, directory pages, risk, monitor, advisor.
Method: read current source (`app.js`, `profile.js`, `advisor/risk/trade` routers) and drove the running app with a real browser at 1600×1000 and 390×844.

## Page inventory (verified)

| Level 1 | Level 2 / 3 | Current implementation | Main problem | Priority |
|---|---|---|---|---|
| Global Overview | — | `renderDashboard` | Trade-heavy wording, no enterprise risk/registry summaries | P1 |
| Enterprise Intelligence | Enterprise Search | `renderCompanies` | No country/industry filters, no result count, no state restore | P1 |
| | Person Search | `renderPeople` | No pagination, no disambiguation notice | P1 |
| | Group Search | `renderGroups` | No risk/trade summary in group detail | P2 |
| | Business & Trade → 7 pages | `renderTrade` | Inner `subtabs` duplicated left nav; charts lack axis labels | P0 (duplication) |
| Relationship Network | — | `renderNetwork` | No subject picker for person/group; depth only 1/2 | P1 |
| Risk & Compliance | 5 subpages | `renderRisk` | Inner `subtabs` duplicated left nav; legal events have no detail drawer | P0 (duplication) |
| AI Intelligence Advisor | — | `renderAdvisor` | Only entity cards + search; no task selection, no layered result on page | P0 |
| Monitoring Center | 4 subpages | `renderMonitor` | Inner `subtabs` duplicated left nav; empty state has no path back | P0 (duplication) |
| Data Coverage | — | `renderCoverage` | No per-category coverage matrix | P1 |
| Enterprise profile | 8 panes | `profile.js` | No true overview; graph pane existed but had no tab; trade content duplicated at top | P0 |

## P0 findings

1. **No enterprise overview window.** Default tab was `profile` (basic registration). Managers could not see identity + KPIs + recent events + relations in one place.
2. **Graph pane was unreachable.** `#tab-graph` was created and appended but not registered in `TABS`/`PANES`.
3. **Triple navigation duplication.** Risk, Monitor and Trade each rendered an inner `.subtabs` bar identical to the left submenu.
4. **Trade content mixed into the profile header.** KPI/chart grids rendered above the tabs and were moved into the trade pane, so the default view looked like a trade dashboard.

## P1 findings

- Enterprise Search: no country/industry filter, no result count, no query persistence on back.
- Person/Group detail: active left-nav mapping existed but was untested; no disambiguation badge.
- Advisor: page is a subject picker only; six-layer result lives on the report route.
- Coverage: single table, no category matrix.
- Mobile: 760px rules exist, but tab bars and wide tables need spot checks per page.

## P2 findings

- Long entity names truncate in graph labels (handled with `paint-order` halo but still ellipsised).
- Product mix card uses a single bar when a company has one HS chapter — no comparative context.
- Dashboard KPI "partner countries" note is English-only in the `common` layer (now localised).

## Data / API gaps (not UI fixable)

- No real-time monitoring feed; the monitor pages are a demo snapshot. Must keep the synthetic disclaimer.
- No person disambiguation data (same-name people cannot be split without a registry key).
- No trade record detail endpoint per record (only aggregates); record rows cannot open a drawer yet.
- No group-level legal/risk aggregate endpoint; group risk is approximated by member sums.
- Advisor `llm_used` is false without `GTI_LLM_*`; narrative is deterministic by design.
