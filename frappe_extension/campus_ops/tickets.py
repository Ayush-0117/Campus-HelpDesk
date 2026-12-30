"""Transactional ticket lifecycle. Web requests supply the transaction boundary."""
from html import escape, unescape
import json
import re
from uuid import UUID

import frappe
from frappe.utils import now_datetime


TICKET = "HD Ticket"
EVENT = "Campus Ticket Event"
OWNER = "custom_campus_requester_uuid"
SUBMISSION = "custom_campus_submission_key"
DIGEST = "custom_campus_payload_digest"
REVISION = "custom_campus_revision"
NEXT_STATUS = {"Open": "In Progress", "In Progress": "Resolved"}
EVENT_FIELDS = ["sequence", "from_status", "to_status", "occurred_at", "actor_uuid",
                "operation_id", "resolution_note"]
CREATE_FIELDS = {
    "subject", "description", "ticket_type", "raised_by", "status", OWNER, SUBMISSION, DIGEST,
    "custom_campus_priority", "custom_campus_follow_up_of", "custom_campus_subcategory", "custom_campus_location", "custom_campus_other_category",
}


def integration_user():
    configured = (frappe.conf.get("campus_api_user") or "").strip()
    return configured or "campus-api@example.com"


def require_integration_user():
    if frappe.session.user != integration_user() or "Agent" not in frappe.get_roles():
        frappe.throw("Campus integration credentials are required.", frappe.PermissionError)


def uuid_text(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        frappe.throw("Invalid Campus operation identifier.")


def load_ticket(ticket_id, *, for_update=False):
    if not isinstance(ticket_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", ticket_id):
        frappe.throw("Invalid Campus ticket identifier.", frappe.DoesNotExistError)
    ticket = frappe.get_doc(TICKET, ticket_id, for_update=for_update, check_permission="read")
    if not ticket.get(OWNER):
        frappe.throw("Campus ticket not found.", frappe.DoesNotExistError)
    return ticket


def append_event(ticket, sequence, to_status, actor_uuid, operation_id, *, from_status=None,
                 resolution_note="", occurred_at=None):
    return frappe.get_doc(
        doctype=EVENT, ticket=ticket.name, sequence=sequence, from_status=from_status,
        to_status=to_status, actor_uuid=actor_uuid, operation_id=operation_id,
        resolution_note=escape(resolution_note, quote=False), occurred_at=occurred_at or now_datetime(),
    ).insert(ignore_permissions=True)


def initial_event(ticket):
    owner = uuid_text(ticket.get(OWNER))
    key_owner, separator, operation = (ticket.get(SUBMISSION) or "").partition(":")
    if separator != ":" or key_owner != owner or ticket.status != "Open":
        frappe.throw("Campus ticket creation requires its requester, submission ID and Open status.")
    return append_event(ticket, 1, "Open", owner, uuid_text(operation), occurred_at=ticket.creation)


def public_event(event):
    return {
        "revision": event.sequence,
        "from_status": event.from_status or None,
        "status": event.to_status,
        "occurred_at": event.occurred_at,
        "resolution_note": unescape(event.resolution_note or ""),
    }


def event_result(ticket_id, event):
    return {"id": ticket_id, "status": event.to_status, "revision": event.sequence, "event": public_event(event)}


@frappe.whitelist(methods=["POST"])
def create_ticket(payload):
    require_integration_user()
    if not isinstance(payload, dict) or payload.keys() - CREATE_FIELDS:
        frappe.throw("Invalid Campus ticket payload.")
    if parent_id := payload.get("custom_campus_follow_up_of"):
        parent = load_ticket(parent_id, for_update=True)
        if parent.get(OWNER) != payload.get(OWNER):
            return {"error": "NOT_FOUND"}
        if parent.status != "Resolved" or not history_matches(parent, read_events(parent.name, for_update=True)):
            return {"error": "HISTORY_MISMATCH"}
    ticket = frappe.get_doc({"doctype": TICKET, **payload, "status": "Open", REVISION: 1}).insert()
    initial_event(ticket)
    return {"name": ticket.name, "status": ticket.status, OWNER: ticket.get(OWNER), DIGEST: ticket.get(DIGEST)}


def command_values(actor_uuid, operation_id, status, expected_revision, resolution_note):
    actor = uuid_text(actor_uuid)
    operation = uuid_text(operation_id)
    if (status not in ("Open", "In Progress", "Resolved") or type(expected_revision) is not int
            or not 1 <= expected_revision <= 3 or not isinstance(resolution_note, str)):
        frappe.throw("Invalid Campus status operation.")
    note = resolution_note.strip()
    if len(note) > 2000 or (status == "Resolved" and not note) or (status != "Resolved" and note):
        frappe.throw("A resolution note is required only when resolving a ticket.")
    return actor, operation, note


def read_replay(ticket_id, actor, operation, status, expected_revision, note, *, for_update=False):
    event = frappe.db.get_value(
        EVENT, {"ticket": ticket_id, "operation_id": operation}, EVENT_FIELDS,
        as_dict=True, for_update=for_update,
    )
    if not event:
        return None
    if (not event.from_status or event.sequence != expected_revision + 1 or event.to_status != status
            or event.actor_uuid != actor or unescape(event.resolution_note or "") != note):
        return {"error": "IDEMPOTENCY_CONFLICT"}
    return event_result(ticket_id, event)


def read_events(ticket_id, *, for_update=False):
    return frappe.db.get_values(
        EVENT, {"ticket": ticket_id}, EVENT_FIELDS, order_by="sequence asc",
        as_dict=True, for_update=for_update,
    )


def history_matches(ticket, events):
    revision = ticket.get(REVISION)
    if not events or len(events) != revision or events[-1].to_status != ticket.status:
        return False
    previous = None
    for sequence, event in enumerate(events, 1):
        target = "Open" if sequence == 1 else NEXT_STATUS.get(previous)
        note = unescape(event.resolution_note or "").strip()
        if (event.sequence != sequence or (event.from_status or None) != previous
                or not target or event.to_status != target or not event.occurred_at
                or bool(note) != (target == "Resolved")):
            return False
        previous = event.to_status
    return True


def apply_transition(ticket_id, actor_uuid, operation_id, status, expected_revision, resolution_note, *, batch_id=None, final_priority=None, expected_modified=None):
    """Reusable business path for an authenticated adapter or a future Frappe job."""
    actor, operation, note = command_values(actor_uuid, operation_id, status, expected_revision, resolution_note)
    linked = frappe.db.get_value(TICKET, ticket_id, "custom_campus_incident")
    active = frappe.db.get_value("Campus Incident", linked, "active_batch", for_update=True) if linked else None
    ticket = load_ticket(ticket_id, for_update=True)
    replay = read_replay(ticket_id, actor, operation, status, expected_revision, note, for_update=True)
    if replay:
        return replay

    if (linked or None) != (ticket.custom_campus_incident or None) or (active or None) != batch_id:
        return {"error": "INCIDENT_LOCKED"}


    revision = ticket.get(REVISION)
    if not history_matches(ticket, read_events(ticket_id, for_update=True)):
        return {"error": "HISTORY_MISMATCH"}
    if expected_modified and str(ticket.modified) != expected_modified:
        return {"error": "STALE_REVISION"}
    if expected_revision != revision:
        return {"error": "STALE_REVISION"}
    if NEXT_STATUS.get(ticket.status) != status:
        return {"error": "INVALID_TRANSITION"}

    previous_status = ticket.status
    status_category = frappe.db.get_value("HD Ticket Status", status, "category")
    if status_category != ("Resolved" if status == "Resolved" else "Open"):
        frappe.throw("Unexpected Helpdesk status configuration.")
    if status == "Resolved" and final_priority:
        try:
            parsed_priority = json.loads(final_priority)
        except (TypeError, ValueError):
            frappe.throw("Invalid final priority snapshot.")
        if not isinstance(parsed_priority, dict):
            frappe.throw("Invalid final priority snapshot.")
        ticket.custom_campus_priority = final_priority
    ticket.status = status
    ticket.status_category = status_category
    ticket.set(REVISION, revision + 1)
    ticket.save()
    if ticket.status != status or ticket.get(REVISION) != revision + 1:
        frappe.throw("Helpdesk did not save the expected status and revision.")
    event = append_event(
        ticket, revision + 1, status, actor, operation,
        from_status=previous_status, resolution_note=note,
    )
    return event_result(ticket_id, event)


@frappe.whitelist(methods=["POST"])
def transition(ticket_id, actor_uuid, operation_id, status, expected_revision, resolution_note="",
               expected_modified=None, final_priority=None):
    require_integration_user()
    return apply_transition(ticket_id, actor_uuid, operation_id, status, expected_revision, resolution_note,
                            expected_modified=expected_modified, final_priority=final_priority)


@frappe.whitelist(methods=["POST"])
def transition_result(ticket_id, actor_uuid, operation_id, status, expected_revision, resolution_note=""):
    """Read a committed result using a request body so notes stay out of URLs."""
    require_integration_user()
    actor, operation, note = command_values(actor_uuid, operation_id, status, expected_revision, resolution_note)
    load_ticket(ticket_id)
    return read_replay(ticket_id, actor, operation, status, expected_revision, note) or {}


@frappe.whitelist(methods=["GET"])
def history(ticket_id):
    require_integration_user()
    ticket = load_ticket(ticket_id)
    events = read_events(ticket_id)
    return {"items": [public_event(event) for event in events], "consistent": history_matches(ticket, events)}


@frappe.whitelist(methods=["POST"])
def ticket_types(names):
    require_integration_user()
    if not isinstance(names, list) or len(names) > 100:
        frappe.throw("Invalid catalogue request.")
    filters = {"name": ["in", names]}
    meta = frappe.get_meta("HD Ticket Type")
    if meta.has_field("enabled"):
        filters["enabled"] = 1
    if meta.has_field("disabled"):
        filters["disabled"] = 0
    return {"active": frappe.get_all("HD Ticket Type", filters=filters, pluck="name")}
