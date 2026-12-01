# Concurrency & Row-Level Locking

## 1. Two-Terminal `psql` Test

### With `FOR UPDATE` (Blocking)
- **What happened:** When Terminal 1 ran `BEGIN;` and selected the oldest waiting ticket with `FOR UPDATE`, it acquired a row-level lock on that ticket. When Terminal 2 ran the same `SELECT ... FOR UPDATE`, Terminal 2 froze and waited until Terminal 1 executed `COMMIT;`. Once Terminal 1 committed without updating the status, Terminal 2 unblocked and returned the **same** ticket ID—demonstrating how two staff counters could call the same applicant if the status wasn't updated atomically.


### TERMINAL LOGS
**Terminal 1**
```text
queue_express_db=*# BEGIN;
SELECT id FROM tickets WHERE service_id = 4 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED;
WARNING:  there is already a transaction in progress
BEGIN
 id 
----
  6
(1 row)

queue_express_db=*# COMMIT;
SELECT id, service_id, status FROM tickets ORDER BY id;
COMMIT
queue_express_db=# BEGIN;
SELECT id FROM tickets WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE;
BEGIN
 id 
----
  8
(1 row)

queue_express_db=*# COMMIT;
COMMIT
queue_express_db=# BEGIN;
SELECT id FROM tickets WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED;
BEGIN
 id 
----
  8
(1 row)
```

**Terminal 2**
```text
queue_express_db=*# BEGIN;
SELECT id FROM tickets WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE;
WARNING:  there is already a transaction in progress
BEGIN
 id 
----
  8
(1 row)

queue_express_db=*# COMMIT;
COMMIT
queue_express_db=# BEGIN;
SELECT id FROM tickets WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED;
BEGIN
 id 
----
  9
(1 row)
```

**Results:** Two counters cannot process the same ID when one counter takes responsibility of the process by calling it and instead the second counter skips to the next available ticket. After locking a ticket, it also cannot be called next and instead calls the next available ticket that was not frozen.
