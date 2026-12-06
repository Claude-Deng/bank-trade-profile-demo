# GEI 6.3.3.1 — Navigation History & Rendering Stability · Audit

Audited against `main` at `666bc5e` (the 6.3.3 delivery), by reading the code that
actually renders the shell and the router, and by driving it in Chromium.

## 1. Confirmed defects

| # | Area | Location | Observed | Root cause | Fix | Impact |
|---|------|----------|----------|------------|-----|--------|
| N1 | Second DOM build on the company page | `web/v2/app.js::renderCompany` (before: `view.innerHTML = skeleton`, then `view.innerHTML = identityHtml + <div id="ent-panes">`) | The first skeleton was destroyed and the whole page written a second time before `mount` ran | Identity and panes were produced as one HTML string only after the entity request resolved | The skeleton now owns `#ent-identity` and `#ent-panes`; the entity response writes only `#ent-identity.innerHTML`; `mount` clears the pane placeholder and appends the real tabs/panes in the same tick | One layout, no `#view` replacement after first paint |
| N2 | Tab history not restored | `web/v2/profile.js::applyTab` pushes `{tab:id}`; `web/v2/app.js` only listens to `hashchange` | `pushState` does not fire `hashchange`, so browser Back/Forward changed the URL but kept the old tab | No `popstate` listener; tab state not tied to the entity | `pushState({tab, entity})` plus a `popstate` handler that calls `__applyEntityTab(tab,false)` when the URL is the same entity, otherwise `route()` | URL and active tab stay in sync without re-rendering the profile |
| N3 | Network return path typed only | `profile.js::graphPane` → `#/network/{uid}?from=graph`; `app.js::renderNetwork` → `from === "trade" ? trade : graph` | Returning always went to graph because the source tab was never encoded | `from` expressed a page family, not the source tab | Graph link emits `returnTo=<encoded #/entity/{uid}/graph>`; `networkBackTarget()` validates the target (same uid, known tab, internal hash) and falls back to graph; `from` kept for older links | Trade network → back returns to the exact source tab, no cross-entity jump |
| N4 | `__companyAfter` never invoked | `app.js::renderCompany` defines it; `profile.js` never calls it | The market-intelligence block under the trade tab was never loaded after the 6.3.3 refactor | Call site was lost when the old post-mount code was removed | `applyTab("trade")` schedules `__companyAfter()` once (`intelDone` guard) | `#market-intel` renders five cards on first trade activation, no duplicate requests |
| N5 | Mobile tab strip wrapped | `profile.js::injectStyles` had `.etabs{flex-wrap:wrap}` injected after the stylesheet | At 390 px the ten tabs stacked into several rows and pushed content | Inline style block overrides the stylesheet | `flex-wrap:nowrap; overflow-x:auto` in the injected block, `.etab{flex:0 0 auto}` | One scrollable tab row at 390 px |
| N6 | Placeholder panes could survive | `profile.js::mount` appended to `#ent-panes` | The first-paint placeholder tabs/card could remain under the real panes | Append without clearing | `body.innerHTML = ""` before appending | Exactly one `.etabs` and ten `.tab-pane` nodes |

## 2. Checked and found sound

- `parseHash()` / `currentPage()` split path and query correctly; `#/entity/{uid}/graph` is parsed as uid + tab.
- `ROUTE_SEQ` guard in `renderCompany` and `cseq` + `AbortController` in `renderCompanies` already drop stale responses (race re-tested under 300 ms latency).
- Scroll memory is a per-hash map (`gti.scroll`), not the single-slot version; restored at rAF + 120 ms + 320 ms.
- `renderNav` updates in place when `lang|active|open` did not change.
- Entity corporate graph is a static SVG (no zoom/selection state), so there is no graph interaction state to restore there; the trade network graph keeps its own zoom controls, which reset on entry by design.

## 3. Not changed / remaining risks

- Risk and trade sub-page filters are URL-backed, but an open drawer is not restored by a deep link.
- Internal scroll containers (graph side panel, drawer body) are not captured separately; only `window.scrollY` is restored.
- Language switching still reloads the page; the reload restores URL (including tab) but not scroll.
- 768 / 1280 / 1366 widths were measured for overflow only (no screenshot review of every pane).
