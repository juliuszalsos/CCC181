# QueuExpress

A queue tracker for the Philippine Statistics Authority (PSA) provincial office in Iligan City, built with Flask, Jinja2, Bootstrap 5 and PostgreSQL for **CCC181** (Git, GitHub & Flask foundations).

Citizens who line up for civil registry documents and PhilSys National ID applications join the queue from their phone, then follow their ticket number, status, position in line and approximate wait without staying in the crowded lobby. Counter staff filter the queue by service, call the next applicant, and mark tickets as served or no-show from a desktop dashboard.

## Requirements

The full list of what QueuExpress must do is in [docs/requirements.md](docs/requirements.md).

## API

- [API documentation](docs/api.md)
- [Postman collection](docs/week6/queuexpress.postman_collection.json): 18 requests, 31 tests

## Run it

1. Create and activate a virtual environment, then install the packages:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   source .venv/bin/activate       # macOS/Linux
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set your own password and secret key.
3. `docker compose up -d` (starts PostgreSQL 17 on port 5433)
4. `flask --app app db upgrade`
5. `flask --app app seed`
6. `flask --app app run --debug`

Open http://127.0.0.1:5000. To try it on a phone on the same Wi-Fi, add `--host 0.0.0.0` and open your laptop's IP address on port 5000. Never use debug mode in production.

## Known limits

Staff pages (`/staff`, `/staff/services`, `/staff/reports`) and the `/api/v1` API are open to everyone for now, with no login.

## Features

**Citizens**
- **Join the queue** (`/join`): enter name, email and service, choose the priority lane (senior citizen, PWD or pregnant) and the number of copies (1 to 5). The server checks every field.
- **My place** (`/queue/<id>`): ticket number, service, status, position in line and who is being served now. The status refreshes every 10 seconds without a reload. Citizens can leave the queue.
- **Find a ticket** (`/my-place`, `/find`): look up a ticket by number, such as `A-007` or `7`, if the phone has not remembered it.
- **Live queue** (`/`): who is being served, who is waiting, and your own ticket if remembered.
- The public ticket page shows only the ticket number, service, status and position, never email addresses or other people's details.

**Staff**

Open the staff side from the "Staff access" link in the footer. On staff pages the top bar shows **Manage queue** and **Reports**.

- **Manage queue** (`/staff`): active tickets with priority tickets first, a filter by service, a "Call next" button, Serve and No-show buttons on the called ticket, and Delete for a ticket created by mistake.
- **Manage services** (`/staff/services`): add, rename and change the average minutes of a service, or turn it off to hide it from the join form. A service that has tickets cannot be deleted.
- **Reports** (`/staff/reports`): daily summary for the last 7 days, today's tickets and average wait by service, hourly arrivals today, and this week's no-show and priority rates by service.

## Ticket statuses

`waiting → called → served` or `no-show`

A ticket that the citizen leaves gets the status `left`.

## Services

`flask --app app seed` adds the PSA Iligan City services:

| Service | Average minutes |
|---|---|
| Birth Certificate | 5 |
| Marriage Certificate | 5 |
| Death Certificate | 5 |
| CENOMAR | 5 |
| PhilSys / National ID | 10 |

## Routes

| URL | Method | What it does |
|---|---|---|
| `/` | GET | Live queue: now serving, waiting list, and your ticket if remembered |
| `/join` | GET, POST | Join form and ticket creation |
| `/my-place` | GET | Goes to your remembered ticket, or shows the lookup form |
| `/my-place` | POST | Looks up a ticket by number (404 if unknown) |
| `/find` | GET | Always shows the lookup form |
| `/queue/<id>` | GET | My place for one ticket (404 if unknown) |
| `/queue/<id>/status.json` | GET | Status, position, number in line and now serving, used by the live refresh |
| `/queue/<id>/leave` | POST | Citizen leaves the queue |
| `/staff` | GET | Manage queue (`?service_id=` filters by service) |
| `/staff/call-next` | POST | Safely calls the oldest waiting ticket for one service |
| `/staff/tickets/<id>/<action>` | POST | `call`, `serve` or `no-show` for one ticket |
| `/staff/tickets/<id>/delete` | POST | Deletes a ticket created by mistake |
| `/staff/services` | GET, POST | Lists services and adds a new one |
| `/staff/services/<id>/edit` | POST | Changes a service's name, minutes or active setting |
| `/staff/services/<id>/delete` | POST | Deletes a service with no tickets |
| `/staff/reports` | GET | Daily summary, services today, hourly arrivals and weekly service report |
| `/api/v1/...` | GET, POST, PATCH, DELETE | JSON API for services and tickets (documented in [docs/api.md](docs/api.md)) |

Every action that changes data uses POST, never a plain link.

## Screenshots

| My place | Manage queue |
|---|---|
| ![My place live ticket view](screenshots/my-place.png) | ![Staff queue dashboard](screenshots/staff-dashboard.png) |

| Manage services | Reports |
|---|---|
| ![Manage services](screenshots/manage-services.png) | ![Reports, last 7 days](screenshots/reports-daily.png) |

More screenshots of the reports and the API tests are in [screenshots/](screenshots/).

## Project structure

```
CCC181/
├── app.py                   # routes, helpers and the seed command
├── api.py                   # JSON API blueprint at /api/v1
├── models.py                # SQLAlchemy models (users, services, tickets)
├── queries.py               # raw SQL: queue position, call next, reports
├── compose.yaml             # PostgreSQL 17 in Docker
├── requirements.txt
├── .env.example             # variable names only; copy to .env and set your own values
├── .gitignore               # keeps .env, .venv and __pycache__ out of Git
├── README.md
├── migrations/
│   ├── alembic.ini
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       ├── 057c82f5af54_initial_tables.py
│       └── 02d6530c1488_add_ticket_indexes.py
├── templates/
│   ├── base.html            # layout, navbar, flash messages
│   ├── index.html           # live queue
│   ├── join.html            # join form
│   ├── ticket.html          # My place
│   ├── find.html            # ticket number lookup
│   ├── staff.html           # Manage queue (staff)
│   ├── staff_services.html  # Manage services (staff)
│   └── reports.html         # Reports (staff)
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── main.js          # double-submit guard and confirm dialogs
├── screenshots/             # screenshots for the README and week 6 report
├── activities/              # course activities (Git exercises)
└── docs/
    ├── requirements.md      # living requirements list
    ├── api.md               # API reference
    ├── week1/
    │   └── project_proposal.md
    ├── week3/
    │   ├── personas.md
    │   ├── feedback.md      # wireframe self-review
    │   ├── accessibility.md
    │   ├── usability-test.md
    │   ├── report.md
    │   ├── screenshots/     # before/after, persona images
    │   └── wireframes/      # wireframe images
    ├── week4/
    │   ├── schema.md        # tables, constraints, ERD, normalization
    │   ├── erd.png
    │   ├── schema-review.md
    │   ├── validations.md   # validation tests
    │   ├── persistence.md   # restart test and rebuild from scratch
    │   ├── report.md
    │   └── screenshots/
    └── week6/
        ├── plan.md
        ├── concurrency.md
        ├── performance.md
        ├── demo_plan.md
        ├── queuexpress.postman_collection.json
        └── report.md
```
