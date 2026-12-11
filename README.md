# Examination Management Portal

A full-stack web application for running viva and slot-based examinations end to end.
An **Admin** sets up courses, examinations and grading rubrics; **Examiners** publish time slots
and evaluate students; **Students** book slots, get reminders and download their scorecards.

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)
![Vue.js](https://img.shields.io/badge/Vue.js-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?logo=bootstrap&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-cache%20%2B%20broker-DC382D?logo=redis&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.6-37814A?logo=celery&logoColor=white)
![Tests](https://img.shields.io/badge/tests-115%20passing-brightgreen)

---

## Table of contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Running the app](#running-the-app)
- [Configuration](#configuration)
- [Demo accounts](#demo-accounts)
- [Tests](#tests)
- [Background jobs](#background-jobs)
- [Caching](#caching)
- [API documentation](#api-documentation)
- [Project structure](#project-structure)
- [Author](#author)

## Features

### Admin
- Manage **courses**, **examinations** and **grading rubrics** (criteria with maximum marks)
- Move an examination through its life cycle:
  `Draft → Slot Creation → Booking Open → Closed → Completed`
- Add, edit and deactivate **examiners**; assign examiners to examinations
- View and activate/deactivate **students**, with each student's full exam history
- Oversee every **slot** and **booking**: reschedule, change the examiner or cancel
- **Publish results** once evaluations are complete
- Dashboard and reports with **Chart.js** charts, global search, and paginated, sortable lists
- Trigger the daily reminder and monthly report jobs on demand

### Examiner
- Create, edit and delete **time slots** (with capacity) for assigned examinations
- See bookings per slot and **evaluate** each student against the rubric
- **Mark absent** students and mark slots as completed
- Track all past evaluations

### Student
- Register, browse courses and search open examinations
- **Book a slot**, with built-in checks against overbooking, duplicate bookings, time clashes
  and closed booking windows
- Cancel bookings and see the full booking history
- View published **results** and a printable, downloadable **scorecard**
- **Export examination history as CSV**, generated in the background and also emailed

### Platform
- JWT authentication with role checks on every request, plus login lock-out after repeated failures
- Email notifications for bookings, cancellations, reschedules, results and reminders
  (HTML templates), with optional Google Chat webhook reminders
- Redis caching with automatic invalidation, so students never see stale seats
- Consistent JSON error format, health-check endpoint and an auto-generated OpenAPI 3 spec
- Responsive UI and an installable "Add to desktop" web app (manifest + service worker)

## Tech stack

| Layer | Technology |
|---|---|
| Backend API | Flask 3 (JSON only, no server-rendered pages) |
| Frontend | Vue 3 + Vue Router, built with Vite |
| Styling | Bootstrap 5 |
| Database | SQLite via Flask-SQLAlchemy |
| Authentication | Flask-JWT-Extended (`Authorization: Bearer <token>`) |
| Caching | Redis via Flask-Caching |
| Background jobs | Celery + Redis (worker and beat scheduler) |
| Email | SMTP with Jinja2 HTML templates (Mailpit for local development) |
| Charts | Chart.js |
| Testing | Python `unittest` |

## Architecture

The frontend and backend are two independent applications that communicate only over a REST API.

```
┌──────────────────────────┐   HTTP + JSON (JWT)    ┌──────────────────────────────────────┐
│  frontend/  Vue 3 + Vite │ ─────────────────────▶ │  backend/  Flask REST API            │
│  port 8080               │                        │  port 5001                           │
│  src/api/client.js       │                        │  routes → middleware → controllers   │
└──────────────────────────┘                        │        → services → models → SQLite  │
                                                    └───────────────┬──────────────────────┘
                                                                    │
                                              Redis (cache) · Celery (jobs) · SMTP (email)
```

- **Routes** map `METHOD + path` to a controller, one file per role.
- **Middleware** handles JWT authentication and role guards, CORS, and converts every error to JSON.
- **Controllers** read the request, call a service and return JSON.
- **Services** hold the business rules and all database access.

## Getting started

### Prerequisites

- Python 3.9 or newer
- Node.js 18.18 or newer (npm comes with it)
- Redis (`brew install redis` on macOS, or your system's package manager)
- *(Optional)* [Mailpit](https://github.com/axllent/mailpit) to catch outgoing emails locally

### Installation

```bash
git clone https://github.com/sanket04agrawal/exam-management-portal.git
cd exam-management-portal

# Backend
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env     # then set real SECRET_KEY and JWT_SECRET_KEY values

# Frontend
cp frontend/.env.example frontend/.env
cd frontend && npm install && cd ..

# (Optional) load demo data. WARNING: this deletes existing data
cd backend && python seed.py && cd ..
```

Generate secrets with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Running the app

Start each service in its own terminal. Activate the virtual environment
(`source venv/bin/activate`) in the backend terminals.

| # | Directory | Command | Purpose |
|---|---|---|---|
| 1 | any | `redis-server` | Cache and job broker |
| 2 | any | `mailpit` | Local email inbox at http://localhost:8025 |
| 3 | `backend/` | `python run.py` | **API** at http://localhost:5001 (health: `/api/health`) |
| 4 | `backend/` | `celery -A celery_worker.celery_app worker --loglevel=info` | Background jobs |
| 5 | `backend/` | `celery -A celery_worker.celery_app beat --loglevel=info` | Scheduled jobs |
| 6 | `frontend/` | `npm run dev` | **UI** at http://127.0.0.1:8080 (hot reload) |

**Production build of the frontend:**

```bash
cd frontend
npm run build      # outputs static files to frontend/dist/
npm run preview    # serves dist/ at http://127.0.0.1:8080
```

Notes:

- The API works on its own; use curl, Postman or the OpenAPI spec without the frontend.
- `frontend/dist/` is plain static files that any web server can host. `VITE_*` values are fixed
  at build time, so rebuild after changing `frontend/.env`. The address that serves the frontend
  must be listed in the backend's `CORS_ORIGINS`.
- Without Redis the API still answers (reads fall back to SQLite), but CSV export and
  "run job now" return a clear `503`. Set `CACHE_TYPE=SimpleCache` in `backend/.env` to run the
  API without Redis entirely.
- Port 5001 is the default because macOS uses port 5000 for AirPlay Receiver.

## Configuration

Each app has its own settings file. `backend/.env` holds the secrets and is read only by the
backend. `frontend/.env` holds only public values and is read only by Vite. Both are git-ignored;
copy them from the `.env.example` templates.

> **Never put a secret in `frontend/.env`.** Vite copies every `VITE_*` value into the
> JavaScript that users download.

<details>
<summary><b>backend/.env</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `SECRET_KEY`, `JWT_SECRET_KEY` | dev values (a warning is logged) | Signing secrets; set real ones |
| `FLASK_DEBUG`, `API_HOST`, `API_PORT` | `false`, `127.0.0.1`, `5001` | API server |
| `CORS_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` | Frontends allowed to call the API |
| `DATABASE_URL` | `sqlite:///exam_portal_v2.db` (in `backend/instance/`) | SQLite file |
| `REDIS_URL` | `redis://localhost:6379` | Cache (db 2), broker (db 0), results (db 1) |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | `admin@emp.com`, `admin123` | The single admin, created on first start |
| `MAIL_SERVER`, `MAIL_PORT` | `localhost`, `1025` | SMTP server (Mailpit by default) |
| `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_USE_TLS`, `MAIL_USE_SSL` | empty, empty, `false`, `false` | SMTP login and encryption for a real provider (e.g. Gmail: port 587 + TLS + App Password) |
| `MAIL_SENDER` | `Examination Portal <noreply@emp.com>` | From address |
| `REMINDER_HOUR`, `REPORT_HOUR`, `TIMEZONE` | `8`, `9`, `Asia/Kolkata` | Job schedule |
| `GCHAT_WEBHOOK_URL` | empty | Optional Google Chat reminders |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCK_SECONDS` | `10`, `900` | Login lock-out |

Restart the API and the Celery worker after changing `backend/.env`.
Check your SMTP settings with `python send_test_email.py you@example.com`.

</details>

<details>
<summary><b>frontend/.env</b></summary>

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:5001/api` | Where the API is |
| `VITE_REQUEST_TIMEOUT_MS` | `20000` | Request timeout |
| `VITE_SHOW_DEMO_ACCOUNTS` | `true` in `.env.example` | Show demo logins on the login page (turn off outside demos) |
| `FRONTEND_HOST`, `FRONTEND_PORT` | `127.0.0.1`, `8080` | Dev and preview server |

Restart `npm run dev` after changing `frontend/.env`.

</details>

## Demo accounts

Available after running `python seed.py`:

| Role | Email | Password |
|---|---|---|
| Admin | `admin@emp.com` | `admin123` |
| Examiner | `ananya@emp.com`, `rahul@emp.com`, `kavita@emp.com` | `examiner123` |
| Examiner (deactivated) | `arjun@emp.com` | `examiner123` |
| Student | `priya@student.com`, `aman@student.com`, `neha@student.com`, `rohan@student.com`, `sara@student.com`, `vikram@student.com` | `student123` |

The seed data covers every examination status (Draft, Slot Creation, Booking Open, Closed with
evaluations pending, and Completed with published results). All dates are relative to the day
you run it. New passwords must be at least 8 characters.

## Tests

```bash
cd backend
python -m unittest discover -s tests -v
```

115 tests run in about 15 seconds and need neither Redis nor Mailpit. They use a temporary SQLite
file, an in-memory cache, Celery in eager mode and an in-memory email outbox. They cover
authentication and roles, every admin, examiner and student workflow, the booking rules
(overbooking, duplicates, time clashes, booking windows), jobs and CSV export, caching and cache
failures, CORS, the error format and OpenAPI completeness.

## Background jobs

| Job | When | How to try it |
|---|---|---|
| Daily reminder (exams today/tomorrow: name, time, examiner, instructions) | Daily at 08:00 | Admin dashboard → **Send daily reminders now** → check Mailpit |
| Monthly report (HTML email to admin, copy saved in `backend/reports/`) | 1st of each month at 09:00 | Admin dashboard → **Send monthly report now** |
| Examination history CSV export | When a student clicks **Export history as CSV** | Wait for the alert → **Download** (also emailed) |
| Booking, cancellation, reschedule and result emails | As they happen | Book a slot → check Mailpit |

To see the beat scheduler fire during a demo, set e.g. `crontab(minute='*')` in
`backend/app/config.py`.

## Caching

| Cached data (`app/services/cache_service.py`) | Used for | Expiry |
|---|---|---|
| Visible examinations | Student exam list, search, dashboard | 5 min |
| Examination details | Student exam page | 5 min |
| Examination schedule (slots) | Student exam page, dashboard | 2 min |
| Examination rubric | Student exam page | 10 min |

Any change to an examination, slot, booking or rubric clears that examination's cache entries.
Course and examiner changes clear all of them.

## API documentation

- **[docs/API.md](docs/API.md)**: every endpoint with request and response formats, error codes
  and examples
- **[docs/openapi.json](docs/openapi.json)**: OpenAPI 3 specification
- **[docs/Exam_Portal_API.postman_collection.json](docs/Exam_Portal_API.postman_collection.json)**:
  ready-to-run Postman collection
- **[docs/AUDIT_REPORT.md](docs/AUDIT_REPORT.md)**: audit, bugs fixed and test results

The running API also serves `GET /api/docs` (endpoint list) and `GET /api/docs/openapi.json`.

## Project structure

```
backend/
├── run.py                 Start the API (python run.py)
├── celery_worker.py       Celery entry point
├── seed.py                Reset the database with demo data
├── send_test_email.py     Check the SMTP settings
├── requirements.txt
├── .env.example           Backend settings template
├── app/
│   ├── __init__.py        create_app(): extensions, middleware, routes, tables, admin
│   ├── config.py          Settings read from environment variables / backend/.env
│   ├── models.py          Database tables (User, Course, Examination, Rubric, Slot, Booking, ...)
│   ├── schemas.py         Request validation
│   ├── routes/            URL tables, one file per role
│   ├── middleware/        JWT + role guard, CORS, JSON error handling
│   ├── controllers/       HTTP layer
│   ├── services/          Business rules and database access
│   ├── utils/             Errors, validators, pagination, response helpers
│   ├── tasks.py           Celery jobs
│   ├── mailer.py          SMTP email and Google Chat webhook
│   ├── openapi.py         Builds the OpenAPI document from the route tables
│   └── templates/emails/  HTML email templates
└── tests/                 Automated tests (unittest)

frontend/
├── package.json           npm scripts and pinned dependency versions
├── vite.config.js         Dev/preview server and build settings
├── index.html             Entry page
├── .env.example           Frontend settings template
├── public/                Icons, manifest.json, sw.js
└── src/
    ├── main.js            Creates the Vue app
    ├── router.js          Routes and role-based navigation guards
    ├── config.js          Reads the VITE_* settings
    ├── api/               HTTP client and one function per API endpoint
    ├── views/             Pages for each role
    ├── components.js      Navbar, badges, charts, pagination
    └── assets/style.css

docs/                      API reference, OpenAPI spec, Postman collection, audit report
```

## Author

**Sanket Agrawal**: [@sanket04agrawal](https://github.com/sanket04agrawal)
