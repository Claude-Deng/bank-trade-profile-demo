# GEI 6.3.3 — UX Continuity & Interaction Polish · Audit

Scope: current `main` HEAD. Files inspected: `web/v2/app.js`, `web/v2/profile.js`,
`web/v2/app.css`, `web/v2/index.html`, `web/v2/graph.js`, `web/v2/charts.js`,
`web/v2/viewer.js`, plus routers `gti/api.py`, `gti/profile_api.py`.

| # | Area | Where | Observed behaviour | Cause | Fix | Acceptance |
|---|------|-------|--------------------|-------|-----|------------|
| A1 | Company page first paint | `app.js::renderCompany`, `profile.js::mount` | Full-page “Loading…” card, then identity card, then tabs appear, then the old DOM is moved into the trade pane | Renderer and `mount` each wrote the page; `mount` waited for 11 requests before building tabs and moved `view.children[1..]` | `renderCompany` paints a shell (identity skeleton + `#ent-panes`); `mount` builds 10 tabs and 10 panes with skeletons synchronously, then fills them | No full-page loading card, no second layout pass, skeleton occupies final geometry |
| A2 | Tabs appear late | `profile.js::mount` | Tabs only existed after all requests resolved | `body.appendChild(tabs)` ran after `Promise.all` | Tabs and panes appended before the fan-out | Tabs visible at first paint; switching does not refetch |
| A3 | Tab switch cost | `profile.js::applyTab` | Switching a tab re-entered the router path in some flows and re-rendered the page | Tab click changed `location.hash`, `route()` re-rendered the whole entity | `applyTab` swaps panes in place and uses `pushState`; `route()` detects a tab-only change and calls `window.__applyEntityTab` | 0 extra network calls, no DOM rebuild |
| A4 | Graph → trade → back | `profile.js::graphPane` | Return button landed on `#/entity/{uid}` (overview), losing the graph tab | Hard-coded target, no origin | Trade link passes `?from=graph`; network back button returns to `#/entity/{uid}/graph` | Back lands on Corporate graph, correct highlight |
| A5 | `#/network` without uid | `app.js::route` → `renderNetwork` | Silently used `state.uid` / last localStorage uid, misleading | `parts[1] || state.uid` | Route passes `parts[1] || ""`; renderer shows an explicit company picker when empty | Deep link to `#/network` asks which company |
| A6 | Scroll after back | `app.js::saveScroll/restoreScroll` | Returning from an entity to a scrolled list reset to the top | Single-slot memory overwritten by the entity page on the way back | Per-hash map in `sessionStorage` (`gti.scroll`, max 30), restored at rAF + 120 ms + 320 ms | List returns at the same offset with filters intact |
| A7 | List refresh flicker | `app.js::renderCompanies` | Each filter change emptied `#clist`, replaced it with a loading card and lost focus | `innerHTML = loading` on every load | Keep the table, add `.is-loading`, `AbortController` + sequence guard, first load only shows the card | No flicker, focus retained, stale responses cannot overwrite |
| A8 | Nav rebuild | `app.js::renderNav` | Whole nav `innerHTML` rewritten on every render, dropping focus/scroll | Unconditional rebuild | Signature `lang|active|open`; unchanged signature only toggles `.active` and scrolls into view | Nav keeps scroll and focus; state persists |
| A9 | Ten tabs wrapped | `app.css` | The tenth tab wrapped to a second line, looking like a section title | `.etabs` allowed wrapping | `flex-wrap:nowrap; overflow-x:auto` | All ten tabs on one scrollable line |
| A10 | Version drift | `index.html`, `i18n.js` | Footer still `GEI 6.3` while the build is 6.3.3 | Manual version strings | Footer bumped; asset version pinned | Single asset version, footer matches |

Residual issues (recorded, not silently dropped):

- Browser matrix re-run covers 1440×900 and 1600×1000; 1366×768, 1280×800, 768 and 390 were not re-verified after this change.
- Risk and trade sub-page filter state still lives only in the page renderer; a deep refresh restores the sub-page and its filter but not an open detail drawer.
- AI Advisor still swaps a whole card body when the entity changes (no skeleton).
- Nav still rebuilds when the language, active leaf or open set changes (incremental update only inside an unchanged signature).
- Map label collision in Western Europe remains (unchanged from 6.3.2).
