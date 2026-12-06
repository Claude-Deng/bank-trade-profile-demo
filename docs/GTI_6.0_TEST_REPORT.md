# GTI 6.0 — Test Report

Date: 2026-12-06
Environment: Windows 10, Python 3.14.7, FastAPI 0.165.2, Starlette 1.10.0, httpx2 2.18.0, SQLite (demo.db, 33 migrations)

## 1. Full pytest run

Command:

```
python -m pytest -q
```

Result:

```
287 passed, 4 warnings in 50.70s
```

Warnings (non-fatal):

- `PytestUnhandledThreadExceptionWarning`: a script-style test spawns a subprocess whose stdout is decoded as GBK on Windows; the assertion still passes.
- FastAPI `on_event` deprecation warning from `app.py` startup hook.

## 2. Script suites (pytest-runnable suites, via run_tests.ps1)

Command:

```
powershell -ExecutionPolicy Bypass -File scripts\run_tests.ps1
```

Result:

```
suites run: 22
all suites passed
```

Latest suites relevant to this task:

| Suite | Result |
|---|---|
| tests/test_w3_profile.py | 10 passed |
| tests/test_data_48a.py | 12 passed |
| tests/test_engines_48b.py | 20 passed |
| tests/test_engines_48b1.py | 27 passed |
| tests/test_relations_integrity.py | 6 passed (new) |
| tests/test_deep_content_6.py | 19 passed |
| tests/test_market_intel_47.py | 14 passed (advisor updated to six layers) |

## 3. Migration and idempotency

```
python scripts/migrate.py --db <empty tmp db>
python scripts/migrate.py --db <same db>
```

Output: first run applies migrations up to `0033_provenance_normalise`; second run prints `database is up to date`. No pending migrations on `demo.db`.

Deep-content generator idempotency (copy of demo.db, run twice):

```
{'companies': 1108, 'ip': 3292, 'persons': 3500, 'cases': 727, 'penalties': 270, 'licenses': 2042, 'titles': 3292}
```

Identical on both runs; detail tables stable; double-prefixed IP titles = 0.

## 4. Data-integrity checks performed in this task

| Check | Result |
|---|---|
| `entity_relations` self-loops | 0 |
| `entity_relations` dangling source / target | 0 / 0 |
| `entity_relations` null relation type | 0 |
| Corporate graph edges unresolved | 0 |
| Trade network duplicate edges (3 companies) | 0 |
| Supplier edge direction | `target = center`, `import` |
| Buyer edge direction | `source = center`, `export` |
| Provenance columns backfilled | entities / IP / cases / penalties / licences / trade / events |
| `official_verified` records | 0 (by design; all data synthetic) |

## 5. Not covered / open

- GitHub Actions run was not observed from this machine.
- No browser automation test suite is committed; UI verification was manual with screenshots (`C:\Users\Administrator\ego\p2`, `p2b`, `p3`).
- Legal/Compliance content is synthetic demo data and is not validated against any court or regulator.
