from sqlalchemy import func, text
from models import Service, Ticket, User, db

NEXT = {'waiting': {'called', 'left'}, 'called': {'served', 'no-show', 'waiting', 'left'}}


def transition_ticket(ticket_id, new_status):
    t = db.session.scalar(db.select(Ticket).where(Ticket.id == ticket_id).with_for_update().execution_options(populate_existing=True))
    if t is None:
        return None, 'Not Found'
    if new_status not in NEXT.get(t.status, set()):
        error = f'Cannot go from {t.status} to {new_status}.'
        db.session.rollback()
        return t, error
    t.status = new_status
    if new_status == 'called':
        t.called_at = func.now()
    elif new_status == 'waiting':
        t.called_at = None
    db.session.commit()
    return t, None


def waiting_list(service_id=None):
    stmt = (db.select(Ticket.id, Ticket.created_at, Ticket.is_priority, Ticket.copies_requested,
                      User.name.label('applicant_name'), Service.name.label('service_name'), Service.id.label('service_id'))
            .join(User, Ticket.user_id == User.id).join(Service, Ticket.service_id == Service.id)
            .where(Ticket.status == 'waiting').order_by(Ticket.is_priority.desc(), Ticket.created_at, Ticket.id))
    if service_id:
        stmt = stmt.where(Ticket.service_id == service_id)
    return db.session.execute(stmt).mappings().all()


def queue_position(ticket_id):
    t = db.session.get(Ticket, ticket_id)
    if t is None or t.status != 'waiting':
        count = db.session.scalar(db.select(func.count()).select_from(Ticket).where(Ticket.status == 'waiting', Ticket.service_id == t.service_id)) if t else 0
        return None, count or 0
    row = db.session.execute(text('''WITH ranked AS (
        SELECT id, ROW_NUMBER() OVER (ORDER BY is_priority DESC, created_at, id) AS pos,
        COUNT(*) OVER () AS in_line FROM tickets WHERE status = 'waiting' AND service_id = :sid
        ) SELECT pos, in_line FROM ranked WHERE id = :tid'''), {'sid': t.service_id, 'tid': ticket_id}).first()
    return (row.pos, row.in_line) if row else (None, 0)


def call_next(service_id):
    next_id = db.session.scalar(text('''SELECT id FROM tickets WHERE status = 'waiting' AND service_id = :sid
        ORDER BY is_priority DESC, created_at, id FOR UPDATE SKIP LOCKED LIMIT 1'''), {'sid': service_id})
    if next_id is None:
        return None
    t = db.session.get(Ticket, next_id)
    t.status = 'called'
    t.called_at = func.now()
    db.session.commit()
    return t


def daily_summary():
    return db.session.execute(text('''WITH recent AS (
        SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day, status FROM tickets
        WHERE created_at >= (now() AT TIME ZONE 'Asia/Manila')::date - INTERVAL '6 days')
        SELECT day, COUNT(*) AS joined, COUNT(*) FILTER (WHERE status = 'served') AS served,
        COUNT(*) FILTER (WHERE status = 'no-show') AS no_show, COUNT(*) FILTER (WHERE status = 'left') AS left_queue,
        ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'served') / NULLIF(COUNT(*), 0), 1) AS served_pct
        FROM recent GROUP BY day ORDER BY day DESC''')).mappings().all()


def services_today():
    return db.session.execute(text('''SELECT s.id, s.name AS name, COUNT(t.id) AS tickets,
        AVG(t.called_at - t.created_at) FILTER (WHERE t.called_at IS NOT NULL) AS avg_wait
        FROM services s LEFT JOIN tickets t ON t.service_id = s.id
        AND (t.created_at AT TIME ZONE 'Asia/Manila')::date = (now() AT TIME ZONE 'Asia/Manila')::date
        GROUP BY s.id, s.name ORDER BY tickets DESC, s.name''')).mappings().all()


def hourly_today():
    return db.session.execute(text('''SELECT EXTRACT(HOUR FROM created_at AT TIME ZONE 'Asia/Manila')::int AS hour_of_day,
        COUNT(*) AS tickets FROM tickets WHERE (created_at AT TIME ZONE 'Asia/Manila')::date = (now() AT TIME ZONE 'Asia/Manila')::date
        GROUP BY hour_of_day ORDER BY hour_of_day''')).mappings().all()


def weekly_service_persona_report():
    return db.session.execute(text('''SELECT s.name AS service, COUNT(t.id) AS total_tickets,
        COUNT(*) FILTER (WHERE t.status = 'no-show') AS no_shows,
        ROUND(100.0 * COUNT(*) FILTER (WHERE t.status = 'no-show') / COUNT(t.id), 1) AS no_show_rate,
        COUNT(*) FILTER (WHERE t.is_priority) AS priority_requests, COALESCE(SUM(t.copies_requested), 0) AS total_copies
        FROM services s JOIN tickets t ON t.service_id = s.id
        WHERE t.created_at >= (now() AT TIME ZONE 'Asia/Manila')::date - INTERVAL '7 days'
        GROUP BY s.id, s.name HAVING COUNT(t.id) > 0 ORDER BY no_show_rate DESC, priority_requests DESC, s.name''')).mappings().all()
