"""Fictional follow-up, standalone priority and batch integration checks."""
import time
from uuid import uuid4

from live_http import login, send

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
print("Priority persisted for a single blocked exam, requester denied, stale and replay checks passed.", flush=True)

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
history = send(student, "GET", f"tickets/{a}/history/")
assert [event["status"] for event in history["items"]] == ["Open", "In Progress", "Resolved"]
child_body = payload | {"follow_up_of": a}
send(second, "POST", "tickets/", 404, data=child_body | {"requester_email": "student02@example.com"})
key = uuid4()
child = send(student, "POST", "tickets/", 201, data=child_body, key=key)["id"]
assert send(student, "POST", "tickets/", data=child_body, key=key)["id"] == child
assert send(student, "GET", f"tickets/{child}/")["follow_up_of"] == a
assert send(student, "GET", f"tickets/{a}/history/") == history
print("Worker start, late join, two-item resolution, replay, three-event histories and private follow-up passed.")
