"""Campus incident decisions, membership and audit records in the Frappe database."""
from datetime import datetime
import hashlib
from html import escape
import json
import re

import frappe

from .tickets import OWNER, TICKET, load_ticket, require_integration_user, uuid_text


INCIDENT = "Campus Incident"
REVIEW = "Campus Review Decision"
AUDIT = "Campus Incident Audit"
LINK = "custom_campus_incident"
ACTIVE = ("Open", "In Progress")
INCIDENT_FIELDS = [
    "title", "description", "category", "subcategory", "location", "state", "revision", "service",
    "severity", "urgency", "detected_at", "assignee_uuid", "assigned_by", "assigned_at",
    "priority_snapshot", "override_data", "modified", "active_batch", "restored_at", "completed_at",
]
MEMBER_FIELDS = ["name", OWNER, "subject", "status", "modified", "creation", "ticket_type",
                 "custom_campus_subcategory", "custom_campus_triage", "custom_campus_revision"]
REVIEW_FIELDS = ["name", "source_ticket", "candidate_kind", "candidate_id", "source_fingerprint",
                 "candidate_fingerprint", "decision", "creation"]


def encode(value):
    return json.dumps(value, ensure_ascii=False)


def load_json_dict(raw):
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def parse_aware_iso(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def get_incident(incident_id, *, for_update=False):
    if not isinstance(incident_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", incident_id):
        frappe.throw("Invalid Campus incident identifier.", frappe.DoesNotExistError)
    return frappe.get_doc(INCIDENT, incident_id, for_update=for_update)


def read_members(incident_id, *, for_update=False):
    return frappe.db.get_values(
        TICKET, {LINK: incident_id}, MEMBER_FIELDS, as_dict=True,
        order_by="name asc", for_update=for_update,
    )


def incident_record(incident):
    return {"id": incident.name, **{key: incident.get(key) for key in INCIDENT_FIELDS},
            "members": read_members(incident.name)}


@frappe.whitelist(methods=["GET"])
def incident_details(incident_id):
    require_integration_user()
    if not frappe.db.exists(INCIDENT, incident_id):
        return {"error": "NOT_FOUND"}
    return incident_record(get_incident(incident_id))


@frappe.whitelist(methods=["GET"])
def incident_index(start: int = 0, limit: int = 50, active: int = 0, state: str = "", owner: str = "",
                   priority: str = "", category: str = ""):
    require_integration_user()
    if start < 0 or not 1 <= limit <= 101:
        frappe.throw("Invalid incident page.")
    if state not in ("", "Active", "Open", "In Progress", "Resolving", "Resolved"):
        frappe.throw("Invalid incident state filter.")
    if priority not in ("", "Low", "Medium", "High", "Urgent"):
        frappe.throw("Invalid incident priority filter.")
    clauses = ["1=1"]
    params = {"start": start, "limit": limit}
    if active:
        clauses.append("state IN ('Open', 'In Progress')")
    elif state == "Active":
        clauses.append("state IN ('Open', 'In Progress', 'Resolving')")
    elif state:
        clauses.append("state = %(state)s")
        params["state"] = state
    if owner:
        clauses.append("assignee_uuid = %(owner)s")
        params["owner"] = uuid_text(owner)
    if priority:
        clauses.append("JSON_VALUE(priority_snapshot, '$.effective_band') = %(priority)s")
        params["priority"] = priority
    if category:
        clauses.append("category = %(category)s")
        params["category"] = category
    from .dashboard import utc_iso_sql
    detected_utc = f"COALESCE({utc_iso_sql('detected_at')}, '9999-12-31 23:59:59')"
    ordering = (
        "creation desc, name desc" if active else
        "FIELD(JSON_VALUE(priority_snapshot,'$.effective_band'),'Low','Medium','High','Urgent') DESC, "
        f"CAST(JSON_VALUE(priority_snapshot,'$.score') AS DOUBLE) DESC, {detected_utc} ASC, name ASC"
    )
    select_fields = ", ".join(["name", *INCIDENT_FIELDS])
    rows = frappe.db.sql(
        f"SELECT {select_fields} FROM `tab{INCIDENT}` WHERE {' AND '.join(clauses)} "
        f"ORDER BY {ordering} LIMIT %(limit)s OFFSET %(start)s",
        params, as_dict=True,
    )
    if not rows:
        return {"items": []}
    members = frappe.get_all(TICKET, filters={LINK: ["in", [row.name for row in rows]]},
                             fields=[LINK, *MEMBER_FIELDS], order_by="name asc")
    grouped = {row.name: [] for row in rows}
    for member in members:
        grouped[member.pop(LINK)].append(member)
    return {"items": [dict(row, id=row.name, members=grouped[row.name]) for row in rows]}


@frappe.whitelist(methods=["GET"])
def review_history(ticket_id):
    require_integration_user()
    load_ticket(ticket_id)
    direct = frappe.get_all(REVIEW, filters={"source_ticket": ticket_id}, fields=REVIEW_FIELDS)
    inverse = frappe.get_all(REVIEW, filters={"candidate_id": ticket_id, "candidate_kind": "ticket"},
                             fields=REVIEW_FIELDS)
    return {"items": sorted(direct + inverse, key=lambda row: (row.creation, row.name), reverse=True)}


def audit_id(actor_uuid, operation_id):
    return hashlib.sha256(f"{actor_uuid}:{operation_id}".encode()).hexdigest()


def read_audit(key, digest, *, for_update=False):
    audit = frappe.db.get_value(AUDIT, key, ["operation_digest", "result"], as_dict=True, for_update=for_update)
    if not audit:
        return None
    if audit.operation_digest != digest:
        return {"error": "IDEMPOTENCY_CONFLICT"}
    return json.loads(audit.result)


@frappe.whitelist(methods=["GET"])
def incident_replay(actor_uuid, operation_id, digest):
    require_integration_user()
    return read_audit(audit_id(uuid_text(actor_uuid), uuid_text(operation_id)), digest) or {}


def record_review(review, actor, decision):
    frappe.get_doc(
        doctype=REVIEW, reviewer_uuid=actor, decision=decision,
        source_ticket=review["source_ticket"], candidate_kind=review["candidate_kind"],
        candidate_id=review["candidate_id"], source_fingerprint=review.get("source_fingerprint"),
        candidate_fingerprint=review.get("candidate_fingerprint"),
        reason=escape(review.get("reason", ""), quote=False), breakdown=encode(review["breakdown"]),
    ).insert(ignore_permissions=True)


def check_reporters(expected, priority, members):
    observed = sorted({row.get(OWNER) for row in members if row.get(OWNER)})
    return observed == expected and priority["reporter_count"] == len(observed)


def check_tickets(reports, incident_id=None, *, ready=True):
    tickets = [load_ticket(name, for_update=True) for name in sorted(reports)]
    if any(str(ticket.modified) != reports[ticket.name] or (ticket.get(LINK) or None) != incident_id
           or (ready and ticket.status not in ACTIVE) for ticket in tickets):
        return []
    return tickets


def create_incident(data, actor):
    tickets = check_tickets(data["reports"])
    if not tickets or not check_reporters(data["reporters"], data["priority"], tickets):
        return {"error": "REVIEW_CHANGED"}, {}
    details = data["details"]
    incident = frappe.get_doc(
        doctype=INCIDENT, title=escape(details["title"], quote=False),
        description=escape(details["description"], quote=False), category=details["category"],
        subcategory=details["subcategory"], location=escape(details["location"], quote=False),
        service=details["service"], severity=details["severity"], urgency=details["urgency"],
        detected_at=data["now"], assignee_uuid=uuid_text(details["assignee_uuid"]), assigned_by=actor,
        assigned_at=data["now"], state="Open", revision=1, priority_snapshot=encode(data["priority"]),
    ).insert(ignore_permissions=True)
    for ticket in tickets:
        frappe.db.set_value(TICKET, ticket.name, LINK, incident.name)
    for review in data["reviews"]:
        record_review({**review, "candidate_kind": "incident", "candidate_id": incident.name}, actor, "link")
    return {"id": incident.name, "revision": 1}, {"tickets": list(data["reports"]), "assignee_uuid": incident.assignee_uuid}


def update_incident(data, actor, action):
    incident = get_incident(data["incident_id"], for_update=True)
    if incident.revision != data["expected_revision"]:
        return {"error": "STALE_REVISION"}, {}
    if incident.state not in ACTIVE or incident.active_batch:
        return {"error": "INCIDENT_LOCKED"}, {}

    members = read_members(incident.name, for_update=True)
    prior_snapshot = load_json_dict(incident.priority_snapshot)
    updates = {"revision": incident.revision + 1, "priority_snapshot": encode(data["priority"])}
    details = {"before_priority": prior_snapshot.get("effective_band"),
               "after_priority": data["priority"]["effective_band"]}
    if action in ("link", "unlink"):
        linking = action == "link"
        tickets = check_tickets(data["reports"], None if linking else incident.name, ready=linking)
        if not tickets:
            return {"error": "REVIEW_CHANGED"}, {}
        prospective = members + tickets if linking else [row for row in members if row.name not in data["reports"]]
        if not check_reporters(data["reporters"], data["priority"], prospective):
            return {"error": "REVIEW_CHANGED"}, {}
        for ticket in tickets:
            frappe.db.set_value(TICKET, ticket.name, LINK, incident.name if linking else None)
            if not linking and str(ticket.name) in data.get("standalone_scores", {}):
                frappe.db.set_value(TICKET, ticket.name, {"custom_campus_priority": encode(data["standalone_scores"][str(ticket.name)]),
                                                         "custom_campus_review_state": "Pending"})
            if linking and incident.state == "In Progress" and ticket.status == "Open":
                from uuid import uuid5, NAMESPACE_URL
                from .tickets import apply_transition
                op = str(uuid5(NAMESPACE_URL, f"campus-late-join:{incident.name}:{incident.revision}:{ticket.name}"))
                changed = apply_transition(str(ticket.name), actor, op, "In Progress", ticket.custom_campus_revision, "")
                if changed.get("error"):
                    return changed, {}
        for review in data["reviews"]:
            record_review(review, actor, action)
        details.update({"tickets": list(data["reports"]), "reason": data.get("reason", "")})
    else:
        if not check_reporters(data["reporters"], data["priority"], members):
            return {"error": "REVIEW_CHANGED"}, {}
        changes = data["changes"]
        if action == "refresh":
            prior_as_of = parse_aware_iso(prior_snapshot.get("as_of"))
            new_as_of = parse_aware_iso(data["priority"].get("as_of"))
            if prior_as_of and new_as_of and new_as_of < prior_as_of:
                return {"error": "STALE_REVISION"}, {}
        changed = False
        for field in ("severity", "urgency", "service"):
            if field in changes and changes[field] != incident.get(field):
                updates[field] = changes[field]
                details[field] = {"from": incident.get(field), "to": changes[field]}
                changed = True
        if "assignee_uuid" in changes and changes["assignee_uuid"] != incident.assignee_uuid:
            updates.update(assignee_uuid=uuid_text(changes["assignee_uuid"]), assigned_by=actor, assigned_at=data["now"])
            details["assignment"] = {"from": incident.assignee_uuid, "to": updates["assignee_uuid"]}
            changed = True
        if changes.get("reason"):
            details["reason"] = changes["reason"]
        if incident.override_data:
            old_override = json.loads(incident.override_data)
            if old_override and datetime.fromisoformat(old_override["expires_at"]) <= datetime.fromisoformat(data["now"]):
                details["expired_override"] = old_override
                if "override" not in changes:
                    updates["override_data"] = None
                    changed = True
        if "override" in changes:
            current_override = json.loads(incident.override_data or "null")
            if changes["override"] != current_override:
                details["override"] = {"from": current_override, "to": changes["override"]}
                updates["override_data"] = None if changes["override"] is None else encode(changes["override"])
                changed = True
        if not changed:
            fields = ("effective_band", "override", "age_floor", "critical_floor", "reporter_count")
            same_state = (
                {k: prior_snapshot.get(k) for k in fields}
                == {k: data["priority"].get(k) for k in fields}
            )
            if same_state:
                updates.pop("revision", None)
                if action == "update":
                    return {"id": incident.name, "revision": incident.revision}, details
    incident.update(updates)
    incident.save(ignore_permissions=True)
    return {"id": incident.name, "revision": incident.revision}, details


def reject_candidate(data, actor):
    review = data["review"]
    if review["candidate_kind"] == "incident":
        candidate = get_incident(review["candidate_id"], for_update=True)
        if candidate.state not in ACTIVE or str(candidate.modified) != data["candidate_modified"]:
            return {"error": "REVIEW_CHANGED"}, {}
    if not check_tickets(data["reports"]):
        return {"error": "REVIEW_CHANGED"}, {}
    record_review(review, actor, "reject")
    return {"decision": "reject"}, {"source_ticket": review["source_ticket"], "candidate": review["candidate_id"]}


def _lock_ticket_and_incident(ticket_id):
    # Match tickets.py lock order (Incident -> Ticket) to avoid deadlocks with batches.begin().
    linked = frappe.db.get_value(TICKET, ticket_id, LINK)
    parent = (
        frappe.db.get_value(INCIDENT, linked, ["state", "active_batch"], as_dict=True, for_update=True)
        if linked else None
    )
    ticket = load_ticket(ticket_id, for_update=True)
    if (linked or None) != (ticket.get(LINK) or None):
        return None, "INCIDENT_LOCKED"
    if parent and (parent.state in ("Resolving", "Resolved") or parent.active_batch):
        return None, "INCIDENT_LOCKED"
    return ticket, None


def classify_ticket(data, actor):
    ticket, lock_error = _lock_ticket_and_incident(data["ticket_id"])
    if lock_error:
        return {"error": lock_error}, {}
    if ticket.status == "Resolved":
        return {"error": "INVALID_TRANSITION"}, {}
    if ticket.custom_campus_revision != data["expected_revision"] or str(ticket.modified) != data["modified"]:
        return {"error": "STALE_REVISION"}, {}
    updates = data["updates"]
    before = {field: ticket.get(field) for field in updates}
    frappe.db.set_value(TICKET, ticket.name, {**updates, "custom_campus_review_state": "Pending", "custom_campus_priority": encode(data["priority"])})
    return {"id": ticket.name, "revision": ticket.custom_campus_revision}, {
        "before": before, "after": updates, "reason": data["reason"],
    }


@frappe.whitelist(methods=["POST"])
def incident_command(actor_uuid, operation_id, digest, action, data):
    require_integration_user()
    actor = uuid_text(actor_uuid)
    operation = uuid_text(operation_id)
    key = audit_id(actor, operation)
    prior = read_audit(key, digest)
    if prior:
        return prior

    frappe.db.savepoint("campus_incident_operation")
    try:
        audit = frappe.get_doc(doctype=AUDIT, action=action, actor_uuid=actor, operation_digest=digest)
        audit.insert(ignore_permissions=True, set_name=key)
    except frappe.DuplicateEntryError:
        frappe.db.rollback(save_point="campus_incident_operation")
        return read_audit(key, digest, for_update=True)

    enqueue_batch_id = None
    if action == "create":
        result, details = create_incident(data, actor)
    elif action in ("link", "unlink", "update", "refresh"):
        result, details = update_incident(data, actor, action)
    elif action == "reject":
        result, details = reject_candidate(data, actor)
    elif action == "publication":
        from .publications import write
        result, details = write(data, actor)
    elif action in ("start", "resolve"):
        from .batches import begin
        result, details, enqueue_batch_id = begin(data, actor, action)
    elif action == "retry_batch_item":
        from .batches import retry_item
        result, details, enqueue_batch_id = retry_item(data)
        details["operation_id"] = operation
    elif action == "abort_batch":
        from .batches import abort_batch
        result, details = abort_batch(data)
        details["operation_id"] = operation
    elif action == "ticket_priority":
        ticket, lock_error = _lock_ticket_and_incident(data["ticket_id"])
        if lock_error:
            result, details = {"error": lock_error}, {}
        elif ticket.status == "Resolved":
            result, details = {"error": "INVALID_TRANSITION"}, {}
        elif ticket.custom_campus_revision != data["expected_revision"] or str(ticket.modified) != data["modified"]:
            result, details = {"error": "STALE_REVISION"}, {}
        else:
            prior_priority = load_json_dict(ticket.custom_campus_priority)
            prior_as_of = parse_aware_iso(prior_priority.get("as_of"))
            new_as_of = parse_aware_iso(data["priority"].get("as_of"))
            if prior_as_of and new_as_of and new_as_of < prior_as_of:
                result, details = {"error": "STALE_REVISION"}, {}
            else:
                previous = json.loads(ticket.custom_campus_triage or "{}")
                frappe.db.set_value(TICKET, ticket.name, {"custom_campus_review_state": data.get("review_state", ticket.custom_campus_review_state),
                                                         "custom_campus_triage": encode(data["triage"]),
                                                         "custom_campus_priority": encode(data["priority"])},
                                    update_modified=previous != data["triage"])
                result = {"id": ticket.name, "priority": data["priority"]}
                details = {"ticket": ticket.name, "before": previous, "after": data["triage"], "reason": data["reason"]}
                old_override = previous.get("override")
                if old_override and datetime.fromisoformat(old_override["expires_at"]) <= datetime.fromisoformat(data["priority"]["as_of"]):
                    details["expired_override"] = old_override
    elif action == "classify":
        result, details = classify_ticket(data, actor)
    else:
        frappe.throw("Unknown incident operation.")
    if result.get("error"):
        frappe.db.rollback(save_point="campus_incident_operation")
        return result
    frappe.db.set_value(AUDIT, audit.name, {"result": encode(result), "details": encode(details)})
    if enqueue_batch_id:
        from .batches import enqueue_after_commit
        enqueue_after_commit(enqueue_batch_id)
    return result
