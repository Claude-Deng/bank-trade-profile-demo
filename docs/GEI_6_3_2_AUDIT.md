# GEI 6.3.2 — Global Context & Navigation Experience — Audit

Audit performed against the working tree that became commit `<pending>` (main after `396c125`),
verified both by reading the code and by driving the running app in a real browser
(1600×1000 and 1440×650).

Scope: every assertion below is about the code on disk, not about a previous report.

## Findings

| # | Area | File / function | Current behaviour before 6.3.2 | Expected | Impact | Fix in this round | Acceptance |
|---|------|-----------------|--------------------------------|----------|--------|-------------------|------------|
| 1 | Routing | `web/v2/app.js::currentPage`, `route` | `#/search?q=…&type=…` had no branch; the hash query was folded into the path, so the request fell back to the dashboard and `q`/`type` were dropped | Separate path from query, render a real search page | Hero search was a dead end — the primary entry of a Global Intelligence product did nothing | `parseHash()` splits path/query; `renderSearchCenter()` added; `#/search` is a real route | `#/search?q=长江&type=all` renders 9 company hits |
| 2 | Country context | `renderDashboard` | Map click only printed a line of text and linked to `#/coverage`; nothing was filtered | Clicking a country scopes the whole overview and is visible | "Global Context" did not exist; every module was global | Map `onSelect` → `#/?country=XX`; all blocks read `country` from the URL | `?country=VN` → 808 enterprises, 1 country, VN-only featured, VN industries |
| 3 | KPI integrity | `/v1/intelligence/overview` | Countries KPI used the global count even under a country scope; risk total omitted legal cases and penalties; IP KPI omitted licences | Every KPI shows its own scope and its own arithmetic, with a note | Two numbers on the same page contradicted each other | `country ? cov.country_count : global`; `risk = legal + regulatory + cases + penalties`; licences shown as a sibling figure | VN: countries = 1, risk = 2,840, IP 2,380 + "另有 1,417 项许可" |
| 4 | Coverage page | `renderCoverage` | Read `r.country` / `r.country_name`; payload returns `code` / `label`, so the table rendered blank cells; only CN/VN were meaningful | One row per covered country with all seven data families | Homepage claimed 12 countries, the coverage page could not show them | Renderer reads `code` / `label` / `people` / `relations` / `events` / `ip` / `licences` / `trade_records`; row click opens the enterprise list for that country | 12 rows, VN 808 / 2,455 / 1,327 / 7,372 / 2,380 / 1,417 / 21,634 |
| 5 | Industry vocabulary | `gti/industries.py` (new) | Industries were raw strings from two countries, mixed zh/en/vi inside one UI, and `Giày dép` never matched its key because of Unicode composition | One canonical key per industry with zh/en/vi labels and a raw-name map | "Industry" filter could not be shared between overview, list and coverage | New module: 18 canonical industries, `RAW_TO_KEY`, NFC-normalised lookup, `labels()` | `Giày dép → footwear`; overview and list return `industry_label.key` |
| 6 | Enterprise register | `gti/api.py::v1_entities`, `gti/repo.py::list_entities` | Defaulted to `country="VN"` (a demo habit leaking into the product) and had no industry-key filter | Default to the whole dataset; filters and sort driven by the URL | A "Global Enterprise Intelligence" product opened on one country | Default `country=None`; `industry_key` filter; `industry_label` in the payload; facets carry canonical labels | No-arg call returns 1,138; `industry_key=electronics` returns 111 |
| 7 | Featured ranking | `overview_api._featured/_score_row` | Every enterprise scored 6/6 dimensions; the eight cards were all CN; the ordering was effectively arbitrary | An explainable, differentiating completeness score, never sorted by trade value | "Featured" looked like a fixed list and could not survive scrutiny | Eight capped dimensions with exponential scaling, `score/band/reasons` in the payload, cards show score and reasons | Global scores 51/49/48/48/47…; VN scope returns VN enterprises only |
| 8 | Relationship evidence | `relationship_highlights` | Every edge carried `weight = 0.7` (a constant), no share, no direction | Type, direction and share where known; "not provided" otherwise | A constant dressed up as a strength score | Payload now exposes `relation_type`, `direction`, `share_pct` (nullable), `cross_border`; UI prints "未提供" when null | Edge rows read "股东 · out · 未提供" instead of "0.70" |
| 9 | Event evidence | `#/risk`, `#/` | Rows linked to the enterprise but there was no event detail anywhere | One event detail, reusable from the overview, the register and the risk centre | Users could see a risk but never its evidence | `GET /v1/intelligence/events/{id}` + `openEvent()` drawer (title, entity, date, category, severity, amount, status, evidence number, provenance) | Event drawer opens from the overview and shows the source as synthetic |
| 10 | Navigation scrolling | `web/v2/app.css` `.rail` | The rail was a single scrolling column; with every group expanded at 650px height the footer could push the nav, and the last item could leave the viewport | Brand / nav / version zones; nav scrolls on its own; active item always revealed | The bottom of the menu was unreachable on small laptop screens | `.rail` flex column, `.rail nav{flex:1;min-height:0;overflow-y:auto}`, `.spacer{display:none}`, `active.scrollIntoView({block:"nearest"})` | At 1440×650 with all groups open: nav scrollHeight 522 > client 496, last item "数据覆盖" visible after scroll |
| 11 | Map accessibility | `web/v2/charts.js::map` | Country dots were `<circle>` with a click handler only — no focus, no keyboard, no label | Reachable by keyboard, announced, selected state exposed | The main "Global Context" control was mouse-only | `tabindex=0`, `role=button`, `aria-label`, `aria-pressed`, Enter/Space handler, visible selected ring | Dots are focusable and toggle scope with Enter |
| 12 | Language consistency | `gti/overview_api.py` | Country labels fell back to English for SE/TW (e.g. "Sweden" inside a Chinese UI); industries mixed languages | zh/en/vi with a fallback, never a mixed list | The interface read as half-translated | `_COUNTRY_ZH` / `_COUNTRY_VI` fallbacks; canonical industry labels used everywhere | Chinese coverage page shows 瑞典 / 中国台湾; industry rows show 电子 / 食品加工 |

## Items deliberately left open

- **Search result quality** — `/v1/search/all` returns substring matches without ranking
  (the task asks for a closed loop, not a relevance model). Counts are shown per group, so
  the absence of ranking is visible rather than hidden.
- **Country scope is not a global permanent filter** — the scope lives in the URL of the
  page that owns it. Trade, coverage and enterprise pages accept `country` explicitly; the
  risk centre accepts it on its overview endpoint but its sub-pages still list globally.
  Making the whole product sticky would have changed every endpoint's contract, which this
  round avoids on purpose.
- **Map label collision** — European markers (SE/DE/IT/NL) still overlap at 1600px. Keyboard
  access and selection are fixed; the label layout is not.
- **Industry distribution** — canonical labels exist for all 18 keys, but VN companies whose
  free-text industry has no mapping still display their raw value (by design, no guessing).
- **Monitoring** — "Enterprise updates / risk alerts / relationship changes" remain snapshots
  of existing events, not a live feed; the product text says so.
