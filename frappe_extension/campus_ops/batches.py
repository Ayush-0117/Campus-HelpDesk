"""Durable batch intent and one committed ticket/event/item per worker transaction."""
import json
from uuid import NAMESPACE_URL, uuid5

import frappe
from frappe.utils import now_datetime

from .incidents import get_incident, read_members
from .tickets import REVISION, apply_transition, require_integration_user

BATCH = "Campus Batch"
ITEM = "Campus Batch Item"


def enqueue(batch_id):
    try:
        frappe.enqueue("campus_ops.batches.process", batch_id=batch_id, queue="short", timeout=600)
    except Exception:
        # The batch is already committed. Support can reconcile its durable items.
        frappe.log_error(title="Campus batch enqueue unavailable", message=f"Batch {batch_id} needs reconciliation.")


def enqueue_after_commit(batch_id):
    frappe.db.after_commit.add(lambda: enqueue(batch_id))


def begin(data, actor, action):
    incident = get_incident(data["incident_id"], for_update=True)
    if incident.revision != data["expected_revision"]:
        return {"error": "STALE_REVISION"}, {}
    start = action == "start"
    if incident.active_batch or incident.state != ("Open" if start else "In Progress"):
        return {"error": "INCIDENT_LOCKED"}, {}
    members = read_members(incident.name, for_update=True)
    snapshot = {str(t.name): [t.status, str(t.modified)] for t in members}
    if not members or snapshot != data["preview"]:
        return {"error": "REVIEW_CHANGED"}, {}
    if not start and (not data["note"].strip() or any(t.status == "Open" for t in members)):
        return {"error": "INVALID_TRANSITION"}, {}
    target = "In Progress" if start else "Resolved"
    batch = frappe.get_doc(doctype=BATCH, incident=incident.name, target_status=target, actor_uuid=actor,
                           resolution_note=data["note"], state="Active").insert(ignore_permissions=True)
    for ticket in members:
        if ticket.status != ("Open" if start else "In Progress"):
            if ticket.status not in ("In Progress", "Resolved"):
                frappe.throw("Unexpected member state.")
            continue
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
    enqueue_after_commit(batch.name)
    return {"batch_id": batch.name, "revision": incident.revision}, {"incident": incident.name, "target": target}


def progress(batch_id):
    batch = frappe.db.get_value(BATCH, batch_id, ["incident", "target_status", "state"], as_dict=True)
    if not batch:
        return {"error": "NOT_FOUND"}
    counts = {state: frappe.db.count(ITEM, {"batch": batch_id, "outcome": state})
              for state in ("Pending", "Succeeded", "Failed")}
    failures = frappe.get_all(ITEM, filters={"batch": batch_id, "outcome": "Failed"},
                              fields=["ticket", "failure_code", "attempts"], order_by="ticket", limit_page_length=50)
    return {**batch, "id": batch_id, "counts": counts, "failures": failures}


@frappe.whitelist(methods=["GET"])
def batch_details(batch_id):
    require_integration_user()
    return progress(batch_id)


@frappe.whitelist(methods=["POST"])
def reconcile(batch_id):
    require_integration_user()
    result = progress(batch_id)
    if result.get("state") == "Active":
        enqueue_after_commit(batch_id)
    return result


def finalize(batch):
    incident = get_incident(batch.incident, for_update=True)
    if incident.active_batch != batch.name:
        return
    if frappe.db.exists(ITEM, {"batch": batch.name, "outcome": ["!=", "Succeeded"]}):
        return
    members = read_members(incident.name, for_update=True)
    if not members or any(t.status not in (batch.target_status, "Resolved") for t in members):
        return
    now = now_datetime()
    if batch.target_status == "Resolved":
        incident.state = "Resolved"
        # Completion is verified here. Service restoration time may still be unknown.
        incident.completed_at = str(now)
    incident.active_batch = None
    incident.revision += 1
    incident.save(ignore_permissions=True)
    frappe.db.set_value(BATCH, batch.name, {"state": "Completed", "finished_at": now})


def process(batch_id):
    previous_user = frappe.session.user
    try:
        frappe.set_user("campus-api@example.com")
        require_integration_user()
        batch = frappe.get_doc(BATCH, batch_id)
        if batch.state != "Active":
            return
        ids = frappe.get_all(ITEM, filters={"batch": batch_id, "outcome": ["in", ["Pending", "Failed"]],
                             "attempts": ["<", 3]}, pluck="name", order_by="creation asc", limit_page_length=20)
        for item_id in ids:
            try:
                incident = get_incident(batch.incident, for_update=True)
                item = frappe.get_doc(ITEM, item_id, for_update=True)
                if incident.active_batch != batch.name or item.outcome == "Succeeded" or item.attempts >= 3:
                    frappe.db.rollback()
                    continue
                result = apply_transition(str(item.ticket), batch.actor_uuid, item.operation_id, batch.target_status,
                                          item.expected_revision, batch.resolution_note or "", batch_id=batch_id,
                                          final_priority=item.final_priority)
                if result.get("error"):
                    frappe.db.set_value(ITEM, item_id, {"outcome": "Failed", "attempts": 3, "failure_code": result["error"]})
                else:
                    frappe.db.set_value(ITEM, item_id, {"outcome": "Succeeded", "attempts": item.attempts+1,
                                                       "failure_code": ""})
                frappe.db.commit()
            except Exception:
                frappe.db.rollback()
                item = frappe.get_doc(ITEM, item_id, for_update=True)
                if item.outcome != "Succeeded":
                    frappe.db.set_value(ITEM, item_id, {"outcome": "Failed", "attempts": item.attempts+1,
                                                       "failure_code": "WORKER_ERROR"})
                frappe.db.commit()
        finalize(batch)
        if frappe.db.exists(ITEM, {"batch": batch_id, "outcome": ["!=", "Succeeded"], "attempts": ["<", 3]}):
            enqueue_after_commit(batch_id)
        frappe.db.commit()
    finally:
        frappe.set_user(previous_user)
