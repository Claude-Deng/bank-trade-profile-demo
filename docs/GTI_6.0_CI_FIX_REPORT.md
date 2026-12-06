# GTI 6.0-A — CI Script-Suite Execution Fix

## 1. What was wrong

`pytest` passed in CI, but the seven legacy script suites failed because they make real HTTP calls to `http://127.0.0.1:8000`, and the workflow never started the API. A second, latent problem: the workflow pointed `GTI_DB` at the tracked `demo.db` for both pytest and the scripts, so any writing test could modify the repository database.

## 2. Workflow changes (`.github/workflows/ci.yml`)

| Step | Change |
|---|---|
| prepare workspace dir | `mkdir -p .ci` for isolated artifacts |
| migrate (fresh ci.db, twice) | uses `.ci/ci-migrate.db`; asserts migration count ≥ 30 and prints table count |
| prepare demo database | copies the tracked `demo.db` to `.ci/ci-demo.db`, asserts entity/trade counts, then asserts `git status --porcelain demo.db` is empty — the repository file is never modified |
| pytest | `GTI_DB=.ci/ci-demo.db` (copy), `PYTHONIOENCODING=utf-8` |
| start API | `python -m uvicorn app:app --host 127.0.0.1 --port 8000` in background, PID to `.ci/uvicorn.pid`, log to `.ci/uvicorn.log`; polls `/v1/meta` once per second up to 60 s; if uvicorn exits early or the timeout expires, prints the log and fails |
| script suites | runs `test_demo10 test_demo11 test_demo13 test_demo14 test_core_consistency test_identity_vi test_phase1_api` sequentially against the running server |
| stop API | `if: always()` — TERM, wait up to 10 s, then KILL; prints the uvicorn log |
| upload API log | `if: always()` — artifact `uvicorn-log` |

Two YAML issues were found by `actionlint` during local validation:

1. `${{ runner.temp }}` is not an allowed context in job-level `env` → switched to `${{ github.workspace }}/.ci/...`.
2. `PYTHONIOENCODING` was missing → added at job level (the identity suite prints Vietnamese text; on Windows/GBK this alone caused a false failure).

## 3. Health check result

```
API healthy after 2s
```

`/v1/meta` returned 200 on the second poll; the server log shows a clean uvicorn startup.

## 4. Script suite results (CI, run 47598499613)

| Suite | Result |
|---|---|
| test_demo10 | 24 passed, 0 failed |
| test_demo11 | 18 passed, 0 failed |
| test_demo13 | network checks passed |
| test_demo14 | passed: 23, failed: 0 |
| test_core_consistency | 31 passed, 0 failed |
| test_identity_vi | 15 cases, 0 failed |
| test_phase1_api | 33 checks, 0 failed |

All seven suites actually executed against the live API (`GTI_BASE=http://127.0.0.1:8000`), not against mocks.

## 5. Full CI result

- Workflow: `gti-ci`, job `test` — **success**, all 13 steps green.
- pytest: **287 passed, 3 warnings in 27.60s**.
- Migration: **34 migrations applied**, 41 tables, second run idempotent.
- Demo copy: `entities 1138`, `trade_records 51756`.
- Run link: https://github.com/Claude-Deng/bank-trade-profile-demo/actions/runs/47598499613
- Commit: `b443e81` (`ci: use github.workspace for isolated db/log paths`)

## 6. Database isolation guarantees

- `ci-migrate.db`: throw-away file under `.ci/`, deleted before the run; used only for migration idempotency.
- `ci-demo.db`: byte copy of the tracked `demo.db`, used by pytest and by the API process.
- Repository `demo.db`: the workflow asserts `git status` shows no change after copying.
- Concurrency: pytest finishes before the API starts; the seven scripts run sequentially, so only one process writes to `ci-demo.db` at a time.

## 7. Remaining failures

None in this run. The three warnings are non-fatal: two FastAPI `on_event` deprecation warnings and one thread warning from a subprocess decoded on Windows.
