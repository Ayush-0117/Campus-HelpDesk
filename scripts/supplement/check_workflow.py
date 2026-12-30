"""Fictional follow-up, standalone priority and batch integration checks."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

from live_http import ROOT, login, send

student, second, support = (login(name) for name in ("student01", "student02", "support01"))
owner = send(support, "GET", "me/")["uuid"]
marker = "Supplement " + uuid4().hex[:10]
payload = {"title": marker, "description": "A fictional examination portal is unavailable.",
           "category": "Academic Systems", "subcategory": "Examination portal", "requester_email": "student01@example.com"}


def create():
    return send(student, "POST", "tickets/", 201, data=payload)["id"]


a, b = create(), create()
path = f"tickets/{a}/priority/"
send(student, "GET", path, 403)
baseline = send(support, "GET", path)
assert not baseline["triaged"] and baseline["saved"]["reporter_count"] == 1, baseline
change = {"expected_revision": 1, "expected_modified": baseline["modified_at"], "severity": "blocked",
          "service": "live_exam", "urgency": "active", "reason": "Verified active examination."}
key = uuid4()
result = send(support, "PATCH", path, data=change, key=key)
assert send(support, "PATCH", path, data=change, key=key) == result
assert result["priority"]["effective_band"] == "Urgent"
send(support, "PATCH", path, 409, data=change)
assert send(support, "GET", path)["saved"] == result["priority"]
assert a in [row["id"] for row in send(student, "GET", "tickets/?q=" + marker)["items"]]
assert not send(second, "GET", "tickets/?q=" + marker)["items"]
send(student, "POST", "tickets/", 400, data=payload | {"follow_up_of": a})
send(support, "POST", "tickets/", 404, data=payload | {"requester_email": "support01@example.com", "follow_up_of": a})
print("Priority persisted for a single blocked exam, requester denied, stale and replay checks passed.", flush=True)

# Expiration is effective on reads, then materialized and audited on explicit refresh.
path = f"tickets/{b}/priority/"
unreviewed = send(support, "GET", path)
expires = datetime.now(timezone.utc) + timedelta(seconds=3)
command = {"expected_revision": 1, "expected_modified": unreviewed["modified_at"]}
expiry_body = {**command, "reason": "Temporary fictional uplift",
               "override": {"band": "Urgent", "reason": "Fictional short-lived escalation",
                            "expires_at": expires.isoformat()}}
assert send(support, "PATCH", path, data=expiry_body)["priority"]["effective_band"] == "Urgent"
time.sleep(max(0, (expires-datetime.now(timezone.utc)).total_seconds()) + .1)
expired = send(support, "GET", path)
assert expired["effective"]["override"] is None
assert expired["saved"]["override"]["band"] == "Urgent"
send(support, "PATCH", path, data={**command, "expected_modified": expired["modified_at"]})
assert send(support, "GET", path)["saved"]["override"] is None
credential = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
subprocess.run([str(ROOT/".venv/m0/bench/env/bin/python"), "-c", """
import frappe, json, sys
frappe.init(site="campus.localhost")
frappe.connect()
entries = frappe.get_all("Campus Incident Audit", filters={"action":"ticket_priority"},
                        fields=["details"], order_by="creation desc", limit_page_length=50)
assert any(detail.get("ticket") == sys.argv[1] and detail.get("expired_override", {}).get("band") == "Urgent"
           for detail in (json.loads(row.details) for row in entries))
frappe.destroy()
""", b], cwd=credential.parents[2], check=True, timeout=20)
print("Standalone expiry cleared on refresh and audited in Frappe.", flush=True)

incident = send(support, "POST", "incidents/", 201, data={
    "title": marker, "description": "Related fictional exam issues.", "service": "live_exam",
    "severity": "blocked", "urgency": "active", "assignee_uuid": owner, "ticket_ids": [a], "confirmed": True})
base = f"incidents/{incident['id']}/"


def batch(action, note=""):
    preview = send(support, "GET", base + action + "/")
    body = {"expected_revision": preview["revision"], "preview_key": preview["preview_key"], "resolution_note": note}
    key = uuid4()
    result = send(support, "POST", base + action + "/", 202, data=body, key=key)
    assert send(support, "POST", base + action + "/", 202, data=body, key=key) == result
    endpoint = "batches/" + result["batch_id"] + "/"
    send(student, "GET", endpoint, 403)
    for _ in range(60):
        status = send(support, "GET", endpoint)
        assert not status["counts"]["Failed"], status
        if status["state"] == "Completed":
            return status
        time.sleep(0.5)
    raise AssertionError(status)


assert batch("start")["counts"]["Succeeded"] == 1
active = send(support, "GET", base)
send(support, "POST", base + "members/", data={"expected_revision": active["revision"], "confirmed": True,
     "ticket_ids": [b], "action": "link"})
assert send(student, "GET", f"tickets/{b}/")["status"] == "In Progress"
assert batch("resolve", "Verified fictional restoration.")["counts"]["Succeeded"] == 2
assert send(support, "GET", base)["state"] == "Resolved"
resolved_incident = send(support, "GET", base)["priority"]
assert resolved_incident["age_floor"] is None and resolved_incident["critical_floor"] is None, resolved_incident
resolved_ticket_priority = send(support, "GET", f"tickets/{a}/priority/")["saved"]
assert resolved_ticket_priority["age_floor"] is None and resolved_ticket_priority["critical_floor"] is None, resolved_ticket_priority
history = send(student, "GET", f"tickets/{a}/history/")
assert [event["status"] for event in history["items"]] == ["Open", "In Progress", "Resolved"]
child_body = payload | {"follow_up_of": a}
send(second, "POST", "tickets/", 404, data=child_body | {"requester_email": "student02@example.com"})
send(support, "POST", "tickets/", 404, data=child_body | {"requester_email": "support01@example.com"})
subprocess.run([str(ROOT/".venv/m0/bench/env/bin/python"), "-c", """
import frappe, sys
from uuid import uuid4
from campus_ops.tickets import create_ticket, DIGEST, OWNER, SUBMISSION
frappe.init(site="campus.localhost")
frappe.connect()
frappe.set_user("campus-api@example.com")
parent, foreign_owner = sys.argv[1:]
result = create_ticket({
    "subject": "Direct cross-owner follow-up", "description": "Must be denied by Frappe.",
    "ticket_type": "Academic Systems", "raised_by": "support01@example.com", "status": "Open",
    OWNER: foreign_owner, SUBMISSION: f"{foreign_owner}:{uuid4()}", DIGEST: "0" * 64,
    "custom_campus_follow_up_of": parent,
})
assert result == {"error": "NOT_FOUND"}, result
frappe.db.rollback()
frappe.destroy()
""", a, owner], cwd=credential.parents[2], check=True, timeout=20)
key = uuid4()
child = send(student, "POST", "tickets/", 201, data=child_body, key=key)["id"]
assert send(student, "POST", "tickets/", data=child_body, key=key)["id"] == child
assert send(student, "GET", f"tickets/{child}/")["follow_up_of"] == a
assert send(student, "GET", f"tickets/{a}/history/") == history
# Standalone single-ticket resolve also clears prospective Urgent/age floors (P1-05).
single = create()
single_meta = send(support, "GET", f"tickets/{single}/priority/")
send(support, "PATCH", f"tickets/{single}/priority/", data={
    "expected_revision": 1, "expected_modified": single_meta["modified_at"],
    "severity": "blocked", "service": "live_exam", "urgency": "active",
    "reason": "Standalone blocked fictional exam.",
})
send(support, "PATCH", f"tickets/{single}/status/", data={"status": "In Progress", "expected_revision": 1})
send(support, "PATCH", f"tickets/{single}/status/", data={
    "status": "Resolved", "expected_revision": 2, "resolution_note": "Restored standalone exam access.",
})
single_final = send(support, "GET", f"tickets/{single}/priority/")["saved"]
assert single_final["age_floor"] is None and single_final["critical_floor"] is None, single_final
print("Worker start, late join, two-item resolution, replay, three-event histories, private follow-up and standalone floor clearing passed.")
