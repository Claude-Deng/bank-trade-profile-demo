# GEI 6.3.3.1 — Navigation History & Rendering Stability · Implementation Report

Branch `main` · base `666bc5e` · commit see §16 · 2026-12-06

## 1. Fixed problems

1. Company page built its DOM twice (skeleton written, then the whole page written again).
2. Entity tabs used `pushState` but nothing handled `popstate`, so Back/Forward changed the URL without changing the tab.
3. Graph → trade network → Back lost the graph tab (only a page-family flag was carried).
4. `window.__companyAfter` was defined but never called, so market intelligence never loaded after the 6.3.3 render refactor.
5. Mobile tab strip wrapped into several rows (inline style block overrode the stylesheet).
6. First-paint pane placeholder could survive next to the real panes.

## 2. Root causes

| # | Cause |
|---|-------|
| 1 | `renderCompany` wrote `view.innerHTML` twice: once for the skeleton, once for identity + an empty `#ent-panes`. |
| 2 | Tabs pushed `{tab:id}` while the router only listened to `hashchange`; `pushState` never fires it. |
| 3 | The graph link passed `from=graph` (a page family), not the source tab. |
| 4 | The call site of `__companyAfter` disappeared when the post-mount trade markup was removed. |
| 5 | `.etabs{flex-wrap:wrap}` was injected by `profile.js::injectStyles`, after the stylesheet. |
| 6 | `mount` appended tabs/panes into a container that still held the skeleton placeholder. |

## 3. Files changed

- `web/v2/app.js` — company shell, identity fill, `popstate`, `networkBackTarget`, returnTo plumbing.
- `web/v2/profile.js` — placeholder reset, tab history state, trade activation hooks, returnTo link, injected tab CSS.
- `web/v2/app.css` — tab strip flex rule (mobile + desktop).
- `web/v2/index.html` — asset version `?v=180`.
- `tests/test_ux_633.py` — updated contracts.
- `tests/test_nav_6331.py` — new, 10 structural checks.
- `docs/GEI_6_3_3_1_UX_AUDIT.md`, this report, `docs/shots/gei6331/`.

## 4. Main changes per file

**app.js**
- `companySkeleton()` now returns `<div id="ent-identity">…</div><div id="ent-panes">…</div>`.
- `renderCompany`: after the entity response, `document.getElementById("ent-identity").innerHTML = identityHtml` (no `#view` rewrite; the old full rewrite survives only as a no-host fallback).
- `networkBackTarget(uid, from, returnTo)` and `renderNetwork(view, uid, from, returnTo)`.
- `ENTITY_TABS` whitelist, `popstate` handler.
- Route passes `qs.get("returnTo")`.

**profile.js**
- `mount`: `body.innerHTML = ""` before appending the real tab strip and panes.
- `applyTab`: `history.pushState({ tab: id, entity: uid }, …)`, and on `trade` schedules `__companyCharts()` + `__companyAfter()`.
- `graphPane`: trade link now `#/network/{uid}?from=graph&returnTo=<encoded #/entity/{uid}/graph>`.
- `injectStyles`: `.etabs{flex-wrap:nowrap;overflow-x:auto}`, `.etab{flex:0 0 auto}`.

## 5. Navigation state management

- `navigateTo()` is not introduced as a new router; the existing `route()` remains the single renderer.
- Tab transitions inside one entity are handled by `__applyEntityTab(tab, push)`; `push` is true only for user clicks.
- `popstate` decides: same entity + known tab → restore tab in place; otherwise → `route()`.
- Programmatic navigation still uses `location.hash` (fires `hashchange`); tab clicks use `pushState` (no `hashchange`) and update the URL themselves.
- `ROUTE_SEQ` still guards page-level renders; `__ENTITY_TOKEN` guards profile DOM writes.

## 6. returnTo: save / validate / fallback

- Produced only in `graphPane`: `returnTo = encodeURIComponent("#/entity/" + uid + "/graph")`.
- Validated in `networkBackTarget`:
  - `decodeURIComponent` inside `try/catch` (malformed → fallback);
  - must start with `#/entity/{current uid}/`;
  - tab must be in `ENTITY_TABS`;
  - result is always a hash, never an external URL.
- Fallbacks: `from=trade` → `#/entity/{uid}/trade`; otherwise `#/entity/{uid}/graph`.
- A `returnTo` pointing at a different company (tested with `cn-e0108`) is rejected and falls back to the current company's graph tab.

## 7. Company render lifecycle

1. `renderCompany` paints the shell once (`#ent-identity` skeleton, `#ent-panes` placeholder).
2. `entities`, `relations`, `events` load in parallel.
3. Identity is written into `#ent-identity` only.
4. `GTIProfile.mount` clears the placeholder and appends the 10 tabs + 10 panes with per-pane skeletons.
5. The eleven detail requests resolve; each pane is filled in place.
6. Charts initialise lazily from existing containers (`#ov-flow`, `#ov-bars`, `#eflow`, `#eprods`).
7. Tab clicks toggle visibility only.

## 8. Market intelligence callback

`window.__companyAfter` is now invoked from `applyTab("trade")` (rAF), guarded by `intelDone` so it runs once per company mount. Verified: five `#market-intel .card` nodes after the first trade activation; returning to trade later reuses the rendered block.

## 9. Async race handling

- Company: `__ENTITY_TOKEN` + `samePage()` (token, route prefix, uid) before every DOM write.
- List: `cseq` sequence + `AbortController`; stale responses return early.
- Network search: same sequence guard; search results cannot be overwritten by an older query.
- Browser test with 300 ms latency: A → B → C rapid navigation ended on C's identity, C's pane data, no A/B names in the DOM.

## 10. Scroll restoration

- `history.scrollRestoration = "manual"`.
- `sessionStorage["gti.scroll"]` is a map keyed by hash (max 30 entries); `restoreScroll` reads `map[location.hash]`.
- Restored three times: rAF, 120 ms, 320 ms, so late chart layout cannot pull the page away.
- Verified in 6.3.3: `?country=VN&page=2` at scroll 600 → entity → Back → same URL, 25 rows, 600 px.

## 11. Browser test results

Chromium (ego), `?v=180`, 1440×900 unless noted.

| Scenario | Result |
|---|---|
| First paint 120 ms | 10 tabs, 10 panes, identity host present, no full-page loader |
| Settled | 10 panes, overview series drawn, 27 resource entries |
| Tab clicks ownership → graph → trade | URL + active tab follow; resources stay 27 (no refetch); market intel = 5 cards |
| Back ×2 / Forward ×1 | graph, ownership, graph; tab and URL agree; panes and resources unchanged |
| Graph → trade network → Back button | `#/entity/vn-core-01/graph`, graph tab active |
| Malicious `returnTo` to another uid | rejected → own graph tab |
| Direct `#/network/{uid}` (no returnTo) | Back → `#/entity/{uid}/graph` |
| Race A→B→C under 300 ms latency | final page C; no A/B content; identity rendered |
| Viewports 1366/1280/768/390 | no horizontal overflow (`scrollWidth == clientWidth`), 10 tabs |
| Language switch zh→en on `#/entity/{uid}/ownership` | same URL, same tab |
| Mobile tab strip (390) | single scrollable row |

## 12. Automated tests

- Full suite: `359 passed` (13 UX guard rails + 10 new navigation checks + existing 336).
- `tests/test_nav_6331.py` pins: identity/pane hosts, in-place identity fill, placeholder reset, tab state carrying the entity, `popstate` restoring without `route()`, encoded returnTo, whitelist + validation + fallback, cross-entity rejection, market-intel single call, `ENTITY_TABS`.

## 13. GitHub Actions

Run `47622954504` on `ca61774` (branch `main`): **success**.

## 14. Unresolved / partial

- Open drawers (event, licence, shareholder) are not restored by a deep link or Back.
- Internal scroll containers are not captured separately (only `window.scrollY`).
- Language switch still reloads the page; URL and tab survive, scroll does not.
- Risk and trade sub-page filter state is URL-backed, but a drawer is not.
- Entity corporate graph is static SVG → no zoom/selection state to restore.

## 15. Pages that still re-render whole blocks

- AI Advisor replaces its card body when the company changes (no skeleton).
- Navigation rebuilds when language, active leaf or open set changes.
- Risk / trade sub-page switches re-render their page body (intentional, same route).
- Global Overview rebuilds on country/industry change (not part of this task).

## 16. Commit

- Implementation commit: `ca61774` — `fix(gei-6.3.3.1): single-pass company DOM, tab history sync, validated returnTo`
- CI: `47622954504` success; local full suite `359 passed`.
- Base: `666bc5e`.
