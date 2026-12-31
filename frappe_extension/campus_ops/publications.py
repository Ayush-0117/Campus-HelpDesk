"""Private publication commands and a reader query that applies audience before paging."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import re

import frappe

from .incidents import get_incident, read_members
from .tickets import OWNER, require_integration_user

PUB = "Campus Publication"
PUBLIC = ["name", "kind", "headline", "body", "notice_type", "published_at", "pinned", "expires_at", "report_fields", "modified"]
EDITOR = PUBLIC + ["audience", "department", "state", "incident", "revision"]
DERIVED_FACT_KEYS = ("service", "area", "unique_reporters", "restored_at")


def canonical_utc(value):
    if not isinstance(value, str) or not value.strip():
        frappe.throw("Expected an ISO-8601 UTC timestamp.")
    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        frappe.throw("Timestamp must include a timezone offset.")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")


def derived_report_facts(incident, *, for_update=False):
    members = read_members(incident.name, for_update=for_update)
    return {
        "service": incident.service,
        "area": incident.location or "Unknown",
        "unique_reporters": len({t[OWNER] for t in members if t.get(OWNER)}),
        "restored_at": incident.restored_at or "Unknown",
    }


def canonical_content(values):
    normalized = {
        "kind": values["kind"],
        "headline": values["headline"],
        "body": values["body"],
        "audience": values["audience"],
        "department": values.get("department") or "",
        "incident": values.get("incident") or "",
        "pinned": bool(values.get("pinned")),
        "expires_at": canonical_utc(values["expires_at"]) if values.get("expires_at") else None,
        "notice_type": values.get("notice_type") or "Announcement",
    }
    if values["kind"] == "Report":
        fields = values.get("report_fields") or {}
        normalized["report_fields"] = {
            key: fields.get(key, "") for key in ("verified_start", "root_cause", "resolution_actions", "preventive_steps")
        }
    return normalized


def review_token(revision, values, facts):
    payload = json.dumps(
        {"revision": int(revision), "content": canonical_content(values), "report_facts": facts},
        sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


@frappe.whitelist(methods=["POST"])
def preview(values, publication_id=None, expected_revision=0):
    require_integration_user()
    if not isinstance(values, dict) or values.get("kind") != "Report":
        frappe.throw("Preview is only supported for reports.")
    if isinstance(expected_revision, bool):
        frappe.throw("Invalid expected revision.")
    try:
        revision = int(expected_revision)
    except (TypeError, ValueError):
        frappe.throw("Invalid expected revision.")
    if revision < 0:
        frappe.throw("Invalid expected revision.")
    if publication_id is not None:
        if not isinstance(publication_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", publication_id):
            return {"error": "NOT_FOUND"}
        doc = frappe.db.get_value(PUB, publication_id, ["name", "kind", "state", "revision"], as_dict=True)
        if not doc:
            return {"error": "NOT_FOUND"}
        if doc.state == "Archived":
            return {"error": "INVALID_STATE"}
        if doc.kind != "Report":
            return {"error": "REVIEW_CHANGED"}
        if doc.revision != revision:
            return {"error": "STALE_REVISION"}
    elif revision != 0:
        return {"error": "STALE_REVISION"}
    incident_id = values.get("incident")
    if not isinstance(incident_id, str) or not incident_id or not frappe.db.exists("Campus Incident", incident_id):
        return {"error": "REVIEW_CHANGED"}
    incident = get_incident(incident_id)
    if incident.state != "Resolved" or incident.active_batch:
        return {"error": "INCIDENT_LOCKED"}
    facts = derived_report_facts(incident)
    normalized = canonical_content(values)
    return {
        "revision": revision,
        "preview_token": review_token(revision, normalized, facts),
        "values": normalized,
        "report_facts": facts,
    }


@frappe.whitelist(methods=["POST"])
def browse(kind, audiences, department, now, editor=False, all_audiences=False, publication_id=None, start=0, limit=20):
    require_integration_user()
    if kind not in ("Notice", "Report") or not 0 <= int(start) or not 1 <= int(limit) <= 101:
        frappe.throw("Invalid publication query.")
    now = canonical_utc(now)
    doc = frappe.qb.DocType(PUB)
    query = frappe.qb.from_(doc).select(*(doc[field] for field in (EDITOR if editor else PUBLIC))).where(doc.kind == kind)
    if publication_id:
        query = query.where(doc.name == publication_id)
    if not editor:
        query = query.where((doc.state == "Published") & ((doc.expires_at.isnull()) | (doc.expires_at == "") |
                                                          (doc.expires_at > now)))
        if not all_audiences:
            visible = doc.audience.isin(["All", *audiences])
            if department:
                visible |= (doc.audience == "Department") & (doc.department == department)
            query = query.where(visible)
    from pypika.enums import Order
    rows = query.orderby(doc.pinned, order=Order.desc).orderby(doc.published_at, order=Order.desc).orderby(doc.name).limit(
        int(limit)).offset(int(start)).run(as_dict=True)
    return {"items": rows}


def write(data, actor):
    values = data["values"]
    action = data["verb"]
    if data.get("id"):
        if not frappe.db.exists(PUB, data["id"]):
            return {"error": "NOT_FOUND"}, {}
        doc = frappe.get_doc(PUB, data["id"], for_update=True)
        if doc.state == "Archived":
            return {"error": "INVALID_STATE"}, {}
        if doc.revision != data["expected_revision"]:
            return {"error": "STALE_REVISION"}, {}
    else:
        doc = frappe.get_doc(doctype=PUB, kind=values["kind"], author_uuid=actor, revision=0, state="Draft")
    before = doc.state
    before_fields = {key:doc.get(key) for key in ("headline","body","audience","department","report_fields","expires_at","pinned")}
    if action == "archive":
        doc.state = "Archived"
    else:
        if doc.kind != values["kind"] or (action == "save" and before == "Published"):
            return {"error": "REVIEW_CHANGED"}, {}
        if values.get("incident"):
            if not frappe.db.exists("Campus Incident", values["incident"]):
                return {"error": "REVIEW_CHANGED"}, {}
            incident = get_incident(values["incident"], for_update=True)
            if doc.kind == "Report" and (incident.state != "Resolved" or incident.active_batch):
                return {"error": "INCIDENT_LOCKED"}, {}
        elif doc.kind == "Report":
            return {"error": "REVIEW_CHANGED"}, {}
        if doc.kind == "Notice" and values.get("report_fields"):
            frappe.throw("Notices cannot include report fields.")
        fields = values.get("report_fields", {}).copy() if doc.kind == "Report" else {}
        if doc.kind == "Report":
            facts = derived_report_facts(incident, for_update=True)
            if action == "publish":
                expected_token = data.get("preview_token")
                if expected_token is not None:
                    if not isinstance(expected_token, str) or not hmac.compare_digest(
                        expected_token, review_token(doc.revision, values, facts),
                    ):
                        return {"error": "REVIEW_CHANGED"}, {}
                else:
                    saved_fields = json.loads(doc.report_fields or "{}")
                    if not isinstance(saved_fields, dict):
                        return {"error": "REVIEW_CHANGED"}, {}
                    saved_facts = {key: saved_fields.get(key) for key in DERIVED_FACT_KEYS}
                    if doc.incident != values["incident"] or saved_facts != facts:
                        return {"error": "REVIEW_CHANGED"}, {}
            fields.update(facts)
        expires_at = canonical_utc(values["expires_at"]) if values.get("expires_at") else None
        for field in ("headline", "body", "audience", "department", "incident", "pinned", "notice_type"):
            doc.set(field, values.get(field))
        doc.set("expires_at", expires_at)
        doc.report_fields = json.dumps(fields)
        if action == "publish":
            doc.state = "Published"
            doc.publisher_uuid = actor
            if not doc.published_at:
                doc.published_at = canonical_utc(data["now"])
    doc.revision += 1
    doc.save(ignore_permissions=True)
    return {"id": doc.name, "state": doc.state, "revision": doc.revision}, {
        "publication": doc.name, "previous_state": before, "new_state": doc.state,
        "revision": doc.revision, "reason": data.get("reason", ""), "audience": doc.audience,
        "changes": {key: {"from": old, "to": doc.get(key)} for key,old in before_fields.items() if old != doc.get(key)}}
