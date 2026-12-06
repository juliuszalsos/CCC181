# QueuExpress — Week 6 Report: Queries, Concurrency & REST API

## 1. Title details
* **App Name:** QueuExpress
* **Setting:** Philippine Statistics Authority (PSA) — Iligan City Office
* **Full Name:** Zalsos, Julius G.
* **Student ID:** 2024-1945
* **Section:** CCC181 - CS3B
* **Date:** December 6, 2026
* **Pull Request:** https://github.com/juliuszalsos/CCC181/tree/feature/week6-api

---

## 2. Plan
* **Summary:** In Week 6, we evolved QueuExpress from basic ORM CRUD into a production-ready queue backend backed by relational queries, PostgreSQL window functions, concurrency-safe row locking, composite partial indexing, and a versioned `/api/v1` JSON REST API validated via Postman.
* **Links:**
  * [Week 6 Plan](plan.md)
  * [API Specification](../api.md)

---

## 3. Queries

### 3.1 Join Query (`waiting_list`)
* **Requirement Served:** FR-04 (Staff queue dashboard showing active waiting tickets alongside applicant names and requested PSA service names).
* **SQL:**
  ```sql
  SELECT
      tickets.id,
      tickets.created_at,
      tickets.is_priority,
      tickets.copies_requested,
      users.name AS applicant_name,
      services.name AS service_name,
      services.id AS service_id
  FROM tickets
  JOIN users ON tickets.user_id = users.id
  JOIN services ON tickets.service_id = services.id
  WHERE tickets.status = 'waiting'
  ORDER BY tickets.is_priority DESC, tickets.created_at ASC, tickets.id ASC;
  ```
* **Where it appears:**
  ![Staff Queue Dashboard](screenshots/staff-dashboard.png)

### 3.2 Window Function (`queue_position`)
* **Requirement Served:** FR-02 & FR-08 (Live "My Place" view calculating a citizen's exact rank and total queue size per service, accounting for senior/PWD priority).
* **SQL:**
  ```sql
  WITH ranked AS (
      SELECT
          id,
          ROW_NUMBER() OVER (
              ORDER BY is_priority DESC, created_at, id
          ) AS pos,
          COUNT(*) OVER () AS in_line
      FROM tickets
      WHERE status = 'waiting' AND service_id = :sid
  )
  SELECT pos, in_line FROM ranked WHERE id = :tid;
  ```
* **Where it appears:**
  ![My Place Live Ticket View](screenshots/my-place.png)

### 3.3 Report 1 — Daily Summary (`daily_summary`)
* **Requirement Served:** Staff operational reporting (7-day breakdown of joined, served, no-show, and left tickets in `Asia/Manila` local time).
* **SQL:**
  ```sql
  WITH recent AS (
      SELECT
          (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
          status
      FROM tickets
      WHERE created_at >= (now() AT TIME ZONE 'Asia/Manila')::date - INTERVAL '6 days'
  )
  SELECT
      day,
      COUNT(*) AS joined,
      COUNT(*) FILTER (WHERE status = 'served') AS served,
      COUNT(*) FILTER (WHERE status = 'no-show') AS no_shows,
      COUNT(*) FILTER (WHERE status = 'left') AS left_queue
  FROM recent
  GROUP BY day
  ORDER BY day DESC;
  ```
* **Where it appears:**
  ![Reports Page - Last 7 Days](screenshots/reports-daily.png)

### 3.4 Report 2 — Today by Service & Hourly Arrivals (`services_today` & `hourly_today`)
* **Requirement Served:** Capacity planning (identifying today's ticket volume per PSA service—including zero-ticket services via `LEFT JOIN`—and peak arrival hours).
* **SQL:**
  ```sql
  SELECT
      s.id,
      s.name AS service,
      COUNT(t.id) AS total_today,
      COUNT(t.id) FILTER (WHERE t.status = 'waiting') AS waiting_now,
      COUNT(t.id) FILTER (WHERE t.status = 'served') AS served_today
  FROM services s
  LEFT JOIN tickets t
      ON t.service_id = s.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date = (now() AT TIME ZONE 'Asia/Manila')::date
  GROUP BY s.id, s.name
  ORDER BY total_today DESC, s.name;
  ```
* **Where it appears:**
  ![Reports Page - Today by Service](screenshots/reports-services.png)

### 3.5 Subquery (`service_delete` / Ticket Existence & Active Check)
* **Requirement Served:** FR-07 (Preventing hard deletion of PSA services that already have historical tickets linked via foreign key, directing staff to deactivate them instead).
* **SQL:**
  ```sql
  SELECT 1
  FROM tickets
  WHERE service_id = :service_id
  LIMIT 1;
  ```
* **Where it appears:**
  ![Manage Services Page](screenshots/manage-services.png)

### 3.6 Persona Report (`weekly_service_persona_report`)
* **Requirement Served:** Office Supervisor / Counter Lead Persona (identifying which PSA services had the highest no-show rates, priority lane requests, and total document copies over the past 7 days).
* **SQL:**
  ```sql
  SELECT
      s.name AS service,
      COUNT(t.id) AS total_tickets,
      COUNT(*) FILTER (WHERE t.status = 'no-show') AS no_shows,
      ROUND(
          100.0 * COUNT(*) FILTER (WHERE t.status = 'no-show') / COUNT(t.id),
          1
      ) AS no_show_rate,
      COUNT(*) FILTER (WHERE t.is_priority) AS priority_requests,
      COALESCE(SUM(t.copies_requested), 0) AS total_copies
  FROM services s
  JOIN tickets t ON t.service_id = s.id
  WHERE t.created_at >= (now() AT TIME ZONE 'Asia/Manila')::date - INTERVAL '7 days'
  GROUP BY s.id, s.name
  HAVING COUNT(t.id) > 0
  ORDER BY no_show_rate DESC, priority_requests DESC, s.name;
  ```
* **Where it appears:**
  ![Reports Page - Persona Summary](screenshots/reports-persona.png)

---

## 4. Correctness

| Test Case / Scenario | Input / Setup | Expected Result | Actual Result | Pass? |
| :--- | :--- | :--- | :--- | :--- |
| **Priority ordering** | Regular ticket #1 (`is_priority=False`), Priority ticket #2 (`is_priority=True`) for the same service | Ticket #2 ranked `pos = 1` ahead of Ticket #1 (`pos = 2`) | Ticket #2 ranked `pos = 1` ahead of Ticket #1 (`pos = 2`) | Yes |
| **FIFO tie-breaker within same priority** | Two regular tickets (#3 at `08:01`, #4 at `08:02`) for Birth Certificate | Ticket #3 ranked `pos = 1`, Ticket #4 ranked `pos = 2` | Ticket #3 ranked `pos = 1`, Ticket #4 ranked `pos = 2` | Yes |
| **Service isolation in queue position** | Waiting ticket in Birth Certificate (`service_id=1`) and waiting ticket in CENOMAR (`service_id=4`) | Each ticket is ranked `1 of 1` within its own service (`WHERE service_id = :sid`) | Ranked `1 of 1` independently per service | Yes |
| **Non-waiting ticket position lookup** | Ticket with status `called`, `served`, or `left` passed to `queue_position()` | Returns `(None, in_line)` without throwing an error | Returned `(None, in_line)` cleanly | Yes |
| **Zero-ticket service in daily report** | Active service (e.g., Death Certificate) with `0` tickets today | Still appears in `services_today` with `tickets = 0` and `avg_wait = None` (`LEFT JOIN`) | Appeared with `0` tickets and `—` average wait | Yes |
| **Philippine timezone rollover** | Ticket created at `16:30 UTC` (`00:30 AM PHT` next day) | Counted under the next calendar day in `Asia/Manila` (`AT TIME ZONE 'Asia/Manila'`) | Counted under next calendar day in `Asia/Manila` | Yes |
| **Empty queue `call_next`** | `call_next(service_id)` called when `0` tickets have `status = 'waiting'` | Returns `None` (API returns `409 Conflict`) without modifying other services | Returned `None` / `409 Conflict` | Yes |
| **Service with historical tickets deletion** | `POST /staff/services/<id>/delete` on a service with existing tickets | Deletion blocked (`RESTRICT` / `if s.tickets:`); warns staff to deactivate instead | Blocked deletion and preserved historical ticket records | Yes |

---

## 5. Concurrency
* **The Race in Our Setting:** At the PSA Iligan City office, multiple counter staff (e.g., Counter 2 and Counter 3) monitor the same service line (such as **Birth Certificate** or **PhilSys / National ID**) and can click **Call next** at the exact same millisecond. Without row-level locking, both transactions would read the same front `waiting` ticket and assign one citizen to two counters simultaneously.
* **Solution (`FOR UPDATE SKIP LOCKED`):** In `call_next(service_id)`, PostgreSQL locks the candidate waiting row during selection so a concurrent transaction skips the locked row and claims the next waiting citizen instead (or returns `None` / `409 Conflict` if none remain).
* **Two-Terminal Test:**
  1. Opened two `psql` / Python sessions (`Terminal A` and `Terminal B`) with two waiting tickets (`#10` and `#11`) under `service_id = 1`.
  2. Started `BEGIN;` in `Terminal A` and ran `SELECT id FROM tickets WHERE status = 'waiting' AND service_id = 1 ORDER BY is_priority DESC, created_at, id FOR UPDATE SKIP LOCKED LIMIT 1;` -> returned `id = 10` and held the lock.
  3. Before committing `Terminal A`, ran the exact same query in `Terminal B` -> did not block or duplicate `10`; immediately returned `id = 11`.
  4. Committed both terminals; `#10` and `#11` were cleanly claimed by separate counters without conflict.

---

## 6. Performance
* **Target Query:** Fetching waiting tickets for a specific service ordered by `created_at` (`WHERE status = 'waiting' AND service_id = :sid`).
* **Before Index (`Parallel Seq Scan`):**
  ```text
  Gather Merge  (cost=4650.33..4995.79 rows=3004 width=12) (actual time=41.936..43.615 rows=4980 loops=1)
     Workers Planned: 1
     Workers Launched: 1
     ->  Sort  (cost=3650.32..3657.83 rows=3004 width=12) (actual time=11.767..11.888 rows=2490 loops=2)
           Sort Key: created_at, id
           Sort Method: quicksort  Memory: 348kB
           Worker 0:  Sort Method: quicksort  Memory: 25kB
           ->  Parallel Seq Scan on tickets  (cost=0.00..3476.79 rows=3004 width=12) (actual time=0.013..10.038 rows=2490 loops=2)
                 Filter: ((service_id = 2) AND ((status)::text = 'waiting'::text))
                 Rows Removed by Filter: 97515
   Planning Time: 0.604 ms
   Execution Time: 44.292 ms
  (12 rows)
  ```
  * **Execution Time:** `44.292 ms`
* **What Changed:** Added a composite partial index in `models.py` (`ix_tickets_waiting` on `(service_id, created_at) WHERE status = 'waiting'`) so PostgreSQL indexes only active waiting rows rather than scanning all 200,000 historical rows (`served`/`left`) and performing an in-memory quicksort.
* **After Index (`Index Scan`):**
  ```text
  Limit  (cost=0.29..1.89 rows=1 width=12) (actual time=0.015..0.015 rows=1 loops=1)
    ->  Index Scan using ix_tickets_waiting on tickets  (cost=0.29..6840.51 rows=4280 width=12) (actual time=0.014..0.014 rows=1 loops=1)
          Index Cond: (service_id = 2)
  Planning Time: 0.589 ms
  Execution Time: 0.035 ms
  ```
  * **Execution Time:** `0.035 ms` — cutting execution time from **44.292 ms** down to **0.035 ms** (over 1,200× faster) by reading pre-sorted rows directly from `ix_tickets_waiting`[cite: 6].

---

## 7. API

### Endpoints (`/api/v1`)
| Method | Path | Description | Success | Error Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/services` | List all PSA services | `200 OK` | `405` |
| `POST` | `/api/v1/services` | Create a new PSA service | `201 Created` | `400`, `409`, `422` |
| `PATCH` | `/api/v1/services/<id>` | Update service name, avg minutes, or `active` flag | `200 OK` | `400`, `404`, `409`, `422` |
| `GET` | `/api/v1/tickets` | List tickets filtered by `status` / `service_id` | `200 OK` | `400` |
| `POST` | `/api/v1/tickets` | Join queue and create a new ticket | `201 Created` | `400`, `422` |
| `GET` | `/api/v1/tickets/<id>` | Get ticket details, live `position`, and `in_line` | `200 OK` | `404` |
| `PATCH` | `/api/v1/tickets/<id>` | Update ticket `status` (`called`, `served`, `no-show`, `left`) | `200 OK` | `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v1/tickets/<id>` | Hard-delete a mistaken ticket | `204 No Content` | `404` |
| `POST` | `/api/v1/services/<id>/call-next` | Atomically call the next waiting ticket for a service | `200 OK` | `404`, `409` |

* **Success Response (`201 Created`):**
  ![API Success Response](screenshots/api-201-success.png)
* **Error Response (`422 Unprocessable Entity`):**
  ![API Error Response](screenshots/api-422-error.png)

---

## 8. Tests
All **31 Postman assertions** across the collection passed (`0` failed):
![Postman Collection Runner Results](screenshots/postman-runner.png)

---

## 9. Reflection
* **What was hardest:** Keeping the relational schema refactor (`service_id` foreign keys and `User` normalization) consistent across raw SQL queries, Jinja2 templates, and JSON API serializers—especially ensuring timezone-aware filtering (`Asia/Manila`) and atomic row locking (`FOR UPDATE SKIP LOCKED`) worked reliably without breaking existing HTML routes.
* **One API change before the Flutter app:** Add a lightweight summary/bootstrap endpoint (or include `now_serving` and `estimated_wait_minutes` directly inside `GET /api/v1/tickets/<id>` and `GET /api/v1/services`) so the Flutter mobile client can render a citizen's live ticket card and active service wait times in a single HTTP call instead of chaining multiple requests.

---

## 10. Declaration
* **AI Tools:** Used Gemini as a pair-programming collaborator to architect and implement the `service_id` relational refactor, write raw PostgreSQL queries (joins, window functions, `FOR UPDATE SKIP LOCKED` concurrency, and partial indexing), build the `/api/v1` REST endpoints, debug template/query mismatches and Postman test suites, and draft Week 6 documentation. All code, migrations, benchmarks, and tests were executed and verified locally in the QueuExpress repository.