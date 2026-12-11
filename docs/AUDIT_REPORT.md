# Audit, Fixes and Decoupling Report

Written for: the project owner and anyone reviewing or continuing this codebase.
Date: 16 Nov 2026.

## 1. Summary

The original application was functionally rich but built as one Flask app that served the API
**and** the Vue UI (Jinja `index.html` + `/static`), with the UI calling a hard-coded relative
`/api`. It could not run as two applications: there was no CORS, and a browser preflight to any
protected endpoint crashed with HTTP 500.

What was done:

1. **Audited** every file (backend, frontend, models, config, jobs, emails) and probed the running
   original with crafted requests — **12 backend defects confirmed** on the untouched original.
2. **Decoupled** into `backend/` (Flask REST API, routes → middleware → controllers → services →
   models) and `frontend/` (Vue SPA with one API client and endpoint functions, configured at runtime).
3. **Fixed 21 backend and 13 frontend defects** (sections 4–5) without removing any feature.
4. **Proved behaviour was preserved**: all 92 GET responses (all roles) of the original and the
   refactored backend were diffed on identical data — **0 differences** besides added fields.
5. **Tested**: 108 automated backend tests (all pass), 33 route checks and 23 full user journeys
   in headless Chrome against the real stack (all pass), plus failure scenarios.

## 2. How it was verified

| Check | Method | Result |
|---|---|---|
| Original defects | Flask test client probes against an untouched copy | 12 confirmed (3 crashed with 500) |
| Behaviour preserved | Same seed in both versions, 92 GET endpoints × roles, JSON diff (order-insensitive) | 0 differences; only additive keys (`is_bookable`, `can_complete`, `course_status`, `evaluation_statuses`, error `error`/`status`) |
| Backend unit/integration | `python -m unittest discover -s tests` (108 tests) | **108 passed** |
| Every UI route | Headless Chrome via DevTools protocol, logging in through the form as each role; fails on console errors, CSP violations, failed requests, error alerts, stuck spinners | **33/33 passed** |
| User journeys | Same harness, real API + Celery worker + Redis + Mailpit; forms, buttons, confirm dialogs | **23/23 passed** (two consecutive clean runs) |
| Emails | Mailpit API after the journeys | All 7 types arrived: booked, cancelled, rescheduled, result published, reminder, monthly report, export ready |
| Backend unreachable | Frontend configured with a dead API URL | Clear "Cannot reach the server at …" message, form usable, no exceptions |
| Redis unreachable | Second API instance pointed at a closed Redis port (debug mode on) | Health `degraded`; login, browsing (SQLite fallback) and booking work; export returns 503; no tracebacks |
| Existing database | New backend started on a **copy** of `backend/instance/exam_portal_v2.db` | Data unchanged, 5 new indexes added automatically |
| Celery beat | Started beat against the new package | Both schedules loaded (daily 08:00, 1st of month 09:00) |
| Static checks | `pyflakes` on all Python; `node --check` on every JS module | Clean |
| npm frontend (added later) | `npm run build` succeeds; routes + journeys re-run against both `npm run dev` and the built site (`npm run preview`); `npm audit` | 33/33 and 23/23 on both; 0 vulnerabilities |

## 3. Feature status (against the project statement)

All features were present in the original UI; the table shows their real state after testing.

| Area | Feature | Before | After |
|---|---|---|---|
| Auth | Student register/login, admin/examiner login only, single programmatic admin, JWT + role checks | Working | Working (+ lock-out after repeated failures, stricter validation) |
| Auth | Frontend and backend as separate apps | **Broken** (no CORS, preflight 500) | Working |
| Admin | Dashboard counts and charts | Working | Working (56 → 19 queries) |
| Admin | Courses CRUD, search/filter | Working (validation gaps) | Working |
| Admin | Examinations, timeline, status actions, rubrics, examiners | Partially (500 on bad examiner ids; inactive examiners assignable) | Working |
| Admin | View all slots, reschedule slot, change examiner, cancel slot | Partially (reschedule accepted 1-minute slots without venue/link; already-cancelled slots "cancelled" again) | Working |
| Admin | View all bookings / historical data | **Partially** (silently capped at 300 rows) | Working (pagination, filters, sorting) |
| Admin | Reschedule booking / reassign examiner | Working | Working (+ student time-clash check) |
| Admin | Activate/deactivate students and examiners | **Broken** (`{}` deactivated a student; `"false"` kept an examiner active) | Working |
| Admin | Search, reports, publish results, run jobs now | Working | Working (reports 73 → 24 queries) |
| Examiner | Dashboard, assigned exams, slots (window rules), booked students | Working | Working |
| Examiner | Evaluate with rubric, marks/remarks, absent, complete slot | Partially (NaN marks → 500) | Working |
| Student | Dashboard, browse/search/filter, book, cancel, history, results, scorecard | Partially (exam of an inactive course still viewable; logout from dashboard threw a render error) | Working |
| Student | CSV export job + alert + download | Partially (500 for foreign/non-export task ids or when Redis was down) | Working |
| Jobs | Daily reminder (email + optional Google Chat), monthly HTML report, notifications | Working | Working (verified with the real worker) |
| Caching | Exams, schedules, rubrics with expiry and invalidation | Partially (stale names after course/examiner edits; Redis outage → 500 in debug, or 500 *after* saving) | Working |
| Optional | Charts, responsive UI, add to desktop, validation, emails, scorecard | Working | Working |

**Not implemented (optional in the statement):** PDF version of the monthly report (HTML is
implemented, which the statement allows), SMS reminders (email and Google Chat are implemented).

## 4. Backend defects fixed

Severity: H = crash/data/security impact, M = wrong behaviour, L = minor.

| # | Sev | Defect (where) | Cause | Fix | Verified by |
|---|---|---|---|---|---|
| B1 | H | CORS preflight `OPTIONS` to any protected route → 500; no CORS headers at all (`routes/*` `before_request`) | Role guard ran on `OPTIONS` (no token) and called `int(None)` | `middleware/cors.py` answers preflight first; guard skips `OPTIONS`; origins from `CORS_ORIGINS` | `test_preflight_on_protected_route_does_not_need_a_token` + browser |
| B2 | H | `PUT /admin/exams/{id}/examiners` with non-integer ids → 500 | `int(i)` without validation | `id_list_field` validator → 400 | `test_non_integer_ids_are_rejected` |
| B3 | H | Evaluation with `"nan"` marks → 500 | NaN passes `<`/`>` range checks; NOT NULL violation | Validators reject non-finite numbers | `test_evaluation_validation` |
| B4 | H | Export status with a non-export task id → 500; any task id while Redis down → 500 | `result.get()` on a string; no handling of backend errors | Ownership check validates result type; 503 when the result store is unreachable | `test_unknown_or_foreign_task_ids` + live check |
| B5 | H | `PUT /admin/students/{id}/status` with `{}` silently deactivated the student | `bool(None)` is `False` | Explicit boolean required | `test_student_status_requires_explicit_boolean` |
| B6 | M | Examiner `is_active: "false"` kept them active | `bool("false")` is `True` | `bool_field` | `test_is_active_must_be_a_real_boolean` |
| B7 | M | Admin slot reschedule accepted slots shorter than the exam, no venue/link, non-http links | Validation not shared with examiner slot rules | Shared schema + duration rule | `test_reschedule_slot_validates_and_notifies` |
| B8 | L | Already cancelled/completed slots could be "cancelled" again | Missing status check | 409 | `test_cancel_slot_rules` |
| B9 | M | Students could open an examination whose course is Inactive | Detail endpoint didn't check course status (cached) | Check added; course changes clear all exam cache | `test_inactive_course_hides_its_exams_from_students` |
| B10 | M | Renaming a course/examiner left old names in cached exams/schedules | Only the list cache was cleared | `clear_all_exam_cache()` | `test_examiner_rename_refreshes_cached_schedules` |
| B11 | H | Redis outage: cached reads → 500 (debug); cache clear **after commit** → 500 although data was saved | Flask-Caching re-raises in debug; deletes unguarded | `cache_service` falls back to SQLite and never fails a request | `test_api_works_when_cache_backend_fails` + live check |
| B12 | M | Inactive examiners could be assigned to an examination | No check | Newly assigned examiners must be active | `test_inactive_examiner_cannot_be_newly_assigned` |
| B13 | M | Roll numbers / course codes with any characters (incl. HTML) accepted | Pattern only in the frontend | Backend validators | `test_invalid_input_is_rejected`, `CourseTests.test_validation` |
| B14 | L | Search `%` or `_` matched everything | LIKE wildcards not escaped | `like()` escapes them | `test_search_filter_paginate_sort` |
| B15 | M | Admin bookings silently truncated to 300; no pagination anywhere | `.limit(300)` | Opt-in `page`/`per_page` (+`pagination` meta) and whitelisted `sort` on list endpoints | pagination tests |
| B16 | L | `2.5` accepted as an integer (truncated); objects accepted as text | Loose casting | Strict validators | validation tests |
| B17 | L | Non-deterministic order for equal timestamps (could skip/duplicate rows across pages) | No tiebreaker | `id` tiebreaker | parity diff |
| B18 | M | A student could book two examinations at overlapping times | No rule | 409 with the clashing exam (**new rule**) | `test_cannot_book_two_exams_at_the_same_time` |
| B19 | M | Inconsistent errors: 413/415 as HTML, DB integrity errors as 500, JWT errors without codes | Partial handlers | `middleware/errors.py`: every error is `{message, error, status}`; integrity → 409 | `ErrorFormatTests` |
| B21 | H | Every Celery job failed with `MemoryError` when the worker ran with its default (prefork) pool — reminders, monthly report, CSV export and all notification emails | The worker opens SQLite while starting (`create_app()`), then forks; the children reused the inherited SQLite connection, which is not fork-safe. Present in the original code too. Missed in the first round of testing because the worker was run with `--pool=solo` | `worker_process_init` hook in `app/celery_app.py` disposes inherited connections in each child (`engine.dispose(close=False)`) | Reproduced on the original and refactored code; after the fix 24/24 jobs succeeded across 8 worker processes |
| B20 | M | N+1 queries in lists and reports | Lazy loading in `to_dict()` per row; per-row counts | Eager loading + grouped counts (see §7) | query counts |

## 5. Frontend defects fixed

| # | Sev | Defect (where) | Fix | Found |
|---|---|---|---|---|
| F1 | H | Hard-coded relative `/api` — UI could only run on Flask's origin | `src/api/client.js` reads `VITE_API_BASE_URL` from `frontend/.env` (via `src/config.js`) | inspection |
| F2 | H | Admin Exams, Admin Slots, Admin Bookings, Examiner Booked Students, Student Examinations: dropdown requests awaited without `try/catch` → **spinner forever** + unhandled rejection if one failed | Dropdowns load independently; list uses the shared loader | inspection |
| F3 | M | After one failed load the error alert never cleared (error not reset) | `loader` mixin resets error per request | inspection |
| F4 | M | Search boxes sent a request per keystroke; slower older responses could overwrite newer results | 300 ms debounce + stale-response guard | inspection |
| F5 | M | Logout / session expiry on the student dashboard threw `TypeError` (`store.user` null during re-render) | Null-safe computed | **reproduced in browser** |
| F6 | L | Previous user's toasts shown after logout | Cleared on logout | browser |
| F7 | M | `localStorage` writes unguarded (private mode breaks login); corrupt saved user crashed the app on load | Guarded reads/writes | inspection |
| F8 | M | Network failure showed "Failed to fetch"; no timeout | Clear message with the API URL; 20 s timeout | browser (dead API) |
| F9 | M | Status lists hard-coded in 5 components (drift from backend) | Loaded from `GET /api/auth/meta` | inspection |
| F10 | M | Backend rules re-implemented in the UI: slot bookable, can-complete, total weightage | API now returns `is_bookable`, `can_complete`, `total_weightage`; UI uses them | inspection |
| F11 | L | Demo credentials always shown on the login page | `VITE_SHOW_DEMO_ACCOUNTS` setting | inspection |
| F12 | L | 401 redirect lost the page the user was on | `?next=` preserved (restricted to the user's own area) | browser |
| F13 | L | Mutating buttons (cancel, mark completed, toggle student, save criterion …) clickable repeatedly while a request ran | Shared `busy` state disables them | inspection |

## 6. Architecture changes

**Backend (`backend/app/`)** — request flow:
`routes/` (URL table per role) → `middleware/` (CORS, JWT role guard, error handler) →
`controllers/` (parse request, call `schemas.py` validators, shape JSON) → `services/`
(business rules + all database access) → `models.py`.
Configuration is entirely environment-driven (`config.py`, `.env`), with a test configuration.
The route tables also generate the OpenAPI document, and a test fails if any route is undocumented.

**Frontend (`frontend/`)** — an npm project built with Vite. `components → src/api/index.js
(one function per endpoint) → src/api/client.js (base URL, JWT, timeout, ApiError) → REST API`. Shared `loader`/`actions`
mixins give every page the same loading, error, stale-response and busy handling.
Vite serves it in development (`npm run dev`, hot reload) and builds static files for production
(`npm run build` → `dist/`); settings come from `frontend/.env` (`VITE_*`), separate from the backend's `backend/.env`, and the dev/preview
servers send a Content-Security-Policy. The backend no longer serves any UI (`GET /` returns API info).

**API contract changes** (the only client, the frontend, was updated with them):
- Errors now include `error` and `status` (`message` unchanged).
- Some conflicts return **409** instead of 400 (duplicates, full slot, overlaps, locked rubric,
  invalid transitions); the UI shows `message` either way.
- New: `GET /`, `GET /api/health`, `GET /api/docs`, `GET /api/docs/openapi.json`;
  pagination/sorting params; `status` filter on students.
- Passwords for new accounts/changes need 8+ characters (existing passwords still work).
- New rule: no overlapping bookings for one student (B18).

## 7. Database and performance

- **No column or table changes.** Existing databases keep working; on start-up the app adds the
  new indexes (`CREATE INDEX IF NOT EXISTS`): `bookings(status)`, `bookings(booked_at)`,
  `evaluations(status)`, `examinations(booking_start)`, `slots(examiner_id, date)`.
- SQLite foreign keys are now enforced (`PRAGMA foreign_keys=ON`).

SQL statements per request (seed data, same responses):

| Endpoint | Before | After |
|---|---|---|
| `GET /api/admin/dashboard` | 56 | 19 |
| `GET /api/admin/bookings` | 40 | 3 |
| `GET /api/admin/reports` | 73 | 24 |
| `GET /api/admin/examiners` | 31 | 12 |
| `GET /api/admin/exams/3` | 32 | 16 |
| `GET /api/admin/slots` | 14 | 3 |
| `GET /api/student/bookings` | 25 | 7 |

The "before" numbers grow with every row; the "after" numbers stay mostly constant.

## 8. Security review

| Topic | Finding | Status |
|---|---|---|
| Secrets | `SECRET_KEY`/`JWT_SECRET_KEY`/admin password hard-coded in `config.py` | Moved to env/`.env` (git-ignored); warning logged when dev secrets are used; local `.env` created with random secrets |
| SQL injection | All queries use SQLAlchemy parameters; sorting is whitelisted | OK |
| XSS | No `v-html`; Vue escapes output; CSP added on the frontend | OK (see remaining issues) |
| CSRF | Bearer tokens in a header, no cookies | Not applicable |
| Authorization | Role guard per blueprint; ownership checks for examiner slots/bookings and student bookings/exports; other students' bookings return 404 | OK (export ownership hole B4 fixed) |
| Brute force | No limit on login attempts | Lock-out per email after N failures (429) |
| Input limits | No body size limit | 1 MB max (413) |
| Headers | None | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store` on JSON |
| Frontend dependencies | Copies of libraries checked into `vendor/` | npm packages with exact versions and a lock file; Vue moved to 3.5.44 because `npm audit` flagged 3.5.13 (GHSA-g2v6-rqmx-r4w6, in the server-renderer, unused here); `npm audit`: 0 vulnerabilities |

## 9. Remaining issues and limitations

- **JWT in `localStorage`** is readable by any script that manages to run on the page. Risk is
  reduced (no `v-html`, CSP), but httpOnly cookies + CSRF tokens would be stronger.
- **CSP needs `'unsafe-eval'`** because the components write their templates as strings, which
  Vue compiles in the browser. Converting them to `.vue` single-file components would let Vite
  precompile the templates, remove `'unsafe-eval'` and shrink the bundle (about 200 KB gzipped now).
- **No token revocation/refresh**: logout is client-side; a copied token stays valid until it
  expires (12 h by default), unless the account is deactivated (checked on every request).
- **Login lock-out is per email**, so someone could deliberately lock a known account for 15 min.
  Per-IP limits would need more infrastructure.
- **Not tested:** Google Chat delivery (no webhook URL available — the code path runs and is
  skipped when unset); beat firing at the real scheduled time (beat was verified to load the
  schedule, and both jobs were run on demand through the real worker).
- Export CSV files accumulate in `backend/exports/` (no clean-up job).
- Student exam search is not paginated (it filters the cached list in memory — fine for
  course-sized data).
- Dates use the server's local date (`date.today()`); run the server in the institution's timezone.
- The browser test harness used for verification is not part of the project (it drives Chrome
  directly and is not needed to run the app).
- The project is not under version control; initialising git before further changes is recommended.
