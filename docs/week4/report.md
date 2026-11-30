# Week 4 Project Report: QueuExpress PostgreSQL Migration

## 1. Title Details
* **App Name:** QueuExpress
* **Setting:** Philippine Statistics Authority (PSA) Iligan City Office
* **Full Name:** [Your Full Name]
* **Student ID:** [Your Student ID]
* **Section:** [Your Section]
* **Date:** November 2, 2026
* **Pull Request Link:** [https://github.com/your-username/your-repo/pull/1](https://github.com/your-username/your-repo/pull/1)

---

## 2. Requirements
* **Requirement Count:** 14 Functional Requirements (FR-01 to FR-14) and 4 Non-Functional Requirements (NFR-01 to NFR-04).
* **MVP Requirements List:** FR-01 (Join queue), FR-02 (Track place & wait time), FR-03 (Find ticket), FR-04 (Leave queue), FR-07 (Staff queue dashboard), FR-08 (Call next ticket), FR-09 (Serve/no-show status update), FR-11 (Service management), and NFR-01 (Persistence through container restarts).
* **Persona Feedback & Changes:** Interviewed Donna (PSA Counter Staff). She noted that applicants frequently request multiple document copies in a single visit and that priority lane status (seniors/PWDs/pregnant women) applies per transaction rather than permanently to a user profile. In response, `copies_requested` (integer, 1–5) and `is_priority` (boolean) were designed directly onto the `Ticket` table rather than the `User` table.
* **Requirements Specification:** [docs/requirements.md](../requirements.md)

---

## 3. ERD
![ERD Diagram](screenshots/erd.png)

* **User to Ticket (`1:N`):** A **User** can create zero, one, or many **Tickets** over time. Each **Ticket** belongs to exactly one **User**.
* **Service to Ticket (`1:N`):** A **Service** category can have zero, one, or many **Tickets** assigned to it. Each **Ticket** is associated with exactly one **Service**.
* **Database Schema Document:** [docs/week4/schema.md](schema.md)

---

## 4. Schema

```sql
-- Output of \d users
Table "public.users"
   Column   |          Type          | Nullable |              Default              
------------+------------------------+----------+-----------------------------------
 id         | integer                | not null | nextval('users_id_seq'::regclass)
 name       | character varying(80)  | not null | 
 email      | character varying(120) | not null | 
 created_at | TIMESTAMP WITH TIME ZONE | not null | CURRENT_TIMESTAMP
Indexes:
    "users_pkey" PRIMARY KEY, btree (id)
    "users_email_key" UNIQUE CONSTRAINT, btree (email)
Referenced by:
    TABLE "tickets" CONSTRAINT "tickets_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT

-- Output of \d services
Table "public.services"
   Column    |          Type          | Nullable |               Default               
-------------+------------------------+----------+-------------------------------------
 id          | integer                | not null | nextval('services_id_seq'::regclass)
 name        | character varying(60)  | not null | 
 avg_minutes | integer                | not null | 
 active      | boolean                | not null | true
Indexes:
    "services_pkey" PRIMARY KEY, btree (id)
    "services_name_key" UNIQUE CONSTRAINT, btree (name)
Check constraints:
    "services_avg_minutes_check" CHECK (avg_minutes > 0)
Referenced by:
    TABLE "tickets" CONSTRAINT "tickets_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT

-- Output of \d tickets
Table "public.tickets"
      Column      |          Type          | Nullable |               Default              
------------------+------------------------+----------+------------------------------------
 id               | integer                | not null | nextval('tickets_id_seq'::regclass)
 user_id          | integer                | not null | 
 service_id       | integer                | not null | 
 status           | character varying(20)  | not null | 'waiting'::character varying
 is_priority      | boolean                | not null | false
 copies_requested | integer                | not null | 1
 created_at       | TIMESTAMP WITH TIME ZONE | not null | CURRENT_TIMESTAMP
 called_at        | TIMESTAMP WITH TIME ZONE |          | 
Indexes:
    "tickets_pkey" PRIMARY KEY, btree (id)
Check constraints:
    "tickets_copies_requested_check" CHECK (copies_requested >= 1 AND copies_requested <= 5)
    "tickets_status_check" CHECK (status::text = ANY (ARRAY['waiting'::text, 'called'::text, 'served'::text, 'no-show'::text, 'left'::text]))
Foreign-key constraints:
    "tickets_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT
    "tickets_user_id_fkey" FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
```

---

## 5. Design Decisions
1. **Priority flag (`is_priority`) placed on `Ticket` rather than `User`:** Applicants may qualify for priority assistance on one visit (e.g., accompanying an elderly relative) but not on subsequent visits.
2. **`ON DELETE RESTRICT` for foreign key relationships:** Deleting a `Service` or `User` with existing ticket records is blocked at the database level to prevent orphaned queue logs and preserve institutional audit history.
3. **Soft delete via `status = 'left'` for visitor queue departure:** When a user leaves the queue online, their ticket status is updated to `'left'` rather than hard-deleted, allowing staff to analyze queue drop-off rates.

---

## 6. Self-Review
During the initial schema review (`schema-review.md`), two major flaws were identified and corrected:
* **Missing constraint on ticket statuses:** Originally, `status` accepted arbitrary text. Added an explicit PostgreSQL `CHECK` constraint restricting values strictly to `('waiting', 'called', 'served', 'no-show', 'left')`.
* **Ambiguous timestamps across timezones:** Initial timestamps lacked timezone context. Migrated datetime columns to `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`) to ensure consistent alignment with Philippine Standard Time (UTC+8).

---

## 7. Migrations
* **`migrations/versions/20261102_120000_initial_schema.py`**: Creates the `users`, `services`, and `tickets` tables alongside all associated indexes, foreign keys, unique constraints, and check constraints.

---

## 8. CRUD Operations

| Action | Route | Requirement ID | Screenshot |
| :--- | :--- | :--- | :--- |
| **Create** | `POST /join` | FR-01 | ![Create Ticket](screenshots/crud-create.png) |
| **Read** | `GET /queue/<int:ticket_id>` | FR-02 | ![Read Ticket](screenshots/crud-read.png) |
| **Update** | `POST /staff/call-next` | FR-08 | ![Update Ticket Status](screenshots/crud-update.png) |
| **Soft Delete** | `POST /queue/<int:ticket_id>/leave` | FR-04 | ![Soft Delete Ticket](screenshots/crud-soft-delete.png) |
| **Hard Delete** | `POST /staff/tickets/<int:ticket_id>/delete` | FR-12 | ![Hard Delete Ticket](screenshots/crud-hard-delete.png) |

---

## 9. Validation
Data integrity is guarded through three distinct layers:
1. **Browser Layer:** Quick UX validation using standard HTML attributes (`required`, `type="email"`, `maxlength="80"`).
2. **Flask Layer:** The primary security boundary that parses input types, checks string lengths, verifies email syntax via regex, and returns `400 Bad Request` on invalid submissions without executing database queries.
3. **Database Layer:** The ultimate integrity defense enforcing SQL `NOT NULL`, `FOREIGN KEY`, `UNIQUE`, and `CHECK` constraints.

**Most Useful PostgreSQL Error:** `ERROR: insert or update on table "tickets" violates foreign key constraint "tickets_service_id_fkey"`. This error confirmed that invalid or inactive service IDs bypass-attempted via custom API tools are rejected at the database boundary.
* Full Log: [docs/week4/validation.md](validation.md)

---

## 10. Persistence
* **Container Restart Test (NFR-01):** Verified persistence by creating 5 tickets, stopping containers with `docker compose down`, bringing the environment back up (`docker compose up -d`), and running SQL queries alongside dashboard checks. All ticket IDs, created timestamps, and status flags remained identical.
* **Before-and-After Screenshots:**
  * **Before Restart:** ![Dashboard Before](screenshots/before-restart-dashboard.png)
  * **After Restart:** ![Dashboard After](screenshots/after-restart-dashboard.png)
* **Rebuild from Scratch Test:** Executed `docker compose down -v`, `docker compose up -d`, `flask db upgrade`, and `flask seed`. Database schema and seed data were recreated without errors.
* **Verdict:** **NFR-01 (No ticket lost on restart) Passed.**
* Full Verification Log: [docs/week4/persistence.md](persistence.md)

---

## 11. Reflection
* **Hardest Technical Task:** Refactoring Jinja template logic and route handlers from working with dictionary keys (`ticket.number`, `services[...]`) to SQLAlchemy ORM object properties (`ticket.id`, `ticket.user.name`, `ticket.service.name`) following the database migration.
* **Hardest Requirement to Test in a Testable Way:** NFR-01 (Persistence across container restarts), which required multi-terminal isolation testing and SQL data validation before and after container teardown.
* **Desired Week 5 Analytics Report Query:** *"How many visitors left the queue (`status = 'left'`) per service, per day?"*

---

## 12. Declaration
Gemini AI collaborator was used for code reviews, Jinja2 template migration debugging, docker/psql command troubleshooting, and documentation structuring.