from flask import Blueprint, current_app, request, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from models import Service, Ticket, User, db
from queries import call_next, queue_position

api = Blueprint("api", __name__, url_prefix="/api/v1")


def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # A wrong URL or method never reaches the blueprint, so catch it app-wide
    # and answer in JSON only for API paths. Other pages keep Flask's HTML page.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def service_json(s):
    return {
        "id": s.id,
        "name": s.name,
        "avg_minutes": s.avg_minutes,
        "active": s.active,
    }


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "status": t.status,
        "service_id": t.service_id,
        "service": t.service.name,
        "is_priority": t.is_priority,
        "copies_requested": t.copies_requested,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
    }


def validate_service(data, partial=False):
    errors = {}
    if not partial or "name" in data:
        name = data.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 60:
            errors["name"] = "Required, up to 60 characters."

    if not partial or "avg_minutes" in data:
        minutes = data.get("avg_minutes")
        if not isinstance(minutes, int) or isinstance(minutes, bool) or minutes <= 0:
            errors["avg_minutes"] = "Required positive integer."

    if "active" in data and not isinstance(data["active"], bool):
        errors["active"] = "Must be a boolean (true or false)."

    return errors


@api.get("/services")
def list_services():
    stmt = db.select(Service).filter_by(active=True).order_by(Service.name)
    return [service_json(s) for s in db.session.scalars(stmt)]


@api.get("/services/<int:service_id>")
def get_service(service_id):
    return service_json(db.get_or_404(Service, service_id))


@api.post("/services")
def create_service():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_service(data, partial=False)
    if errors:
        return problem(422, "Invalid service.", errors)

    s = Service(
        name=data["name"].strip(),
        avg_minutes=data["avg_minutes"],
        active=data.get("active", True),
    )
    db.session.add(s)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, f'A service named "{s.name}" already exists.')

    return service_json(s), 201, {"Location": url_for("api.get_service", service_id=s.id)}


@api.patch("/services/<int:service_id>")
def update_service(service_id):
    s = db.get_or_404(Service, service_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    allowed = {"name", "avg_minutes", "active"}
    if not (set(data.keys()) & allowed):
        return problem(
            422,
            "Invalid change.",
            {"fields": "Provide at least one of name, avg_minutes, or active."},
        )

    errors = validate_service(data, partial=True)
    if errors:
        return problem(422, "Invalid service.", errors)

    if "name" in data:
        s.name = data["name"].strip()
    if "avg_minutes" in data:
        s.avg_minutes = data["avg_minutes"]
    if "active" in data:
        s.active = data["active"]

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, f'A service named "{s.name}" already exists.')

    return service_json(s)


STATUSES = {"waiting", "called", "served", "no-show", "left"}


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)
    base = db.select(Ticket).filter_by(status=status)
    service_id = request.args.get("service_id", type=int)
    if service_id:
        base = base.filter_by(service_id=service_id)
    total = db.session.scalar(db.select(func.count()).select_from(base.subquery()))
    items = db.session.scalars(
        base.order_by(Ticket.created_at, Ticket.id).limit(limit).offset(offset)
    ).all()
    return {
        "items": [ticket_json(t) for t in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))


def validate_ticket(data):
    errors = {}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        errors["name"] = "Required, up to 80 characters."
    email = data.get("email")
    if not isinstance(email, str) or "@" not in email or len(email.strip()) > 120:
        errors["email"] = "Enter a valid email address."
    sid = data.get("service_id")
    if not isinstance(sid, int) or isinstance(sid, bool):
        errors["service_id"] = "Required integer."
    else:
        s = db.session.get(Service, sid)
        if s is None or not s.active:
            errors["service_id"] = "No such service."
    if "is_priority" in data and not isinstance(data["is_priority"], bool):
        errors["is_priority"] = "Must be a boolean."
    copies = data.get("copies_requested", 1)
    if not isinstance(copies, int) or isinstance(copies, bool) or copies < 1 or copies > 5:
        errors["copies_requested"] = "Must be an integer between 1 and 5."
    return errors


@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    errors = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)
    email = data["email"].strip().lower()
    user = db.session.scalar(db.select(User).filter_by(email=email))
    if user is None:
        user = User(name=data["name"].strip(), email=email)
    t = Ticket(
        user=user,
        service_id=data["service_id"],
        is_priority=data.get("is_priority", False),
        copies_requested=data.get("copies_requested", 1),
    )
    db.session.add(t)
    db.session.commit()
    return ticket_json(t), 201, {"Location": url_for("api.get_ticket", ticket_id=t.id)}


NEXT = {"waiting": {"called", "left"},
        "called": {"served", "no-show", "waiting"}}


@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})
    new = data["status"]
    if new not in STATUSES:
        return problem(422, "Invalid change.", {"status": f"Must be one of {sorted(STATUSES)}."})
    if new not in NEXT.get(t.status, set()):
        return problem(409, f"Cannot go from {t.status} to {new}.")
    t.status = new
    if new == "called":
        t.called_at = func.now()
    db.session.commit()
    return ticket_json(t)


@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    db.session.delete(db.get_or_404(Ticket, ticket_id))
    db.session.commit()
    return "", 204


@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    db.get_or_404(Service, service_id)
    t = call_next(service_id)
    if t is None:
        return problem(409, "No one is waiting for this service.")
    return ticket_json(t)