### 1a. The questions your app asks

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Who is waiting, with their full name and requested PSA service? | Staff (persona: Donna Magsukul) | FR-04 | JOIN of three tables (`tickets`, `users`, `services`) |
| What number am I, out of how many waiting for my service? | Applicant waiting (James Marthurin) | FR-02 | Window function (`ROW_NUMBER()` and `COUNT() OVER`) |
| How many joined, were served, marked no-show, or left each day? | Staff (persona: Donna Magsukul) | FR-12 | Aggregate with `FILTER`, in a CTE |
| Which PSA services had tickets today, including services with zero tickets? | Staff (persona: Donna Magsukul) | FR-12 | `LEFT JOIN` with `GROUP BY` |
| Who has waited longer than the average wait time today? | Staff (persona: Donna Magsukul) | FR-04 | Scalar subquery |
| Which PSA services had the highest no-show rate or priority requests this week? | Staff (persona: Donna Magsukul) | FR-12 | `GROUP BY` with `FILTER` and `HAVING` (persona report) |

### 1b. Your API endpoints

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active PSA civil registry & PhilSys services | 200 | | FR-01, FR-07 |
| `POST /api/v1/services` | Add a new PSA service (staff resource management) | 201 | 400, 409, 422 | FR-07 |
| `PATCH /api/v1/services/{id}` | Deactivate/reactivate a PSA service or update average minutes | 200 | 400, 404, 409, 422 | FR-07 |
| `GET /api/v1/tickets?status=waiting` | List tickets, filtered by status/service and paged | 200 | 400 | FR-04 |
| `POST /api/v1/tickets` | Join the PSA queue (supports `is_priority` and `copies_requested`) | 201 | 400, 422 | FR-01, FR-08, FR-10 |
| `GET /api/v1/tickets/{id}` | Retrieve one ticket with its live queue position and total in line | 200 | 404 | FR-02 |
| `PATCH /api/v1/tickets/{id}` | Change ticket status (`called`, `served`, `no-show`, `left`, `waiting`) | 200 | 400, 404, 409, 422 | FR-03, FR-05, FR-06 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket from the database | 204 | 404 | FR-06 |
| `POST /api/v1/services/{id}/call-next` | Call the oldest waiting ticket for a specific PSA service | 200 | 404, 409 | FR-05 |