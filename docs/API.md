# API Reference — Examination Management Portal

Written for: developers working on (or integrating with) the Flask REST API.

The backend is a JSON-only REST API. The Vue frontend is a separate application and uses
nothing but these endpoints (through `frontend/src/api/`).

- **Base URL (local):** `http://localhost:5001`
- **Machine-readable spec:** `GET /api/docs/openapi.json` (a copy is in [`openapi.json`](openapi.json) —
  open it in any OpenAPI viewer, e.g. paste into editor.swagger.io)
- **Endpoint list:** `GET /api/docs`
- **Health:** `GET /api/health` → `{"status": "ok" | "degraded" | "down", "checks": {"database", "cache", "broker"}}`
  (HTTP 503 only when the database is unreachable)

## Conventions

### Authentication
`POST /api/auth/login` (or `/api/auth/register` for students) returns a JWT:

```json
{ "token": "eyJhbGciOi...", "user": { "id": 6, "name": "Priya Sharma", "role": "student", ... } }
```

Send it on every protected request: `Authorization: Bearer <token>`. Tokens expire after
`JWT_EXPIRES_HOURS` (default 12). The user's role and active flag are re-read from the
database on **every** request, so a deactivated account is locked out immediately.
Each role group (`/api/admin`, `/api/examiner`, `/api/student`) is guarded by role middleware;
calling another role's endpoint returns **403**.

After `LOGIN_MAX_ATTEMPTS` (default 10) wrong passwords, an email is locked for
`LOGIN_LOCK_SECONDS` (default 15 min) → **429**.

### Requests
- Bodies are JSON (`Content-Type: application/json`), at most 1 MB (**413** otherwise).
- Dates are `YYYY-MM-DD`, times `HH:MM` (24 h). Booleans must be real booleans
  (`true`/`false`; the strings `"true"`/`"false"` are also accepted). Unknown fields are ignored.
- Every field is validated on the server; the first problem is returned as a 400 message.

### Responses
Success responses are JSON objects with the resource under a named key, plus a
human-readable `message` on writes:

```json
{ "message": "Course created.", "course": { "id": 5, "code": "CS3001", ... } }
```

Some writes also return a non-blocking `warning` (e.g. opening booking outside the booking dates).

### Errors
Every error — validation, auth, missing route, server crash — has the same shape:

```json
{ "message": "You have already booked a slot for this examination.", "error": "conflict", "status": 409 }
```

| Status | `error` | When |
|---|---|---|
| 400 | `bad_request` | Invalid input or a rule that depends on the request (e.g. slot too short) |
| 401 | `unauthorized` | Missing / invalid / expired token, wrong password, inactive account |
| 403 | `forbidden` | Wrong role, or someone else's resource (e.g. another examiner's slot) |
| 404 | `not_found` | Record or route does not exist (also used for other students' bookings, to avoid leaking them) |
| 405 | `method_not_allowed` | Wrong HTTP method |
| 409 | `conflict` | State conflicts: duplicates, slot full, overlapping slot, locked rubric, invalid status transition |
| 413 | `payload_too_large` | Body over 1 MB |
| 429 | `too_many_requests` | Too many failed logins |
| 500 | `server_error` | Unexpected error (logged on the server; details never sent to the client) |
| 503 | `service_unavailable` | Redis/Celery needed for a background job is unreachable |

### Pagination, filtering and sorting
List endpoints marked with `page`/`per_page` paginate **when `page` is given**
(without it they return everything, which the UI uses for dropdowns):

```
GET /api/admin/bookings?status=Booked&sort=-booked_at&page=2&per_page=20
→ { "bookings": [...], "pagination": { "page": 2, "per_page": 20, "total": 57, "pages": 3 } }
```

`per_page` defaults to 20 and is capped at 100. `sort` takes one of the listed names;
prefix with `-` for descending. Unknown sort names are rejected with 400.
Search (`q`) is a case-insensitive "contains" match; `%` and `_` are matched literally.

### CORS
Browsers may call the API only from origins listed in `CORS_ORIGINS`
(default `http://localhost:8080,http://127.0.0.1:8080`). Preflight `OPTIONS` requests are
answered without authentication. Responses also carry `X-Content-Type-Options: nosniff`,
`X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and (for JSON) `Cache-Control: no-store`.

### Background jobs
`POST /api/admin/jobs/{reminders|monthly-report}` and `POST /api/student/exports` return
**202** with a `task_id`. Poll the matching status endpoint until `state` is `SUCCESS`
(the result is included) or `FAILURE`. Export status/download only work for the student
who started the export.

## Endpoints

`*` marks required body fields. Field details and types are in `openapi.json`.

### System

| Method | Endpoint | Auth | Purpose | Query / body |
|---|---|---|---|---|
| GET | `/` | public | API name, version and useful links |  |
| GET | `/api/health` | public | Health of the database, Redis cache and Celery broker |  |
| GET | `/api/docs` | public | Compact list of every endpoint |  |
| GET | `/api/docs/openapi.json` | public | OpenAPI 3 document of this API |  |

### Auth

| Method | Endpoint | Auth | Purpose | Query / body |
|---|---|---|---|---|
| POST | `/api/auth/login` | public | Log in (any role) and receive a JWT | body: `email`*, `password`* |
| POST | `/api/auth/register` | public | Student self-registration (returns a JWT) | body: `name`*, `email`*, `password`*, `roll_number`*, `program`, `phone` |
| GET | `/api/auth/me` | any role | The logged-in user |  |
| PUT | `/api/auth/profile` | any role | Update own profile and optionally the password | body: `name`*, `phone`, `program`, `designation`, `current_password`, `new_password` |
| GET | `/api/auth/meta` | public | Dropdown values: exam types and all statuses |  |

### Admin

| Method | Endpoint | Auth | Purpose | Query / body |
|---|---|---|---|---|
| GET | `/api/admin/dashboard` | admin | Counts and chart data for the admin dashboard |  |
| GET | `/api/admin/courses` | admin | List / search courses | query: `q`, `status`, `sort (code|name|created_at)`, `page`, `per_page` |
| POST | `/api/admin/courses` | admin | Create a course | body: `code`*, `name`*, `description`, `credits`, `status`* |
| PUT | `/api/admin/courses/{course_id}` | admin | Update a course | body: `code`*, `name`*, `description`, `credits`, `status`* |
| DELETE | `/api/admin/courses/{course_id}` | admin | Delete a course without examinations |  |
| GET | `/api/admin/exams` | admin | List / search / filter examinations | query: `q`, `status`, `exam_type`, `course_id`, `sort (id|name|booking_start|status)`, `page`, `per_page` |
| POST | `/api/admin/exams` | admin | Create an examination (starts as Draft) | body: `course_id`*, `name`*, `exam_type`*, `description`, `instructions`, `duration_minutes`*, `max_marks`*, `slot_creation_start`*, `slot_creation_end`*, `booking_start`*, `booking_end`* |
| GET | `/api/admin/exams/{exam_id}` | admin | Examination with rubric, slots, bookings and allowed status actions |  |
| PUT | `/api/admin/exams/{exam_id}` | admin | Update an examination and its timeline | body: `course_id`*, `name`*, `exam_type`*, `description`, `instructions`, `duration_minutes`*, `max_marks`*, `slot_creation_start`*, `slot_creation_end`*, `booking_start`*, `booking_end`* |
| DELETE | `/api/admin/exams/{exam_id}` | admin | Delete an examination without bookings |  |
| POST | `/api/admin/exams/{exam_id}/status` | admin | Open/close slot creation, open/close booking, mark completed | body: `action`* |
| PUT | `/api/admin/exams/{exam_id}/examiners` | admin | Replace the examiners assigned to an examination | body: `examiner_ids`* |
| POST | `/api/admin/exams/{exam_id}/publish` | admin | Publish submitted evaluations (students are emailed) |  |
| POST | `/api/admin/exams/{exam_id}/rubrics` | admin | Add a rubric criterion | body: `criterion`*, `max_marks`*, `weightage`*, `description` |
| PUT | `/api/admin/rubrics/{rubric_id}` | admin | Update a rubric criterion | body: `criterion`*, `max_marks`*, `weightage`*, `description` |
| DELETE | `/api/admin/rubrics/{rubric_id}` | admin | Remove a rubric criterion |  |
| GET | `/api/admin/examiners` | admin | List / search examiners with workload | query: `q`, `page`, `per_page` |
| POST | `/api/admin/examiners` | admin | Add an examiner (they can then log in) | body: `name`*, `email`*, `phone`, `department`*, `designation`, `password`, `is_active` |
| PUT | `/api/admin/examiners/{user_id}` | admin | Edit, activate or deactivate an examiner | body: `name`*, `email`*, `phone`, `department`*, `designation`, `password`, `is_active` |
| GET | `/api/admin/students` | admin | List / search students | query: `q`, `status (Active|Inactive)`, `sort (name|created_at|roll_number)`, `page`, `per_page` |
| GET | `/api/admin/students/{user_id}` | admin | A student with complete examination history |  |
| PUT | `/api/admin/students/{user_id}/status` | admin | Activate / deactivate a student | body: `is_active`* |
| GET | `/api/admin/slots` | admin | All examiner slots | query: `exam_id`, `examiner_id`, `status`, `date`, `sort (date|created_at)`, `page`, `per_page` |
| PUT | `/api/admin/slots/{slot_id}/reschedule` | admin | Move a slot to a new date/time (booked students are emailed) | body: `date`*, `start_time`*, `end_time`*, `venue`, `meeting_link` |
| PUT | `/api/admin/slots/{slot_id}/examiner` | admin | Change a slot's examiner | body: `examiner_id`* |
| POST | `/api/admin/slots/{slot_id}/cancel` | admin | Cancel a slot without bookings |  |
| GET | `/api/admin/bookings` | admin | All bookings (search / filter / sort) | query: `q`, `exam_id`, `examiner_id`, `status`, `sort (booked_at|slot_date|student)`, `page`, `per_page` |
| GET | `/api/admin/bookings/{booking_id}` | admin | One booking with history, evaluation and slots it can move to |  |
| PUT | `/api/admin/bookings/{booking_id}/reschedule` | admin | Move a booking to another slot (also reassigns the examiner) | body: `slot_id`* |
| GET | `/api/admin/search` | admin | Search students, examiners, examinations and bookings | query: `q` |
| GET | `/api/admin/reports` | admin | Examination statistics, examiner workload, monthly summary | query: `year`, `month` |
| POST | `/api/admin/jobs/{name}` | admin | Run a scheduled job now: "reminders" or "monthly-report" |  |
| GET | `/api/admin/jobs/status/{task_id}` | admin | Status of a background job |  |

### Examiner

| Method | Endpoint | Auth | Purpose | Query / body |
|---|---|---|---|---|
| GET | `/api/examiner/dashboard` | examiner | Assigned exams, slots, booked students and pending evaluations |  |
| GET | `/api/examiner/exams` | examiner | Examinations assigned to me |  |
| GET | `/api/examiner/exams/{exam_id}` | examiner | One assigned examination with my slots |  |
| POST | `/api/examiner/exams/{exam_id}/slots` | examiner | Create a slot (only during slot creation) | body: `date`*, `start_time`*, `end_time`*, `capacity`*, `venue`, `meeting_link` |
| PUT | `/api/examiner/slots/{slot_id}` | examiner | Update my slot (before anyone books) | body: `date`*, `start_time`*, `end_time`*, `capacity`*, `venue`, `meeting_link` |
| DELETE | `/api/examiner/slots/{slot_id}` | examiner | Remove my slot (before anyone books) |  |
| POST | `/api/examiner/slots/{slot_id}/complete` | examiner | Mark a slot's examination as completed |  |
| GET | `/api/examiner/bookings` | examiner | Students booked into my slots | query: `q`, `exam_id`, `status`, `page`, `per_page` |
| GET | `/api/examiner/bookings/{booking_id}` | examiner | One booked student with the rubric and evaluation |  |
| POST | `/api/examiner/bookings/{booking_id}/evaluation` | examiner | Submit or correct marks and remarks | body: `remarks`*, `scores`* |
| POST | `/api/examiner/bookings/{booking_id}/absent` | examiner | Mark a student absent |  |
| GET | `/api/examiner/evaluations` | examiner | Evaluations I have submitted | query: `page`, `per_page` |

### Student

| Method | Endpoint | Auth | Purpose | Query / body |
|---|---|---|---|---|
| GET | `/api/student/dashboard` | student | Available exams and slots, upcoming exams, published results |  |
| GET | `/api/student/courses` | student | Active courses (for the filter) |  |
| GET | `/api/student/exams` | student | Search and filter examinations (Redis cached) | query: `q`, `exam_type`, `status`, `course_id` |
| GET | `/api/student/exams/{exam_id}` | student | Examination details with schedule and rubric (Redis cached) |  |
| POST | `/api/student/bookings` | student | Book a slot | body: `slot_id`* |
| GET | `/api/student/bookings` | student | My complete booking history | query: `status`, `page`, `per_page` |
| POST | `/api/student/bookings/{booking_id}/cancel` | student | Cancel a booking (before the booking deadline) |  |
| GET | `/api/student/results` | student | My published results |  |
| GET | `/api/student/results/{booking_id}` | student | Scorecard of one published result |  |
| POST | `/api/student/exports` | student | Start the CSV export of my history (Celery job) |  |
| GET | `/api/student/exports/{task_id}` | student | Status of my CSV export |  |
| GET | `/api/student/exports/{task_id}/download` | student | Download my CSV export |  |
## Examples

```bash
# Log in and keep the token
TOKEN=$(curl -s -X POST http://localhost:5001/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"priya@student.com","password":"student123"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")

# Book a slot
curl -s -X POST http://localhost:5001/api/student/bookings \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"slot_id": 7}'
# 201 {"message": "Booked SQL Lab Practical on 22 Nov 2026, 10:00-12:00.", "booking": {...}}
# 409 {"message": "You have already booked a slot for this examination.", "error": "conflict", "status": 409}

# Evaluate (examiner): marks per rubric id
curl -s -X POST http://localhost:5001/api/examiner/bookings/8/evaluation \
  -H "Authorization: Bearer $EXAMINER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"scores": {"6": 8, "7": 7, "8": 4}, "remarks": "Solid demo."}'
# 200 {"message": "Evaluation saved: 76 / 100. Students see it after the admin publishes results.", ...}
```

## Business rules enforced by the API

- Examination status flow: Draft → Slot Creation → Booking Open → Closed → Completed
  (`open_slot_creation` needs ≥1 examiner and rubric weightages totalling 100%;
  `open_booking` needs ≥1 slot; `complete` needs no student still waiting).
- Examiners create slots only during *Slot Creation* **and** inside the slot-creation dates;
  slots must be on/after the booking start date, at least the exam duration long, and must not
  overlap the examiner's other slots. Slots can be edited/removed only before anyone books.
- Students book only while *Booking Open* **and** inside the booking dates; one active booking
  per examination (also a unique index in SQLite); no overlapping bookings across examinations;
  seats are taken with one atomic `UPDATE … WHERE available_seats > 0` (no overbooking); a slot
  becomes *Full* automatically and *Available* again after a cancellation.
- Students cancel only active bookings, before the booking deadline and the slot date.
- Examiners evaluate only students in their own slots, on/after the exam date; marks must be
  within each criterion's maximum. Total = Σ(marks ÷ criterion max × weightage), scaled to the
  exam's maximum marks. Published results cannot be changed; rubrics lock after the first evaluation.
- Students see marks only after the admin publishes results.
- Every booking change (booked, cancelled, rescheduled, examiner changed, evaluated, absent) is
  written to the booking's history with who did it.
