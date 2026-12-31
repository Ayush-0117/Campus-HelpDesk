"""Durable batch intent and one committed ticket/event/item per worker transaction."""
from contextlib import suppress
from datetime import datetime, timedelta, timezone
import json
from uuid import NAMESPACE_URL, uuid5

import frappe
from frappe.utils import get_datetime, now_datetime

from .incidents import LINK, get_incident, read_members
from .tickets import (
    NEXT_STATUS, REVISION, TICKET, apply_transition, history_matches, integration_user, load_ticket, read_events,
    require_integration_user,
)

BATCH = "Campus Batch"
ITEM = "Campus Batch Item"
BATCH_FIELDS = [
    "name", "incident", "state", "target_status", "actor_uuid",
    "resolution_note", "reconcile_requested_at", "final_priority",
]
OUTCOMES = ("Pending", "Succeeded", "Failed")
MAX_ATTEMPTS = 3
RECONCILE_INTERVAL = timedelta(seconds=30)
PERMANENT_ERRORS = {"STALE_REVISION", "HISTORY_MISMATCH", "INVALID_TRANSITION", "INCIDENT_LOCKED", "IDEMPOTENCY_CONFLICT"}
CONNECTION_ERRORS = {2002, 2003, 2006, 2013, 2055}


def enqueue(batch_id):
    try:
        frappe.enqueue("campus_ops.batches.process", batch_id=batch_id, queue="short", timeout=600)
    except Exception:
        # Clear cooldown so Support can immediately retry once the queue recovers.
        with suppress(Exception):
            frappe.db.set_value(BATCH, batch_id, "reconcile_requested_at", None, update_modified=False)
            frappe.db.commit()
        # The batch is already committed. Support can reconcile its durable items.
        frappe.log_error(title="Campus batch enqueue unavailable", message=f"Batch {batch_id} needs reconciliation.")


def enqueue_after_commit(batch_id):
    frappe.db.set_value(BATCH, batch_id, "reconcile_requested_at", now_datetime(), update_modified=False)
    frappe.db.after_commit.add(lambda: enqueue(batch_id))


def state_blocker(incident, action, *, for_update=False):
    start = action == "start"
    states = ("Open", "In Progress") if start else ("In Progress",)
    if incident.active_batch or incident.state not in states:
        return "INCIDENT_LOCKED"
    if start and incident.state == "In Progress" and not frappe.db.get_value(
        BATCH, {"incident": incident.name, "target_status": "In Progress", "state": "Aborted"},
        "name", for_update=for_update,
    ):
        return "INCIDENT_LOCKED"
    return None


def member_eligibility(incident, action, members):
    start = action == "start"
    source = "Open" if start else "In Progress"
    eligible = [ticket for ticket in members if ticket.status == source]
    blocked = [ticket for ticket in members if not start and ticket.status == "Open"]
    if not members:
        reason = "REVIEW_CHANGED"
    elif blocked or any(ticket.status not in ("Open", "In Progress", "Resolved") for ticket in members):
        reason = "INVALID_TRANSITION"
    elif start and incident.state == "In Progress" and not eligible:
        reason = "INCIDENT_LOCKED"
    else:
        reason = None
    return eligible, blocked, reason


def member_snapshot(members):
    return {str(ticket.name): [ticket.status, str(ticket.modified)] for ticket in members}


@frappe.whitelist(methods=["GET"])
def batch_preview(incident_id, action):
    require_integration_user()
    if action not in ("start", "resolve"):
        frappe.throw("Invalid incident batch action.")
    try:
        incident = get_incident(incident_id)
    except frappe.DoesNotExistError:
        return {"error": "NOT_FOUND"}
    members = read_members(incident.name)
    eligible, blocked, reason = member_eligibility(incident, action, members)
    return {
        "revision": incident.revision,
        "snapshot": member_snapshot(members),
        "eligible": [str(ticket.name) for ticket in eligible],
        "blocked": [str(ticket.name) for ticket in blocked],
        "already_resolved": [str(ticket.name) for ticket in members if ticket.status == "Resolved"],
        "blocked_reason": state_blocker(incident, action) or reason,
    }


def begin(data, actor, action):
    incident = get_incident(data["incident_id"], for_update=True)
    if incident.revision != data["expected_revision"]:
        return {"error": "STALE_REVISION"}, {}, None
    if reason := state_blocker(incident, action, for_update=True):
        return {"error": reason}, {}, None
    members = read_members(incident.name, for_update=True)
    if member_snapshot(members) != data["preview"]:
        return {"error": "REVIEW_CHANGED"}, {}, None
    eligible, _, reason = member_eligibility(incident, action, members)
    if reason:
        return {"error": reason}, {}, None
    start = action == "start"
    if not start and not data["note"].strip():
        return {"error": "INVALID_TRANSITION"}, {}, None
    target = "In Progress" if start else "Resolved"
    batch = frappe.get_doc(
        doctype=BATCH, incident=incident.name, target_status=target, actor_uuid=actor,
        resolution_note=data["note"], state="Active",
        final_priority=(
            json.dumps(data["final_incident_priority"])
            if not start and data.get("final_incident_priority") else None
        ),
    ).insert(ignore_permissions=True)
    for ticket in eligible:
        frappe.get_doc(doctype=ITEM, batch=batch.name, ticket=ticket.name,
                       expected_revision=ticket[REVISION], outcome="Pending",
                       final_priority=json.dumps(data["final_scores"].get(str(ticket.name))) if not start else None,
                       operation_id=str(uuid5(NAMESPACE_URL, f"campus:{batch.name}:{ticket.name}"))
                       ).insert(ignore_permissions=True)
    incident.priority_snapshot = json.dumps(data["incident_priority"])
    incident.active_batch = batch.name
    incident.state = "In Progress" if start else "Resolving"
    incident.revision += 1
    incident.save(ignore_permissions=True)
    return ({"batch_id": batch.name, "revision": incident.revision},
            {"incident": incident.name, "target": target}, batch.name)


def progress(batch_id, failure_start=0, failure_limit=50):
    if not 0 <= failure_start <= 2_147_483_647 or failure_limit < 1:
        frappe.throw("Invalid batch failure page.")
    failure_limit = min(failure_limit, 100)
    batch = frappe.db.get_value(BATCH, batch_id, ["incident", "target_status", "state"], as_dict=True)
    if not batch:
        return {"error": "NOT_FOUND"}
    counts = {state: frappe.db.count(ITEM, {"batch": batch_id, "outcome": state}) for state in OUTCOMES}
    failures = frappe.get_all(ITEM, filters={"batch": batch_id, "outcome": "Failed"},
                              fields=["ticket", "failure_code", "attempts"], order_by="ticket asc",
                              limit_start=failure_start, limit_page_length=failure_limit + 1)
    return {**batch, "id": batch_id, "counts": counts, "failures": failures[:failure_limit],
            "failures_truncated": len(failures) > failure_limit}


@frappe.whitelist(methods=["GET"])
def batch_details(batch_id, failure_start: int = 0, failure_limit: int = 50):
    require_integration_user()
    return progress(batch_id, failure_start, failure_limit)


def lock_batch(incident_id, batch_id):
    try:
        incident = get_incident(incident_id, for_update=True)
    except frappe.DoesNotExistError:
        return None, None
    batch = frappe.db.get_value(BATCH, {"name": batch_id, "incident": incident.name}, BATCH_FIELDS,
                                as_dict=True, for_update=True)
    return incident, batch


def is_active(incident, batch):
    return bool(batch and batch.state == "Active" and incident.active_batch == batch.name)


@frappe.whitelist(methods=["POST"])
def reconcile(batch_id, failure_start: int = 0, failure_limit: int = 50):
    require_integration_user()
    incident_id = frappe.db.get_value(BATCH, batch_id, "incident")
    if not incident_id:
        return {"error": "NOT_FOUND"}
    incident, batch = lock_batch(incident_id, batch_id)
    result = progress(batch_id, failure_start, failure_limit)
    if is_active(incident, batch) and (not batch.reconcile_requested_at or
            now_datetime() - get_datetime(batch.reconcile_requested_at) >= RECONCILE_INTERVAL):
        enqueue_after_commit(batch_id)
    return result


def retry_item(data):
    incident, batch = lock_batch(data["incident_id"], data["batch_id"])
    if not batch:
        return {"error": "NOT_FOUND"}, {}, None
    if not is_active(incident, batch):
        return {"error": "INCIDENT_LOCKED"}, {}, None
    item = frappe.db.get_value(ITEM, {"batch": batch.name, "ticket": data["ticket_id"]},
                               ["name", "ticket", "outcome", "failure_code", "attempts"],
                               as_dict=True, for_update=True)
    if not item:
        return {"error": "NOT_FOUND"}, {}, None
    if item.outcome != "Failed":
        return {"error": "BATCH_ITEM_NOT_FAILED"}, {}, None
    try:
        ticket = load_ticket(str(item.ticket), for_update=True)
    except frappe.DoesNotExistError:
        return {"error": "NOT_FOUND"}, {}, None
    if not history_matches(ticket, read_events(ticket.name, for_update=True)):
        return {"error": "HISTORY_MISMATCH"}, {}, None
    if ticket.get(LINK) != incident.name:
        return {"error": "INCIDENT_LOCKED"}, {}, None
    if ticket.get(REVISION) != data["expected_revision"]:
        return {"error": "STALE_REVISION"}, {}, None
    if NEXT_STATUS.get(ticket.status) != batch.target_status:
        return {"error": "INVALID_TRANSITION"}, {}, None
    frappe.db.set_value(ITEM, item.name, {"outcome": "Pending", "attempts": 0, "failure_code": "",
                                         "expected_revision": ticket.get(REVISION)})
    return ({"batch_id": batch.name, "ticket_id": ticket.name, "outcome": "Pending",
             "expected_revision": ticket.get(REVISION)},
            {"incident": incident.name, "batch": batch.name, "ticket": ticket.name,
             "previous_attempts": item.attempts, "previous_failure_code": item.failure_code,
             "reason": data["reason"]}, batch.name)


def abort_batch(data):
    incident, batch = lock_batch(data["incident_id"], data["batch_id"])
    if not batch:
        return {"error": "NOT_FOUND"}, {}
    if not is_active(incident, batch):
        return {"error": "INCIDENT_LOCKED"}, {}
    if incident.revision != data["expected_incident_revision"]:
        return {"error": "STALE_REVISION"}, {}
    items = frappe.db.get_values(ITEM, {"batch": batch.name}, ["outcome"], as_dict=True,
                                 order_by="name asc", for_update=True)
    counts = {state: sum(item.outcome == state for item in items) for state in OUTCOMES}
    if not counts["Failed"]:
        return {"error": "BATCH_HAS_NO_FAILURES"}, {}
    incident.state = "Open" if batch.target_status == "In Progress" and not counts["Succeeded"] else "In Progress"
    incident.active_batch = None
    incident.revision += 1
    incident.save(ignore_permissions=True)
    frappe.db.set_value(BATCH, batch.name, {"state": "Aborted", "finished_at": now_datetime()})
    return ({"batch_id": batch.name, "state": "Aborted", "incident_state": incident.state,
             "revision": incident.revision, "counts": counts},
            {"incident": incident.name, "batch": batch.name, "state": incident.state,
             "counts": counts, "reason": data["reason"]})


def finalize(incident, batch):
    if frappe.db.get_value(ITEM, {"batch": batch.name, "outcome": ["!=", "Succeeded"]}, "name", for_update=True):
        return
    members = read_members(incident.name, for_update=True)
    if not members or any(t.status not in (batch.target_status, "Resolved") for t in members):
        return
    now = now_datetime()
    if batch.target_status == "Resolved":
        incident.state = "Resolved"
        if batch.get("final_priority"):
            incident.priority_snapshot = batch.final_priority
        # Completion is verified here as UTC ISO-8601. Service restoration time may still be unknown.
        incident.completed_at = datetime.now(timezone.utc).isoformat()
    incident.active_batch = None
    incident.revision += 1
    incident.save(ignore_permissions=True)
    frappe.db.set_value(BATCH, batch.name, {"state": "Completed", "finished_at": now})


def eligible(item):
    return item.outcome in ("Pending", "Failed") and item.attempts < MAX_ATTEMPTS


def record_failure(incident_id, batch_id, item_id, error):
    trace = frappe.get_traceback()
    disconnected = isinstance(error, frappe.db.InterfaceError) or (
        isinstance(error, frappe.db.OperationalError) and error.args and error.args[0] in CONNECTION_ERRORS
    )
    transient = disconnected or isinstance(error, (frappe.QueryDeadlockError, frappe.QueryTimeoutError))
    try:
        if disconnected:
            frappe.db.close()
        frappe.db.rollback()
        incident, batch = lock_batch(incident_id, batch_id)
        if is_active(incident, batch):
            item = frappe.get_doc(ITEM, item_id, for_update=True)
            if eligible(item):
                frappe.db.set_value(ITEM, item_id, {"outcome": "Failed", "failure_code": "WORKER_ERROR",
                                                    "attempts": item.attempts + 1 if transient else MAX_ATTEMPTS})
        frappe.log_error(title="Campus batch item error", message=trace, reference_doctype=ITEM, reference_name=item_id)
        frappe.db.commit()
        return True
    except Exception:
        frappe.logger("campus_ops", allow_site=True).exception("Could not persist failure for batch item %s", item_id)
        with suppress(Exception):
            frappe.db.rollback()
        return False


def process(batch_id):
    previous_user = frappe.session.user
    try:
        frappe.set_user(integration_user())
        require_integration_user()
        initial = frappe.db.get_value(BATCH, batch_id, ["incident", "state"], as_dict=True)
        if not initial or initial.state != "Active":
            return
        ids = frappe.get_all(ITEM, filters={"batch": batch_id, "outcome": ["in", ["Pending", "Failed"]],
                             "attempts": ["<", MAX_ATTEMPTS]}, pluck="name", order_by="creation asc, name asc",
                             limit_page_length=20)
        for item_id in ids:
            try:
                incident, batch = lock_batch(initial.incident, batch_id)
                if not is_active(incident, batch):
                    frappe.db.rollback()
                    return
                item = frappe.get_doc(ITEM, item_id, for_update=True)
                if not eligible(item):
                    frappe.db.rollback()
                    continue
                if frappe.db.get_value(TICKET, item.ticket, LINK, for_update=True) != incident.name:
                    result = {"error": "INCIDENT_LOCKED"}
                else:
                    result = apply_transition(str(item.ticket), batch.actor_uuid, item.operation_id, batch.target_status,
                                              item.expected_revision, batch.resolution_note or "", batch_id=batch_id,
                                              final_priority=item.final_priority)
                if code := result.get("error"):
                    frappe.db.set_value(ITEM, item_id, {"outcome": "Failed", "attempts": MAX_ATTEMPTS,
                                                       "failure_code": code if code in PERMANENT_ERRORS else "WORKER_ERROR"})
                else:
                    frappe.db.set_value(ITEM, item_id, {"outcome": "Succeeded", "attempts": item.attempts + 1,
                                                       "failure_code": ""})
                frappe.db.commit()
            except Exception as error:
                if not record_failure(initial.incident, batch_id, item_id, error):
                    return
        incident, batch = lock_batch(initial.incident, batch_id)
        if is_active(incident, batch):
            finalize(incident, batch)
            if frappe.db.get_value(ITEM, {"batch": batch_id, "outcome": ["in", ["Pending", "Failed"]],
                                         "attempts": ["<", MAX_ATTEMPTS]}, "name", for_update=True):
                enqueue_after_commit(batch_id)
        frappe.db.commit()
    finally:
        frappe.set_user(previous_user)
