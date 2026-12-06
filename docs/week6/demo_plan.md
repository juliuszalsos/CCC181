## Presentation Schedule (7 Minutes)

| Time | Part | What you will show |
| :--- | :--- | :--- |
| **1 min** | **Problem** | **Setting:** PSA Iligan City Civil Registry & PhilSys processing office.<br>**Personas:** Walk-in citizens (including senior/PWD priority applicants) and PSA counter/admin staff.<br>**Problem:** Paper queues and crowded waiting areas leave citizens unsure of their wait time and force staff to manually track calls.<br>**MVP:** QueuExpress—a mobile-first queue tracker with live position estimates and a staff call-next/admin dashboard. |
| **2 min** | **User flow** | Open the web app at phone width (`390px`), select **Birth Certificate**, submit a ticket with `copies_requested: 2` and `is_priority: false`, view the live **My Place** status card (`position` and estimated wait), then switch to the **Staff Queue** view to click **Call Next** and mark the ticket **Served**. |
| **1 min** | **Data** | Show the ERD (`services` 1-to-many `tickets`), run a quick `SELECT id, service_id, status, is_priority, created_at FROM tickets ORDER BY id DESC LIMIT 5;` in `psql` to show the newly served row, and open the **Reports** page showing daily volume and average wait metrics. |
| **2 min** | **API** | Open Postman Desktop, run the **QueuExpress** collection (`18` requests, `24` passing assertions), then manually send a `POST /api/v1/tickets` with an invalid `service_id: 9999` (returning `422 Unprocessable`) or a duplicate `POST /api/v1/services` (returning `409 Conflict`) to show structured JSON error handling. |
| **1 min** | **Code** | Walk through the `call-next` route/query in `app.py`—explaining how it selects the oldest `waiting` ticket for a specific `service_id` (prioritizing `is_priority` / `created_at` order), updates `status` to `called` with a UTC timestamp, and commits cleanly. |

---

## Failure Plan

* **Pre-Demo Setup (10 minutes before turn):**
  1. Start PostgreSQL (via Docker / local service) and verify the database is reachable.
  2. Run the seed/cleanup script so the 5 core PSA services (`Birth Certificate`, `Marriage Certificate`, `Death Certificate`, `CENOMAR`, `PhilSys / National ID`) are active and no leftover `"PSA Postman Test Service"` row exists in `services`.
  3. Start the Flask server (`flask --app app run --debug`) and confirm `http://127.0.0.1:5000/api/v1/services` responds immediately.
  4. Keep **Postman Desktop** open to the `QueuExpress` collection and have a `psql` terminal tab already connected.
* **Offline / Network Fallback:** Because the Flask server, PostgreSQL database, and Postman Desktop all run locally on `127.0.0.1`, the live demo does not depend on external internet access. If Docker, PostgreSQL, or the browser crashes mid-demo, switch immediately to pre-captured screenshots of:
  1. Mobile **My Place** ticket card and Staff dashboard.
  2. `psql` query output and **Reports** page.
  3. Postman Collection Runner showing **24 passed / 0 failed** assertions and the `422`/`409` error response.

