# GEI Customer Service — Phase 2 hardening

Phase 2 delivered real customer accounts, email verification, request intake, private
attachments and account pages for the Customer Portal. This note records the hardening
and localization work done on top of that delivery, and the limits that remain.

## 1. What changed

| Area | Change |
|---|---|
| Production config | `cs_config.settings()` refuses unsafe production defaults (missing `CS_SECRET_KEY`, HTTPS base URL, file/SMTP settings). API paths now return **503** with a clear message instead of 500 when configuration is incomplete. |
| Secrets | Session tokens are stored as HMAC digests; the raw token only lives in the HttpOnly cookie. No password or token is written to logs. |
| Login | Argon2id hashes, per-email and per-IP failure limits, lock window, uniform "email or password" error, session revoke on password change. |
| Registration | Per-IP and per-email limits (env-configurable). Production without SMTP refuses registration (503) instead of silently skipping verification. |
| Email verification | Single-use tokens, 24 h expiry, resend limit, old tokens invalidated on resend. Links built from `CS_PUBLIC_BASE_URL`. |
| Requests | Two request types (enterprise list, industry selection), 5-step wizard with review, unique request number `GEI-YYYYMMDD-XXXXXX`, immutable submitted payload, notes for later changes. |
| Attachments | Private directory outside `web/`, 20 MB / extension / magic-byte limits, server-generated storage names, ownership-scoped download, rollback if the row insert fails. |
| Isolation | Every customer endpoint scopes by the session customer; another customer's request or file returns 404; internal roles are reserved and disabled. |
| Storage | Customer-service data lives in a separate SQLite file (`CS_DB_PATH`), schema version table `cs_schema_meta`, idempotent migration v2. The GEI intelligence database is never touched. |

## 2. Three languages (standing requirement)

The portal ships `en` / `vi` / `zh` dictionaries in `web/portal/i18n.js`. Every label,
button, hint, empty state, status, error and page title goes through `T(key)`.
Dynamic values (company names, user notes, request numbers) are intentionally not
translated. Language choice persists in `localStorage` and is applied on load.

Verification method: browser scan of every portal page in EN and VI counts glyphs in the
CJK ranges; only the language-switch button ("中文") may remain. CI runs the dictionary
parity test (`tests/test_portal_i18n.py`).

## 3. Configuration

See `.env.example`. Minimum for production:

```
CS_ENV=production            # or CS_APP_ENV
CS_SECRET_KEY=<32+ random chars>
CS_PUBLIC_BASE_URL=https://<host>
CS_DB_PATH=/var/lib/gei/customer_service.db
CS_UPLOAD_DIR=/var/lib/gei/customer_uploads
CS_SMTP_HOST=... CS_SMTP_USER=... CS_SMTP_PASSWORD=... CS_SMTP_FROM=...
```

Development convenience (`CS_DEV_AUTO_VERIFY=1`) is ignored in production.

## 4. Tests

- `tests/test_customer_service.py` — 28 tests: registration, weak passwords, verification,
  login/lock, logout, session cookie flags, CSRF, ownership isolation, request flow,
  attachments, rate limits, production refusal, GEI API regression.
- `tests/test_portal_i18n.py` — dictionary parity, duplicate-key check and coverage of every key used in portal.js.
- Full suite: **399 passed**.

## 5. Known limits

- Single-process SQLite; no connection pooling. Fine for a pilot, not for concurrency at scale.
- No outbound email in the demo environment; production requires SMTP.
- Admin and Data Operations workspaces are intentionally placeholders in this phase.
- Attachment scanning is type/size only; no antivirus.
- Rate limits are per process, not shared across instances.


## Pre-deployment fixes (2026-12-09)

| Area | Change |
| --- | --- |
| SMTP modes | `CS_SMTP_MODE=starttls|ssl|none` is authoritative. Legacy `CS_SMTP_TLS=starttls` now maps to STARTTLS instead of being parsed as a false boolean; `CS_SMTP_SSL=true` maps to implicit TLS; conflicting legacy flags or invalid values raise instead of falling back to plaintext. Production `none` is rejected. |
| Attachment recovery | The request is created once and its number is shown immediately. Upload failures are reported per file on the detail page; retry uploads only the missing files. The server de-duplicates identical bytes per request (SHA-256) and still enforces ownership, type, size and private storage. |
| Logout CSRF | `POST /v1/portal/logout` requires `X-CSRF-Token`; missing/invalid returns 403 and leaves the session intact. |
| Tests | `tests/test_cs_smtp_config.py` (10), `tests/test_cs_mail_transport.py` (4), customer-service suite grew to 33 incl. logout CSRF, failed-upload retry, partial success, de-duplication and cross-customer rejection. |


## Attachment retry state (2026-12-09, follow-up)

The retry view no longer clears the failure list when a retry partially fails.
Pending entries live per request in `localStorage` (`gei_cs_pending:<no>`); server
rows remain the only evidence of a successful upload. On refresh, successful files
render from the API and pending names keep the “re-upload these” prompt — the UI
never claims completion while anything is missing. Identical bytes are
de-duplicated server-side, so retrying cannot create duplicate file rows.
Tests: `tests/js/upload_state.test.cjs` (Node, 8 cases) is executed by
`tests/test_upload_state_js.py`; the customer-service suite stays at 33.


## Content-addressed attachment state (2026-12-09, final)

File identity moved from `name+size` to SHA-256. The detail API now returns each
file's `sha256`; the browser stores only hashes of files that are not yet accepted.
Both the wizard and the detail-page button call one `uploadFiles()` path, which
hashes first, persists the pending list before the first request, uploads one file
per request, and settles each file independently. Storage failures/corruption are
surfaced as “cannot confirm” and can never render “all uploaded”.

Tests: `tests/js/upload_state.test.cjs` now has 13 cases (same-name/different
bytes, identical bytes, partial failure, retry, refresh, quota failure, corrupt
JSON, legacy entries without hash, foreign server hash, sequential single-file
posts, duplicate-click, storage-failure completion guard). Run via
`tests/test_upload_state_js.py`; full suite 422 passed.


## Storage is a precondition (2026-12-09, last fix)

`runUploads()` now persists the full pending list and proves it by reading the
list back and comparing hashes before the first request. If that proof fails the
call returns `aborted: true` and posts nothing; the page shows “upload did not
start”. Mid-flight list updates are also verified: a failed update stops the
remaining uploads and leaves the state unconfirmable (never “all uploaded”).
Inflight keys are `requestNo|sha256`, so one request cannot block another.

JS tests: 22 cases across `tests/js/upload_state.test.cjs` (13) and
`tests/js/upload_guard.test.cjs` (9); both run from
`tests/test_upload_state_js.py`.
