# 🎓 Examination Management Portal

A full-stack web application for running slot-based examinations (vivas, practicals, project demos
and assessments) from start to finish.

An **Admin** sets up courses, examinations and grading rubrics. **Examiners** publish time slots and
evaluate students against the rubric. **Students** book slots, get email reminders, and view and
download their results.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-database-003B57?logo=sqlite&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-cache%20%2B%20broker-DC382D?logo=redis&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.6-37814A?logo=celery&logoColor=white)
![Tests](https://img.shields.io/badge/tests-115%20passing-brightgreen)

---

## Table of contents

1. [Highlights](#highlights)
2. [Features](#features)
3. [How an examination works](#how-an-examination-works)
4. [Tech stack](#tech-stack)
5. [Architecture](#architecture)
6. [Data model](#data-model)
7. [Getting started (step by step)](#getting-started-step-by-step)
8. [Configuration](#configuration)
9. [Demo accounts and sample data](#demo-accounts-and-sample-data)
10. [Pages in the app](#pages-in-the-app)
11. [REST API](#rest-api)
12. [Background jobs](#background-jobs)
13. [Caching](#caching)
14. [Security](#security)
15. [Performance](#performance)
16. [Tests](#tests)
17. [Production build](#production-build)
18. [Troubleshooting](#troubleshooting)
19. [Known limitations and future work](#known-limitations-and-future-work)
20. [Project structure](#project-structure)
21. [Documentation](#documentation)
22. [Author](#author)

---

## Highlights

- **Three roles, one portal:** Admin, Examiner and Student, each with its own dashboard and pages.
- **Separate frontend and backend:** a Vue 3 single-page app talks to a JSON-only Flask REST API
  over HTTP with JWT authentication. Either one can be deployed on its own.
- **Safe booking:** seats are taken atomically, so there is no overbooking, double booking or
  time clash.
- **Rubric-based grading:** weighted criteria, automatic totals, and results students can see
  only after the admin publishes them.
- **Background jobs:** Celery sends daily reminders, a monthly report, CSV exports and email
  notifications.
- **Redis caching** with automatic invalidation; the API keeps working if Redis goes down.
- **115 automated tests**, an OpenAPI 3 spec, a Postman collection and full API docs.

## Features

### 👩‍💼 Admin

| Area | What the admin can do |
|---|---|
| Dashboard | Totals (courses, exams, examiners, students, slots, bookings, pending evaluations, published results), exams by status, most-booked exams, and **Chart.js** charts |
| Courses | Create, edit, delete, search and filter courses (code, name, credits, Active/Inactive) |
| Examinations | Create exams of type *Viva*, *Practical*, *Project Demo* or *Assessment*, with duration, maximum marks, instructions and a timeline (slot-creation window and booking window) |
| Life cycle | Move an exam through `Draft → Slot Creation → Booking Open → Closed → Completed` |
| Rubrics | Add, edit and remove grading criteria (max marks and % weightage) |
| Examiners | Add examiners (who can then log in), edit them, activate or deactivate them, see their workload, and assign them to exams |
| Students | Search students, view each student's full exam history, and activate or deactivate accounts |
| Slots | View all slots; reschedule a slot (booked students are emailed), change its examiner, or cancel it |
| Bookings | View every booking with filters, sorting and pagination; see its full change history; move a booking to another slot |
| Results | **Publish results** for an exam; students are emailed |
| Reports | Exam statistics, examiner workload and monthly summary, with charts |
| Search | One search box across students, examiners, exams and bookings |
| Jobs | Run the daily reminder or the monthly report now, and watch its status |

### 🧑‍🏫 Examiner

| Area | What the examiner can do |
|---|---|
| Dashboard | Assigned exams, upcoming slots, booked students and pending evaluations |
| Slots | Create time slots with capacity, venue and/or meeting link; edit or delete them until someone books |
| Bookings | See the students booked into each slot |
| Evaluation | Enter marks for each rubric criterion plus remarks; the total is calculated automatically; marks can be corrected until results are published |
| Attendance | Mark a student absent, and mark a slot as completed |
| History | List of all evaluations submitted |

### 🧑‍🎓 Student

| Area | What the student can do |
|---|---|
| Account | Self-register (name, email, roll number, program, phone), log in, and edit profile and password |
| Dashboard | Open exams, available slots, upcoming exams and published results |
| Browse | Search and filter exams by course, type and status; view the schedule, instructions and rubric |
| Booking | Book a slot; the server checks the booking window, capacity, duplicate bookings and time clashes |
| Cancel | Cancel a booking before the booking deadline |
| History | Full booking history |
| Results | Published results and a **printable / downloadable scorecard** with marks per criterion |
| Export | **Export exam history as CSV** (generated in the background, then downloadable and emailed) |

### ⚙️ Platform

- JWT login for all roles. The role and active flag are re-checked on **every** request, so a
  deactivated user is locked out immediately.
- Login lock-out after repeated wrong passwords (HTTP 429).
- HTML email notifications for bookings, cancellations, reschedules, results, reminders and
  exports, plus optional **Google Chat** webhook reminders.
- One error format for everything (`{"message", "error", "status"}`).
- Health check (`/api/health`) for the database, cache and job broker.
- Auto-generated **OpenAPI 3** document and endpoint list served by the API.
- Responsive Bootstrap UI and an installable **"Add to desktop"** web app (manifest + service worker).

## How an examination works

```
  Admin                         Examiner                     Student                 Admin
  ─────                         ────────                     ───────                 ─────
  Create exam (Draft)
  Add rubric (= 100%)
  Assign examiners
        │
        ▼
  Open slot creation ──────▶ Create slots
        │                    (date, time, capacity)
        ▼
  Open booking ────────────────────────────────────────▶ Book a slot
        │                                                  (reminder emails)
        ▼
  Close booking ───────────▶ Evaluate / mark absent
                             Complete slots
                                   │
                                   ▼
                                                                              Publish results
                                                                              Mark exam Completed
                                                                                     │
                                                                                     ▼
                                                         View result + scorecard
```

### Status values

| Entity | Statuses |
|---|---|
| Course | `Active`, `Inactive` |
| Examination | `Draft` → `Slot Creation` → `Booking Open` → `Closed` → `Completed` |
| Slot | `Available`, `Full`, `Cancelled`, `Completed` |
| Booking | `Booked`, `Cancelled`, `Completed`, `Absent` |
| Evaluation | `Submitted`, `Published` |

### Business rules enforced by the API

- **Moving between statuses:** opening slot creation needs at least one examiner and rubric
  weightages totalling 100%. Opening booking needs at least one slot. Completing an exam needs
  no student still waiting for evaluation.
- **Slots:** created only while the exam is in *Slot Creation* **and** within the slot-creation
  dates. A slot must fall on or after the booking start date, be at least as long as the exam,
  and not overlap the examiner's other slots. Slots can be edited or removed only before anyone books.
- **Booking:** allowed only while the exam is *Booking Open* **and** within the booking dates.
  A student can hold one active booking per exam (also enforced by a unique index in the
  database) and no overlapping bookings across exams. Seats are taken with one atomic
  `UPDATE … WHERE available_seats > 0`, so a slot can never be overbooked. A slot becomes *Full*
  automatically and *Available* again after a cancellation.
- **Cancelling:** only active bookings, before the booking deadline and the slot date.
- **Evaluation:** an examiner can evaluate only students in their own slots, on or after the exam
  date, with marks within each criterion's maximum. Rubrics lock after the first evaluation, and
  published results cannot be changed.
- **Scoring:**
  `Total = Σ (marks ÷ criterion max × weightage)`, scaled to the exam's maximum marks.
- **Visibility:** students see marks only after the admin publishes results.
- **Audit trail:** every booking change (booked, cancelled, rescheduled, examiner changed,
  evaluated, absent) is recorded with who made it.

## Tech stack

| Layer | Technology |
|---|---|
| Backend API | **Flask 3.1** (JSON only, no server-rendered pages) |
| ORM / Database | **Flask-SQLAlchemy 3.1** on **SQLite** (tables and indexes are created by code) |
| Authentication | **Flask-JWT-Extended 4.7** (`Authorization: Bearer <token>`) |
| Caching | **Redis** via **Flask-Caching 2.3** |
| Background jobs | **Celery 5.6** with Redis as broker and result store (worker + beat scheduler) |
| Email | SMTP with **Jinja2** HTML templates ([Mailpit](https://github.com/axllent/mailpit) for local testing) |
| Frontend | **Vue 3.5** + **Vue Router 4.5**, built with **Vite 6** |
| Styling | **Bootstrap 5.3** |
| Charts | **Chart.js 4.4** |
| Testing | Python **unittest** (115 tests) |

Backend dependencies are pinned in [`backend/requirements.txt`](backend/requirements.txt). Frontend
dependencies use exact versions in [`frontend/package.json`](frontend/package.json) and are locked in
`package-lock.json`. CORS, `.env` loading and the tests use only the Python standard library.

## Architecture

The frontend and backend are **two independent applications** that communicate only over a REST API.

```
┌───────────────────────────────┐                    ┌──────────────────────────────────────────┐
│  frontend/   Vue 3 + Vite     │  HTTP + JSON, JWT  │  backend/   Flask REST API               │
│  http://127.0.0.1:8080        │ ─────────────────▶ │  http://localhost:5001                   │
│                               │                    │                                          │
│  views/  ─▶ api/index.js      │                    │  routes ─▶ middleware ─▶ controllers     │
│             api/client.js     │                    │        ─▶ services ─▶ models ─▶ SQLite   │
└───────────────────────────────┘                    └───────────────────┬──────────────────────┘
                                                                         │
                                                ┌────────────────────────┼─────────────────────┐
                                                ▼                        ▼                     ▼
                                          Redis (cache)        Celery worker + beat      SMTP / Google Chat
```

| Backend layer | Responsibility |
|---|---|
| `routes/` | URL tables: `METHOD + path → controller`, one file per role |
| `middleware/` | JWT authentication and role guard, CORS and security headers, every error turned into JSON |
| `controllers/` | Read the request, call a service, return JSON |
| `schemas.py` | Validate and clean request bodies |
| `services/` | Business rules and all database access |
| `models.py` | SQLAlchemy tables |
| `tasks.py` / `mailer.py` | Celery jobs, email and Google Chat |

On the frontend, every page uses a single HTTP client ([`src/api/client.js`](frontend/src/api/client.js)),
which adds the base URL, token, timeout and error handling, and one function per endpoint
([`src/api/index.js`](frontend/src/api/index.js)).

## Data model

| Table | Holds |
|---|---|
| `users` | Every account (admin, examiner, student): name, email, password hash, role, active flag |
| `examiner_profiles` | Examiner details (department, designation) |
| `student_profiles` | Student details (roll number, program) |
| `courses` | Course code, name, credits, status |
| `examinations` | Exam of a course: type, duration, max marks, instructions, timeline, status |
| `rubrics` | Grading criteria of an exam: max marks and weightage |
| `slots` | Examiner time slots: date, time, capacity, available seats, venue / meeting link, status |
| `bookings` | A student's booking of a slot, with status |
| `booking_logs` | Full history of each booking (what changed, by whom, when) |
| `evaluations` | Marks, total and remarks for a booking (Submitted / Published) |
| `rubric_scores` | Marks per rubric criterion within an evaluation |

```
Course 1──* Examination 1──* Rubric
                 │  *──* Examiner (assigned)
                 └──1──* Slot 1──* Booking *──1 Student
                                     │ 1──* BookingLog
                                     └ 1──1 Evaluation 1──* RubricScore
```

---

## Getting started (step by step)

### 1. Install the prerequisites

| Tool | Version | Install (macOS) | Install (Ubuntu/Debian) |
|---|---|---|---|
| Python | 3.9 or newer | `brew install python` | `sudo apt install python3 python3-venv` |
| Node.js + npm | 18.18 or newer | `brew install node` | [nodejs.org](https://nodejs.org) |
| Redis | any recent | `brew install redis` | `sudo apt install redis-server` |
| Mailpit *(optional, catches emails)* | any | `brew install mailpit` | [Mailpit releases](https://github.com/axllent/mailpit/releases) |

> Redis is optional for a quick look. See [Run without Redis](#run-without-redis-quick-look).

### 2. Clone the repository

```bash
git clone https://github.com/sanket04agrawal/exam-management-portal.git
cd exam-management-portal
```

### 3. Set up the backend

```bash
python3 -m venv venv
source venv/bin/activate              # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt

cp backend/.env.example backend/.env
```

Open `backend/.env` and replace `SECRET_KEY` and `JWT_SECRET_KEY` with real random values:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 4. Set up the frontend

```bash
cp frontend/.env.example frontend/.env
cd frontend
npm install
cd ..
```

### 5. Load demo data (optional, recommended)

```bash
cd backend
python seed.py          # ⚠️ deletes any existing data and creates demo users, courses and exams
cd ..
```

If you skip this step, the API still creates the admin account (`admin@emp.com` / `admin123`, or
the values in `backend/.env`) on first start.

### 6. Start everything

Open **six terminal tabs** from the project folder. In tabs 3, 4 and 5, run
`source venv/bin/activate` first.

| Tab | Run in | Command | What it is |
|---|---|---|---|
| 1 | anywhere | `redis-server` | Redis: cache and job queue |
| 2 | anywhere | `mailpit` | Email inbox at **http://localhost:8025** |
| 3 | `backend/` | `python run.py` | **API** at **http://localhost:5001** |
| 4 | `backend/` | `celery -A celery_worker.celery_app worker --loglevel=info` | Runs background jobs |
| 5 | `backend/` | `celery -A celery_worker.celery_app beat --loglevel=info` | Triggers scheduled jobs |
| 6 | `frontend/` | `npm run dev` | **Web app** at **http://127.0.0.1:8080** (hot reload) |

### 7. Check it works

```bash
curl http://localhost:5001/api/health
# {"status": "ok", "checks": {"database": ..., "cache": ..., "broker": ...}}
```

Then open **http://127.0.0.1:8080** and log in with one of the [demo accounts](#demo-accounts-and-sample-data).

**Try it out:**

1. Log in as a **student** (`priya@student.com` / `student123`) → *Exams* → open an exam with
   *Booking Open* → book a slot → check the confirmation email in Mailpit.
2. Log in as an **examiner** (`ananya@emp.com` / `examiner123`) → *Bookings* → evaluate a student.
3. Log in as the **admin** (`admin@emp.com` / `admin123`) → open the exam → **Publish results**.
4. Back as the student → *Results* → open the scorecard and print it.

### Run without Redis (quick look)

To try the app with only the API and the frontend (no Redis, Celery or Mailpit):

```bash
echo "CACHE_TYPE=SimpleCache" >> backend/.env
```

Then start only tab 3 (`python run.py`) and tab 6 (`npm run dev`). Everything works except the
background jobs: CSV export and "run job now" return a clear `503` message, and emails are not
delivered.

---

## Configuration

Each app has **its own** settings file. Both are git-ignored, so copy them from the
`.env.example` templates.

- `backend/.env` holds the **secrets** (signing keys, admin password, SMTP password) and is read
  only by the backend. Restart the API and the Celery worker after changing it.
- `frontend/.env` holds only **public** values and is read only by Vite. Restart `npm run dev`,
  or rebuild, after changing it.

> ⚠️ **Never put a secret in `frontend/.env`.** Vite copies every `VITE_*` value into the
> JavaScript that users download.

<details>
<summary><b>backend/.env settings</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `SECRET_KEY`, `JWT_SECRET_KEY` | dev values (a warning is logged) | Signing secrets; **set real ones** |
| `JWT_EXPIRES_HOURS` | `12` | How long a login token is valid |
| `FLASK_DEBUG`, `API_HOST`, `API_PORT` | `false`, `127.0.0.1`, `5001` | API server |
| `CORS_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` | Frontend addresses allowed to call the API |
| `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` | `Administrator`, `admin@emp.com`, `admin123` | The single admin, created on first start |
| `DATABASE_URL` | `sqlite:///exam_portal_v2.db` (stored in `backend/instance/`) | SQLite database file |
| `REDIS_URL` | `redis://localhost:6379` | Cache (db 2), Celery broker (db 0), results (db 1) |
| `CACHE_TYPE` | Redis | Set `SimpleCache` to run without Redis |
| `MAIL_SERVER`, `MAIL_PORT` | `localhost`, `1025` | SMTP server (Mailpit by default) |
| `MAIL_USERNAME`, `MAIL_PASSWORD` | empty | SMTP login for a real provider |
| `MAIL_USE_TLS`, `MAIL_USE_SSL` | `false`, `false` | SMTP encryption |
| `MAIL_SENDER` | `Examination Portal <noreply@emp.com>` | "From" address |
| `TIMEZONE`, `REMINDER_HOUR`, `REPORT_HOUR` | `Asia/Kolkata`, `8`, `9` | Job schedule |
| `GCHAT_WEBHOOK_URL` | empty | Optional Google Chat space webhook for reminders |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCK_SECONDS` | `10`, `900` | Login lock-out |

**Sending real email (e.g. Gmail):** turn on 2-Step Verification, create an App Password, then set

```ini
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=yourname@gmail.com
MAIL_PASSWORD=your-16-character-app-password
MAIL_SENDER=Examination Portal <yourname@gmail.com>
```

Test it with `python send_test_email.py you@example.com` (run from `backend/`).

</details>

<details>
<summary><b>frontend/.env settings</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:5001/api` | Where the API is |
| `VITE_REQUEST_TIMEOUT_MS` | `20000` | Request timeout in milliseconds |
| `VITE_SHOW_DEMO_ACCOUNTS` | `true` in `.env.example` | Show demo logins on the login page (turn off outside demos) |
| `FRONTEND_HOST`, `FRONTEND_PORT` | `127.0.0.1`, `8080` | Dev and preview server address |

</details>

## Demo accounts and sample data

Created by `python seed.py`:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@emp.com` | `admin123` |
| Examiner | `ananya@emp.com`, `rahul@emp.com`, `kavita@emp.com` | `examiner123` |
| Examiner (deactivated) | `arjun@emp.com` | `examiner123` |
| Student | `priya@student.com`, `aman@student.com`, `neha@student.com`, `rohan@student.com`, `sara@student.com`, `vikram@student.com` | `student123` |

The sample data includes four courses (Modern Application Development II, Database Management
Systems, Mathematics for Data Science, and an inactive English II), plus exams in **every** status:
Draft, Slot Creation, Booking Open, Closed with evaluations pending, and Completed with published
results. All dates are relative to the day you run the seed, so the demo always looks current.
New passwords must be at least 8 characters.

## Pages in the app

| Role | Pages |
|---|---|
| Everyone | Home, Login, Register (students), Profile |
| Admin | Dashboard · Courses · Examinations (list, create/edit, detail with rubric, examiners, slots and bookings) · Examiners · Students (list and detail) · Slots · Bookings (list and detail with history) · Reports · Search |
| Examiner | Dashboard · My examinations (with slot management) · Booked students · Evaluate · My evaluations |
| Student | Dashboard · Examinations (browse and detail) · My bookings · Results · Scorecard |

Pages check the user's role, and users are sent to their own dashboard after login.

## REST API

- **Base URL:** `http://localhost:5001`
- **Authentication:** `POST /api/auth/login` returns a JWT. Send it as `Authorization: Bearer <token>`.
- **Role groups:** `/api/admin/*`, `/api/examiner/*` and `/api/student/*` are each guarded by
  role middleware; calling another role's endpoint returns `403`.
- **Requests:** JSON bodies up to 1 MB; dates `YYYY-MM-DD`, times `HH:MM`.
- **Lists:** pass `page` and `per_page` (default 20, max 100) to paginate; `sort=-field` sorts
  descending; `q` searches.
- **Errors:** always the same shape:

  ```json
  { "message": "You have already booked a slot for this examination.", "error": "conflict", "status": 409 }
  ```

  | Status | When |
  |---|---|
  | 400 | Invalid input |
  | 401 | Missing, invalid or expired token; wrong password; inactive account |
  | 403 | Wrong role, or someone else's resource |
  | 404 | Record or route not found |
  | 409 | Conflict: duplicate, slot full, overlap, locked rubric, invalid status change |
  | 413 | Body over 1 MB |
  | 429 | Too many failed logins |
  | 503 | Redis/Celery needed for a job is unreachable |

**Example:**

```bash
# Log in and keep the token
TOKEN=$(curl -s -X POST http://localhost:5001/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"priya@student.com","password":"student123"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")

# Book a slot
curl -s -X POST http://localhost:5001/api/student/bookings \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"slot_id": 7}'
```

<details>
<summary><b>All endpoints (66)</b></summary>

**System**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API name, version and useful links |
| GET | `/api/health` | Health of database, cache and job broker |
| GET | `/api/docs` | List of every endpoint |
| GET | `/api/docs/openapi.json` | OpenAPI 3 document |

**Auth**

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/login` | Log in (any role) and receive a JWT |
| POST | `/api/auth/register` | Student self-registration |
| GET | `/api/auth/me` | The logged-in user |
| PUT | `/api/auth/profile` | Update own profile and password |
| GET | `/api/auth/meta` | Dropdown values: exam types and statuses |

**Admin**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/admin/dashboard` | Counts and chart data |
| GET / POST | `/api/admin/courses` | List/search or create courses |
| PUT / DELETE | `/api/admin/courses/{id}` | Update or delete a course |
| GET / POST | `/api/admin/exams` | List/filter or create examinations |
| GET / PUT / DELETE | `/api/admin/exams/{id}` | Exam detail, update or delete |
| POST | `/api/admin/exams/{id}/status` | Change exam status |
| PUT | `/api/admin/exams/{id}/examiners` | Assign examiners |
| POST | `/api/admin/exams/{id}/publish` | Publish results |
| POST | `/api/admin/exams/{id}/rubrics` | Add a rubric criterion |
| PUT / DELETE | `/api/admin/rubrics/{id}` | Update or remove a rubric criterion |
| GET / POST | `/api/admin/examiners` | List or add examiners |
| PUT | `/api/admin/examiners/{id}` | Edit / activate / deactivate an examiner |
| GET | `/api/admin/students` | List/search students |
| GET | `/api/admin/students/{id}` | Student with full exam history |
| PUT | `/api/admin/students/{id}/status` | Activate / deactivate a student |
| GET | `/api/admin/slots` | All slots |
| PUT | `/api/admin/slots/{id}/reschedule` | Reschedule a slot |
| PUT | `/api/admin/slots/{id}/examiner` | Change a slot's examiner |
| POST | `/api/admin/slots/{id}/cancel` | Cancel a slot |
| GET | `/api/admin/bookings` | All bookings (filter, sort, paginate) |
| GET | `/api/admin/bookings/{id}` | Booking detail with history |
| PUT | `/api/admin/bookings/{id}/reschedule` | Move a booking to another slot |
| GET | `/api/admin/search` | Global search |
| GET | `/api/admin/reports` | Statistics, workload, monthly summary |
| POST | `/api/admin/jobs/{name}` | Run `reminders` or `monthly-report` now |
| GET | `/api/admin/jobs/status/{task_id}` | Job status |

**Examiner**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/examiner/dashboard` | Assigned exams, slots, pending evaluations |
| GET | `/api/examiner/exams` | My examinations |
| GET | `/api/examiner/exams/{id}` | One exam with my slots |
| POST | `/api/examiner/exams/{id}/slots` | Create a slot |
| PUT / DELETE | `/api/examiner/slots/{id}` | Update or delete my slot |
| POST | `/api/examiner/slots/{id}/complete` | Mark a slot completed |
| GET | `/api/examiner/bookings` | Students booked into my slots |
| GET | `/api/examiner/bookings/{id}` | One booking with rubric and evaluation |
| POST | `/api/examiner/bookings/{id}/evaluation` | Submit or correct marks |
| POST | `/api/examiner/bookings/{id}/absent` | Mark a student absent |
| GET | `/api/examiner/evaluations` | My submitted evaluations |

**Student**

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/student/dashboard` | Open exams, upcoming exams, results |
| GET | `/api/student/courses` | Active courses |
| GET | `/api/student/exams` | Search/filter examinations (cached) |
| GET | `/api/student/exams/{id}` | Exam detail with schedule and rubric (cached) |
| GET / POST | `/api/student/bookings` | My booking history, or book a slot |
| POST | `/api/student/bookings/{id}/cancel` | Cancel a booking |
| GET | `/api/student/results` | My published results |
| GET | `/api/student/results/{booking_id}` | Scorecard |
| POST | `/api/student/exports` | Start a CSV export |
| GET | `/api/student/exports/{task_id}` | Export status |
| GET | `/api/student/exports/{task_id}/download` | Download the CSV |

</details>

Full request and response details: **[docs/API.md](docs/API.md)** ·
**[docs/openapi.json](docs/openapi.json)** (open it in [Swagger Editor](https://editor.swagger.io)) ·
**[Postman collection](docs/Exam_Portal_API.postman_collection.json)**.

## Background jobs

Celery runs these jobs, with Redis as the broker. Beat triggers the scheduled ones.

| Job | When | How to try it |
|---|---|---|
| **Daily reminder** of exams today and tomorrow (name, time, examiner, instructions), by email and optionally Google Chat | Every day at 08:00 | Admin dashboard → **Send daily reminders now** → check Mailpit |
| **Monthly report** (HTML email to the admin; a copy is saved in `backend/reports/`) | 1st of each month at 09:00 | Admin dashboard → **Send monthly report now** |
| **CSV export** of a student's exam history | When the student clicks **Export history as CSV** | Wait for the alert → **Download** (also emailed) |
| **Notifications** for booking, cancellation, reschedule and published results | When they happen | Book a slot → check Mailpit |

Job endpoints return `202` with a `task_id`; the UI polls the status until the job finishes.
To see beat fire during a demo, set e.g. `crontab(minute='*')` in the beat schedule in
`backend/app/config.py`.

## Caching

| Cached data ([`cache_service.py`](backend/app/services/cache_service.py)) | Used for | Expiry |
|---|---|---|
| Visible examinations | Student exam list, search, dashboard | 5 min |
| Examination details | Student exam page | 5 min |
| Examination schedule (slots) | Student exam page, dashboard | 2 min |
| Examination rubric | Student exam page | 10 min |

Any change to an exam, slot, booking or rubric clears that exam's cache entries. Course and
examiner changes clear all of them, so students never see stale seats or names. If Redis goes
down, reads fall back to the database instead of failing.

## Security

| Area | Protection |
|---|---|
| Secrets | Read from `backend/.env` (git-ignored); a warning is logged if dev secrets are used |
| Passwords | Stored as hashes; minimum 8 characters for new passwords |
| Authorization | Role guard on every route group, plus ownership checks (examiners only see their own slots, students only their own bookings and exports; other students' bookings return 404) |
| Brute force | Lock-out per email after repeated failed logins (`429`) |
| SQL injection | Every query uses SQLAlchemy parameters; sort fields are whitelisted |
| XSS | Vue escapes all output (no `v-html`); Content Security Policy on the frontend |
| CSRF | Not applicable: bearer tokens in a header, no cookies |
| Request size | 1 MB maximum (`413`) |
| Headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on JSON |
| Dependencies | Exact versions with a lock file; `npm audit` reports 0 vulnerabilities |

## Performance

Database queries were optimised (eager loading and new indexes on `bookings(status)`,
`bookings(booked_at)`, `evaluations(status)`, `examinations(booking_start)` and
`slots(examiner_id, date)`). SQL statements per request on the seed data:

| Endpoint | Before | After |
|---|---|---|
| `GET /api/admin/dashboard` | 56 | 19 |
| `GET /api/admin/bookings` | 40 | 3 |
| `GET /api/admin/reports` | 73 | 24 |
| `GET /api/admin/examiners` | 31 | 12 |
| `GET /api/admin/slots` | 14 | 3 |
| `GET /api/student/bookings` | 25 | 7 |

The "after" numbers stay roughly constant as the data grows.

## Tests

```bash
cd backend
source ../venv/bin/activate
python -m unittest discover -s tests -v
```

**115 tests** run in about 15 seconds and need neither Redis nor Mailpit. They use a temporary
SQLite file, an in-memory cache, Celery in eager mode and an in-memory email outbox.

| Test file | Covers |
|---|---|
| `test_auth.py` (18) | Login, registration, profile, role-based access, login lock-out |
| `test_admin.py` (40) | Courses, exams, timeline and status changes, rubrics, examiners, students, slots, bookings, results, search, reports |
| `test_examiner.py` (14) | Dashboard, slots with all timing rules, evaluation, absence |
| `test_student.py` (19) | Browse/search, booking rules (overbooking, duplicates, time clashes, windows), cancelling, history, results, CSV export |
| `test_cache.py` (3) | Serving from cache, invalidation on change, API keeps working when the cache fails |
| `test_mailer.py` (4) | SMTP connection modes (with a fake SMTP server, no real email sent) |
| `test_config.py` (3) | The `.env` file reader |
| `test_api_conventions.py` (14) | CORS, error format, security headers, health check, API docs |

## Production build

```bash
cd frontend
npm run build      # writes the finished site to frontend/dist/
npm run preview    # serves dist/ at http://127.0.0.1:8080 to check it
```

- `frontend/dist/` is plain static files that any web server or static host can serve.
- `VITE_*` values are fixed at build time, so rebuild after changing `frontend/.env`.
- Add the address that serves the frontend to the backend's `CORS_ORIGINS`.
- The "Add to desktop" service worker is active only in the built version.
- In production, set `FLASK_DEBUG=false`, use real secrets, and run the API behind a production
  WSGI server.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Address already in use` on port 5000 | The API uses port **5001** by default because macOS uses port 5000 for AirPlay Receiver |
| Browser shows a CORS error | Add the frontend's exact address (e.g. `http://127.0.0.1:8080`) to `CORS_ORIGINS` in `backend/.env` and restart the API |
| CSV export or "run job now" returns 503 | Redis or the Celery worker isn't running; start tabs 1 and 4 |
| No emails arrive | Start Mailpit and open http://localhost:8025 (emails are caught there, not delivered) |
| Frontend still uses old settings | Restart `npm run dev`, or rebuild, after changing `frontend/.env` |
| Warning about dev secrets in the API log | Set real `SECRET_KEY` and `JWT_SECRET_KEY` in `backend/.env` |
| Want a clean database | Run `python seed.py` in `backend/` (this deletes all data) |

## Known limitations and future work

- The JWT is stored in `localStorage`; httpOnly cookies with CSRF tokens would be stronger.
- Components use string templates compiled in the browser, so the CSP needs `'unsafe-eval'`.
  Converting them to `.vue` single-file components would remove this and shrink the bundle.
- There is no token refresh or revocation; logout is client-side (deactivated accounts are still
  blocked immediately).
- Login lock-out is per email, not per IP address.
- Exported CSV files are not cleaned up automatically.
- Student exam search is not paginated (fine for course-sized data).
- The monthly report is HTML only (no PDF), and there are no SMS reminders.

## Project structure

```
exam-management-portal/
├── backend/
│   ├── run.py                  Start the API (python run.py)
│   ├── celery_worker.py        Celery entry point
│   ├── seed.py                 Reset the database with demo data
│   ├── send_test_email.py      Check the SMTP settings
│   ├── requirements.txt        Pinned Python dependencies
│   ├── .env.example            Backend settings template
│   ├── app/
│   │   ├── __init__.py         create_app(): extensions, middleware, routes, tables, admin
│   │   ├── config.py           Settings from environment variables / backend/.env, beat schedule
│   │   ├── extensions.py       SQLAlchemy, JWT and cache instances
│   │   ├── celery_app.py       Creates Celery from the Flask app (tasks run in app context)
│   │   ├── models.py           Database tables
│   │   ├── schemas.py          Request validation
│   │   ├── routes/             URL tables (auth, admin, examiner, student, system)
│   │   ├── middleware/         auth.py (JWT + role guard), cors.py, errors.py
│   │   ├── controllers/        HTTP layer, one file per role
│   │   ├── services/           Business rules: booking, slots, evaluation, cache, reports, ...
│   │   ├── utils/              Errors, validators, pagination, response helpers
│   │   ├── tasks.py            Celery jobs
│   │   ├── mailer.py           SMTP email and Google Chat webhook
│   │   ├── openapi.py          Builds the OpenAPI document from the route tables
│   │   └── templates/emails/   HTML email templates
│   └── tests/                  115 automated tests (unittest)
├── frontend/
│   ├── package.json            npm scripts and exact dependency versions
│   ├── vite.config.js          Dev/preview server, security headers, build settings
│   ├── index.html              Entry page
│   ├── .env.example            Frontend settings template
│   ├── public/                 Icons, manifest.json, sw.js ("Add to desktop")
│   └── src/
│       ├── main.js             Creates the Vue app, loads Bootstrap and styles
│       ├── router.js           Routes and role-based guards
│       ├── store.js            Shared state: logged-in user, token, toast messages
│       ├── config.js           Reads the VITE_* settings
│       ├── api/                HTTP client + one function per endpoint
│       ├── views/              Pages for each role
│       ├── components.js       Navbar, badges, charts, pagination
│       ├── mixins.js           Shared loading / error handling
│       ├── helpers.js          Formatting helpers
│       └── assets/style.css
└── docs/
    ├── API.md                  Full API reference
    ├── openapi.json            OpenAPI 3 specification
    ├── Exam_Portal_API.postman_collection.json
    └── AUDIT_REPORT.md         Audit, fixes and test results
```

## Documentation

| Document | Contents |
|---|---|
| [docs/API.md](docs/API.md) | Every endpoint, request/response formats, error codes, examples and business rules |
| [docs/openapi.json](docs/openapi.json) | Machine-readable OpenAPI 3 spec |
| [docs/Exam_Portal_API.postman_collection.json](docs/Exam_Portal_API.postman_collection.json) | Ready-to-run Postman collection with demo credentials |
| [docs/AUDIT_REPORT.md](docs/AUDIT_REPORT.md) | Code audit, defects fixed, verification and security review |

## Author

**Sanket Agrawal**
GitHub: [@sanket04agrawal](https://github.com/sanket04agrawal)
