# GTI Demo 1.2 — Data Integrity & Presentation Quality

Date: 2026-12-05 · Scope: data only, no new features, no architecture change.

The goal of this round was narrow: make the demo data consistent with the stories
told on screen, and make every core-company statement provable from database rows.
No page was redesigned, no framework was added, FastAPI and SQLite are unchanged.

## 1. Files changed

| File | What changed |
|---|---|
| `gti/datasets/core_demo.py` | Taiwan supplier → `TW`, Stockholm supplier → `SE`; CORE05 Nordic market moved from `DE` to `SE`; CORE01/CORE03/CORE06 copy rewritten to match the parameters; export weights normalised so the import share is exact; B/L amounts allocated from the month's export value; reference `TW`/`SE` rows seeded; stale counterparties pruned on rebuild |
| `gti/datasets/vn_demo.py` | industry → HS chapter map, industry → market map, import only for import-side industries, brand list cleaned of province names, `--force` no longer deletes the eight CORE entities, identifiers now `verified` + `synthetic=1` (so an MST resolves to `synthetic_exact_match`, never `verified_exact`), B/L amounts allocated from the exporter's own monthly export rows |
| `gti/repo.py` | identifier lookup no longer requires `verification_status='verified'` at SQL level but uses it to decide the tier; an unverified identifier falls back to name evidence; product mix uses one direction only with shares recomputed inside that universe; dashboard chapter side computed from export/import totals |
| `web/v2/charts.js` | axis labels no longer collapse two different values into the same text (`2M`/`2M`) |
| `web/v2/index.html` | static asset version bumped to `?v=6` |
| `tests/test_core_consistency.py` | **new**: 31 assertions over `demo.db` |
| `tests/test_identity_vi.py` | fixture is now read from the database instead of a hard-coded company name |
| `tests/test_phase1_api.py` | identifier sampler accepts synthetic identifiers; search fixture uses a live name |
| `tests/test_phase1_1.py` | unchanged expectations; passes again after the tier fix |
| `GTI_DEMO_1_2.md` | this document |

## 2. Problems fixed

1. **Wrong country codes.** `Taiwan Chip Supply Ltd` was recorded as `CN`; `Nordic
   Fashion AB` was `Stockholm / DE`. Both corrected, and `TW`/`SE` added to the
   country reference table.
2. **Buyer city ≠ market.** CORE05 sold to `DE` while its concentrated buyers sat
   in Stockholm. The Nordic market is now `SE`.
3. **Copy contradicted the generator.** CORE01 said "about 3.5%/month" while the
   data grew 4.2×; CORE03 said "EU share rises from 29% to 53%" while it was
   44% → 62%; CORE06 said "new in 2025-06, seven months" while starting 2023-10.
   Copy and parameters now agree, and the numbers in the copy are asserted.
4. **Import share drifted.** CORE07 was set to 38% imports but produced 44.2%
   because export weights summed to 0.9. Weights are normalised.
5. **B/L amounts were invented.** A bill of lading could exceed the customs value
   of the month it claims to evidence. Amounts are now allocated from the
   exporter's actual monthly export row (35–88%, split across buyers).
6. **Background noise.** Random industry × HS × market combinations produced
   garments exported to Ecuador and seafood sold to landlocked markets. The
   generator is now rule-driven (see §3).
7. **Rebuild deleted core data.** `vn_demo.py --force` wiped every VN entity,
   including the eight demo companies.
8. **Duplicate rows.** `trade_records.record_id` has no unique constraint, so a
   re-run could append the same row. `CORE01` had 990 rows for 294 ids. The
   generator deletes its own rows first; the table is now duplicate-free.

## 3. Rule-driven background generator

| Rule | Implementation |
|---|---|
| industry → product | `INDUSTRY_HS` maps 15 industries to the HS chapters they can plausibly export |
| product matches industry | the chapter is drawn from that map only |
| markets match industry | `INDUSTRY_MARKETS` gives each industry a plausible market basket (coffee → DE/US/IT/JP; seafood → US/JP/KR/CN/AU) |
| import only where it makes sense | only electronics, machinery, plastics, steel, pharma, food and building materials import (`IMPORT_HS`), at 15% probability and 35% of the export value |
| names stay diverse | province names removed from the brand list so a company is never called "Hà Nội" in another province |
| reproducible | fixed seed; `--force` rebuild is byte-identical except for the ids |

## 4. Data verification (asserted by `tests/test_core_consistency.py`)

| Entity | Story | Verified by |
|---|---|---|
| CORE01 | 36 months, ~3.5%/month, Australia from 2025-07 | 2.4–4.4× first-to-last ratio; AU absent before 2025-07 |
| CORE02 | US-dependent furniture, June 2025 cliff | US share 60–76%; 2025-06 drop 40–65% |
| CORE03 | EU share rising | +12pp or more, late share 44–62% |
| CORE04 | August 2025 collapse, Gulf Coast buyers lost | 2025-08 drop 45–65%; no Gulf Coast buyer after; imports fall |
| CORE05 | Three buyers, top one ≈46% | shares computed from export records; top-3 ≈82% |
| CORE06 | New entrant | first month 2025-06, 7 months, < $500k |
| CORE07 | Importer of parts | imports 32–44% of value; China 54–68% of imports |
| CORE08 | Identity without trade | zero trade rows, zero B/L rows, identifier present |

Also asserted: every buyer city belongs to its country; the Taiwan supplier is
`TW`; `TW`/`SE` exist in the country table; a VN bill of lading never exceeds its
month's export value; direction values are lowercase; background chapters and
markets obey the rule tables; company names avoid province names; a rebuild adds
no duplicate rows.

## 5. Test results

| Suite | Result |
|---|---|
| `tests/test_core_consistency.py` | 31 passed, 0 failed |
| `tests/test_demo10.py` | 24 passed, 0 failed |
| `tests/test_demo11.py` | 18 passed, 0 failed |
| `tests/test_phase1_api.py` | 33 checks, 0 failed |
| `tests/test_phase1_1.py` | 17 passed, 0 failed (2 HTTP cases not tested in this run) |
| `tests/test_identity_vi.py` | 15 cases, 0 failed |

Every suite connects to `demo.db` or `127.0.0.1:8000`; none of them reads the
documents.

## 6. Database statistics (after rebuild)

| Metric | Value |
|---|---|
| entities | 1,138 (VN 808, CN 300, counterparties 30) |
| core companies | 8 |
| trade records | 51,756 (CORE 1,474 · VN background 21,634 · CN legacy 28,648) |
| bills of lading | 3,759 (VN origin 1,134) |
| buyers | 369 |
| identifiers | 1,154 (1,146 verified, all synthetic) |
| export value | USD 9,137,451,685.91 |
| duplicate record ids | 0 |

## 7. Known limitations

- The whole dataset is synthetic; nothing here is market data. This stays on the
  badge, the footer and every export.
- One-direction product mix means an import-heavy company shows its import mix,
  which is the correct reading but looks different from an export-heavy company.
- The AI report is rule-based; it states facts, findings, hypotheses and gaps, but
  it does not write prose and does not infer causes beyond the rules.
- Counterparty names are generated and intentionally generic.

## 8. Screenshots

`docs/shots/demo12/` — dashboard, CORE01, CORE02, CORE04, CORE06, CORE07, the
CORE07 relationship network and the CORE04 AI report.
