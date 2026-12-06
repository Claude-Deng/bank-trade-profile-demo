# GEI 6.3.3 — UX Continuity & Interaction Polish · Implementation Report

Branch: `main` · Base: `2e0cae5` · Commit: `e4fa4cf` · Date: 2026-12-06

## 1. Summary

The company page no longer renders twice. It paints one stable shell — identity
skeleton, the ten tabs and ten content panes — before any request leaves the
browser, then fills those panes in place. Tab switching is local: no refetch, no
DOM rebuild. The graph → trade → back path returns to the Corporate graph tab.
`#/network` without a company now asks for one instead of reusing a stale uid.
Scroll positions are remembered per URL, the enterprise list keeps its table
while filtering, and the navigation updates in place when nothing structural
changed.

All changes are presentation and lifecycle only: no API, table, data or IA
change, and no feature was removed.

## 2. Rendering changes (`web/v2/app.js`, `web/v2/profile.js`)

- `renderCompany` now: shell first (`companySkeleton()` → identity placeholder,
  `#ent-tabs` placeholder, `#ent-panes` with skeletons), then parallel
  `entities` / `relations` / `events`, then identity content. The old page had a
  full-page loading card and then moved existing blocks into the trade pane.
- `GTIProfile.mount(view, ctx)` now builds the ten tabs and ten panes
  synchronously (`paneSkeleton` per pane, trade rendered from `ctx.tradeHtml`),
  then issues the eleven entity requests in one `Promise.all` with per-call
  fallback to `null`, checks `window.__ENTITY_TOKEN` before touching the DOM, and
  fills each pane. Tab counters are updated in place.
- Charts are initialised once, lazily, in `window.__companyCharts()` from the
  already-rendered containers (`#ov-flow`, `#ov-bars`, `#eflow`, `#eprods`).
  `window.__companyAfter()` attaches the market-intelligence viewer, so the
  trade pane no longer receives DOM after the fact.
- Skeleton styling: `.skel` shimmer, `#clist.is-loading`, `prefers-reduced-motion`
  turns the animation off.

## 3. Back path & routing (`app.js`, `profile.js`)

- `profile.js::graphPane` trade entry → `#/network/{uid}?from=graph`.
- `renderNetwork(view, uid, from)` shows `Back` → `#/entity/{uid}/graph`
  (`trade` when the origin is the trade tab).
- `route()` passes `parts[1] || ""`; an empty uid renders a company picker
  (search box + eight results) instead of reviving `state.uid`.
- Tab-only hash changes are handled by `window.__applyEntityTab`, not by a full
  `renderCompany`; tab clicks use `history.pushState`.

## 4. Stability

- Scroll: `history.scrollRestoration = "manual"`; per-hash map in
  `sessionStorage["gti.scroll"]` (max 30); restored at rAF + 120 ms + 320 ms.
  Verified: list at `?country=VN&page=2`, scroll 600 → entity → `history.back()`
  → same URL, 25 rows, `scrollY = 600`.
- Enterprise list: `cseq` sequence guard + `AbortController`, table kept during
  loads (`.is-loading`), stale responses dropped (`if (my !== cseq) return`).
- Navigation: signature check (`lang|active|open`); unchanged signature only
  moves `.active` and scrolls the item into view.
- Async safety: every post-`await` DOM write in the entity flow is guarded by
  route token, uid and container ownership.

## 5. Files

Changed: `web/v2/app.js`, `web/v2/profile.js`, `web/v2/app.css`,
`web/v2/i18n.js`, `web/v2/index.html`.
Added: `tests/test_ux_633.py`, `docs/GEI_6_3_3_UX_AUDIT.md`, this report,
`docs/shots/gei633/{01-entity-skeleton,02-entity-overview,03-entity-trade,04-network-picker}.png`.

## 6. Tests

- `pytest`: full suite result in §8 (new file adds 13 structural checks:
  shell-before-fetch, tabs-before-fan-out, tab switch without fetch,
  pushState + exposed API, route reuse, per-hash scroll, from-aware back,
  list-keeps-table, nav in-place, nowrap tabs, skeleton + reduced motion,
  picker copy in three languages, single asset version).
- Browser (Chromium via ego, 1440×900, `?v=175`):
  - first paint at 120 ms: identity present, 10 tabs, 42 skeleton bars, no
    full-page loading card;
  - settled: 10 panes, overview trend SVG drawn, skeletons cleared;
  - tab switch to Trade: 27 → 27 resource entries, `#eflow svg` = 1, hash
    `#/entity/vn-core-01/trade`, provenance note written;
  - graph → trade → back: lands on `#/entity/vn-core-01/graph`, tab highlighted;
  - `#/network` without uid: picker with search input;
  - list back: scroll restored to 600 with filters;
  - nav: at 650 px viewport, nav `scrollHeight 522 / clientHeight 496`, last
    item reachable after auto-scroll.

Not re-verified in this change: 1366×768, 1280×800, 768 and 390 widths;
cross-browser (Firefox/Safari).

## 7. Known limitations

- Detail drawers (event, licence, shareholder) are closed on navigation and not
  restored by a deep link.
- Risk and trade subsection filters are URL-restorable, but an open drawer is not.
- AI Advisor entity switch still replaces a card body without a skeleton.
- Navigation still rebuilds when language / active leaf / open set changes.
- The map's Western-Europe labels still overlap (unchanged from 6.3.2).

These are recorded in the audit and are not claimed as fixed.

## 8. Git / CI

- Branch: `main`
- Implementation commit: `e4fa4cf` — `feat(gei-6.3.3): single-pass company shell, tab-local routing, scroll memory and stable lists`
- GitHub Actions: `47621352746` (`e4fa4cf`, branch `main`) — **success**
- Local full suite: `349 passed` in 51.5 s (adds `tests/test_ux_633.py`, 13 checks)
