# Agent Notes — for the next prompt round

**Audience:** whoever writes the next task prompt (ChatGPT) and the human reviewing it.
**Written by:** the coding agent that implemented Phase 1, Phase 1.1 and Demo 1.0 / 1.1.
**Repo state when written:** `main` at `926f475` — Vietnam-first dashboard, eight core stories, supplier network, data cleanup.

Read this before drafting the next brief. It records what is real, what is simulated, what broke repeatedly, and which constraints actually cost time. Keep this file updated at the end of each round — it is cheaper than rediscovering the same traps.

---

## 1. What is actually in the repo now

| Item | Value | Notes |
|---|---|---|
| Entity register | 1,138 entities (808 VN, 300 CN, 30 counterparties) | `country=VN` is the default everywhere |
| VN trade records | 21,634 rows, 2023-01 → 2025-12 | 567 of 808 VN companies have trade |
| CN trade records | 30,122 rows, 2025-01 → 2026-09 | legacy demo, kept as "a market in the global network" |
| Bill of lading | 3,157 rows; 145 of 1,138 entities covered | intentionally partial |
| Core demo companies | 8 (`CORE01`…`CORE08`) | hand-written stories in `gti/datasets/core_demo.py` |
| Named buyers | 369 | attached to counterparties and core companies |
| API | `/v1/*` (new) + `/api/*` (v1, CN-only) | v1 must keep working |
| UI | `web/v2/` (GTI), `web/` (v1) | no build step, no framework |
| Tests | 5 standalone scripts, all green | `tests/test_*.py`, need the server running |

Numbers move whenever the dataset is rebuilt. If a prompt hard-codes "1,100 entities" or "50,282 records", it is stale — read them from `/v1/meta` or `/v1/dashboard?country=GLOBAL`.

---

## 2. Real vs simulated (do not blur this in prompts)

- **All** entity names, tax codes (MST/USCC), trade values and bills of lading are synthetic. Every one is written by a script; none comes from a registry.
- Identities are flagged `data_status=synthetic` and `identity_status=synthetic_match`. A name match can never be promoted to `verified_exact` without a real identifier source — that rule is enforced in `gti/geo.py` and `gti/repo.py`.
- The map is a schematic projection with a minimal land outline. It is labelled as an illustration. Do not ask for "an accurate world map" without also allowing a GeoJSON dependency.
- Counterparty entities (buyers/suppliers abroad) are lightweight: name, country, direction, value. They are not full company profiles and must not be presented as such.

---

## 3. Known weaknesses, ranked by demo risk

1. **Background companies are random.** `gti/datasets/vn_demo.py` combines legal form + industry + Vietnamese brand word + province at random. Result: plausible names, incoherent pairs (a plastics company exporting paperboard). They survive search and industry statistics, but a journalist or a banker who clicks three of them will notice. Fix: rules-based generator (industry → HS chapters → buyer countries → consistent product words), which is the single most valuable next task.
2. **B/L coverage is thin and uneven.** 145 / 1,138 entities have any bill of lading. The narrative uses this ("no B/L is not no activity"), but the relationship graph looks empty for most companies. Fix: give the eight core companies 60–100% B/L coverage, leave most background companies at 0.
3. **Report text is templated.** `/v1/entities/{uid}/report` writes findings from fixed rules with placeholders filled from the database. No LLM, by design. The wording repeats across companies — acceptable for a demo, weak if a client reads two reports side by side.
4. **Only 36 months of Vietnamese history.** Year-on-year uses equal windows; five-year trends are impossible. Any prompt asking for "5-year CAGR" needs a different dataset first.
5. **The core stories are hand-written, so they drift.** `core_demo.py` encodes values (US share 68%, −60% month). If the background rebuild touches shared tables, re-run the story assertions in `tests/test_demo11.py`.
6. **China data is legacy-shaped.** It carries `direction` as `E/I` while Vietnam uses `export/import`, and it has its own date range. Every new query must normalise direction (`lower(direction) IN ('e','export')`). Consolidated at the repository layer, but new SQL written in a hurry will forget.

---

## 4. Traps that already cost time (keep prompts away from these)

| Trap | Symptom | Correct pattern |
|---|---|---|
| Duplicate trade rows | `count(*)` ≫ `count(distinct record_id)` | builders delete their own rows first; `record_id` has no unique index |
| Direction vocabulary | China counted as imports | `lower(direction) IN ('e','export')` / `('i','import')` |
| CSS `[hidden]` | overlays covered the whole page | `[hidden]{display:none!important}` at the top of the stylesheet |
| Hash routing + caching | edits invisible, `{value}` in the UI | `/v2` served with `Cache-Control: no-store`; assets carry `?v=N` |
| SQLite ALTER before index | `no such column` on a fresh database | new migration `0000_baseline.py` builds the v1 schema first |
| Config helpers | `AttributeError: 'str' object has no attribute 'get'` | `config.all_countries()` returns a dict → use `.values()` |
| Identifier table | `no such column: entity_id` | `entity_identifiers` is keyed by `entity_uid` |
| FX table | `no such column: month` | `fx_rates` uses `as_of` |
| B/L table | `no such column: country_code` | `bl_records` uses `origin_country` |
| Country configs | coverage 500 for DE/US/JP | unknown codes fall back to `enabled: false` |

---

## 5. Constraints worth restating in every prompt

- Do not rewrite the project, do not replace FastAPI, do not migrate the database engine, do not add React/Next or a build step.
- Do not break v1 (`web/`, `/api/*`) — it is still the fallback demo.
- Every synthetic figure stays labelled synthetic in UI, API and documents.
- Builders must be idempotent: running them twice must not double the data.
- Rebuild means "restart uvicorn" — the app caches the dashboard and peer groups in memory.
- Tests are standalone scripts, not pytest: run `python tests/test_demo11.py` with the server up.

---

## 6. Three tasks I would queue next (copy-paste briefs)

### A. Rules-based Vietnamese background generator (highest value)

> Replace the random background generator with a rules-based one. For each of the eight industries define 1–3 export product families and the HS chapters they map to, 2–4 typical buyer countries, a realistic monthly size band, a seasonality curve and a plausible entry year. Legal form and province must remain varied; names must stay fictional. Acceptance: every company's top HS chapter is consistent with its industry; buyer countries are drawn from that industry's list; `tests/test_demo11.py` still passes; the register shows no `<industry, HS chapter>` pair outside the rules table.

### B. Twelve-minute demo script with saved states

> Produce an English demo script for an investor meeting: eight beats, each with the route to open, the one number to point at, one sentence of narration, and one likely question with the answer. Also add `?demo=<beat>` deep links so the presenter can jump between beats without typing. Acceptance: a reader who has never seen the product can run the whole demo from the file; every number quoted in the script is asserted in a test.

### C. Evidence layer depth for the eight stories

> Give each core company a believable B/L footprint: 8–20 bills of lading over its lifetime, 3–8 named buyers, 2–4 suppliers, weights and ports consistent with the product family, and one story-specific evidence moment (for CORE04, the buyer that stops appearing after the −55% month). Acceptance: the network page shows both suppliers and buyers for all eight; clicking an edge opens a record or a B/L; missing amounts stay marked missing rather than zero.

---

## 7. Prompt template that has worked

1. One sentence of business intent (who watches the demo, what must be believed).
2. Hard constraints (what not to touch, what must not regress).
3. Acceptance criteria written as checkable statements, not adjectives.
4. Where the truth lives (endpoints, tables, files) so the agent verifies numbers instead of trusting the prompt.
5. What "done" means for documents and commits (which file, which branch, pushed or not).

Prompts that named a specific number ("1,100 entities") aged badly within two rounds. Prompts that named a rule ("register defaults to Vietnam, global view one click away") survived every rebuild.

---

## 8. Open questions for the prompt author

1. Should the global view become a first-class market dashboard (per-country KPIs) or stay a single "global" scope?
2. Is the demo aimed at investors (story first) or at a bank's data team (lineage first)? The two want opposite homepages.
3. Do we keep Chinese legacy data at 300 companies, or shrink it to a "market sample" of 50 once the Vietnamese background is regenerated?
