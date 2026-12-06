# QueuExpress API Reference (`/api/v1`)

All endpoints return JSON (`application/json`). Errors follow a uniform problem format:

```json
{
  "title": "Invalid ticket.",
  "status": 422,
  "errors": {
    "service_id": "No such service."
  }
}
```

---

## Services

### GET /api/v1/services

List all active PSA civil registry and PhilSys services, ordered alphabetically.

**405 Method Not Allowed**

```json
{
  "title": "Method Not Allowed",
  "status": 405
}

**200 OK**

```json
[
  {
    "id": 1,
    "name": "Birth Certificate",
    "avg_minutes": 5,
    "active": true
  },
  {
    "id": 4,
    "name": "CENOMAR",
    "avg_minutes": 5,
    "active": true
  }
]
```

---

### POST /api/v1/services

Add a new PSA service (staff resource management).

**Body**

```json
{
  "name": "Certificate of No Marriage (CENOMAR)",
  "avg_minutes": 6,
  "active": true
}
```

**201 Created** · `Location: /api/v1/services/6`

```json
{
  "id": 6,
  "name": "Certificate of No Marriage (CENOMAR)",
  "avg_minutes": 6,
  "active": true
}
```

**400 Bad Request**

```json
{
  "title": "Body must be a JSON object.",
  "status": 400
}
```

**409 Conflict**

```json
{
  "title": "A service named \"Certificate of No Marriage (CENOMAR)\" already exists.",
  "status": 409
}
```

**422 Unprocessable**

```json
{
  "title": "Invalid service.",
  "status": 422,
  "errors": {
    "avg_minutes": "Required positive integer."
  }
}
```

---

### PATCH /api/v1/services/{id}

Deactivate/reactivate a PSA service or update average processing minutes.

**Body**

```json
{
  "avg_minutes": 8,
  "active": false
}
```

**200 OK**

```json
{
  "id": 6,
  "name": "Certificate of No Marriage (CENOMAR)",
  "avg_minutes": 8,
  "active": false
}
```

**400 Bad Request**

```json
{
  "title": "Body must be a JSON object.",
  "status": 400
}
```

**404 Not Found**

```json
{
  "title": "Not Found",
  "status": 404
}
```

**409 Conflict**

```json
{
  "title": "A service named \"Birth Certificate\" already exists.",
  "status": 409
}
```

**422 Unprocessable**

```json
{
  "title": "Invalid service.",
  "status": 422,
  "errors": {
    "active": "Must be a boolean (true or false)."
  }
}
```

---

## Tickets

### GET /api/v1/tickets

List tickets, filtered by status/service and paged (`limit` 1–100, `offset` >= 0).

**Query Parameters**
* `status` — `waiting` (default), `called`, `served`, `no-show`, or `left`
* `service_id` — optional integer service ID
* `limit` — integer between `1` and `100` (default `20`)
* `offset` — integer `>= 0` (default `0`)

**200 OK**

```json
{
  "items": [
    {
      "id": 57,
      "status": "waiting",
      "service_id": 1,
      "service": "Birth Certificate",
      "is_priority": false,
      "copies_requested": 2,
      "position": 1,
      "in_line": 4,
      "created_at": "2026-12-05T12:15:02+00:00",
      "called_at": null
    }
  ],
  "total": 4,
  "limit": 20,
  "offset": 0
}
```

**400 Bad Request**

```json
{
  "title": "Unknown status 'invalid'.",
  "status": 400
}
```

---

### POST /api/v1/tickets

Join the PSA queue (supports `is_priority` and `copies_requested`).

**Body**

```json
{
  "name": "James Marthurin",
  "email": "james.marthurin@example.com",
  "service_id": 1,
  "is_priority": false,
  "copies_requested": 2
}
```

**201 Created** · `Location: /api/v1/tickets/57`

```json
{
  "id": 57,
  "status": "waiting",
  "service_id": 1,
  "service": "Birth Certificate",
  "is_priority": false,
  "copies_requested": 2,
  "position": 4,
  "in_line": 4,
  "created_at": "2026-12-05T12:15:02+00:00",
  "called_at": null
}
```

**400 Bad Request**

```json
{
  "title": "Body must be a JSON object.",
  "status": 400
}
```

**422 Unprocessable**

```json
{
  "title": "Invalid ticket.",
  "status": 422,
  "errors": {
    "service_id": "No such service."
  }
}
```

---

### GET /api/v1/tickets/{id}

Retrieve one ticket with its live queue position and total in line.

**200 OK**

```json
{
  "id": 57,
  "status": "waiting",
  "service_id": 1,
  "service": "Birth Certificate",
  "is_priority": false,
  "copies_requested": 2,
  "position": 2,
  "in_line": 4,
  "created_at": "2026-12-05T12:15:02+00:00",
  "called_at": null
}
```

**404 Not Found**

```json
{
  "title": "Not Found",
  "status": 404
}
```

---

### PATCH /api/v1/tickets/{id}

Change ticket status (`called`, `served`, `no-show`, `left`, `waiting`).

**Body**

```json
{
  "status": "called"
}
```

**200 OK**

```json
{
  "id": 57,
  "status": "called",
  "service_id": 1,
  "service": "Birth Certificate",
  "is_priority": false,
  "copies_requested": 2,
  "position": null,
  "in_line": 3,
  "created_at": "2026-12-05T12:15:02+00:00",
  "called_at": "2026-12-05T12:22:10+00:00"
}
```

**400 Bad Request**

```json
{
  "title": "Bad Request",
  "status": 400
}
```

**404 Not Found**

```json
{
  "title": "Not Found",
  "status": 404
}
```

**409 Conflict**

```json
{
  "title": "Cannot go from served to called.",
  "status": 409
}
```

**422 Unprocessable**

```json
{
  "title": "Invalid change.",
  "status": 422,
  "errors": {
    "status": "Required."
  }
}
```

---

### DELETE /api/v1/tickets/{id}

Remove a mistaken ticket from the database.

**204 No Content**

*(Empty response body)*

**404 Not Found**

```json
{
  "title": "Not Found",
  "status": 404
}
```

---

### POST /api/v1/services/{id}/call-next

Call the oldest waiting ticket for a specific PSA service.

**200 OK**

```json
{
  "id": 57,
  "status": "called",
  "service_id": 1,
  "service": "Birth Certificate",
  "is_priority": false,
  "copies_requested": 2,
  "position": null,
  "in_line": 3,
  "created_at": "2026-12-05T12:15:02+00:00",
  "called_at": "2026-12-05T12:22:10+00:00"
}
```

**404 Not Found**

```json
{
  "title": "Not Found",
  "status": 404
}
```

**409 Conflict**

```json
{
  "title": "No one is waiting for this service.",
  "status": 409
}
```