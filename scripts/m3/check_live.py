"""Verify M3 against Django and the disposable Frappe site."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
from uuid import uuid4

import requests


ORIGIN = os.environ.get("CAMPUS_TEST_ORIGIN", "http://127.0.0.1:8080").rstrip("/")
ROOT = Path(__file__).resolve().parents[2]
credentials = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
assert credentials.parents[4].name in {"runtime-m3-verify", "runtime-fix-verify"}, "Use a disposable M3 runtime."
PASSWORDS = json.loads(Path(os.environ["CAMPUS_DEMO_CREDENTIAL_FILE"]).read_text())


def send(client, method, path, status=200, *, data=None, key=None):
    headers = {}
    if method != "GET":
        headers = {"Origin": ORIGIN, "X-CSRFToken": client.cookies["csrftoken"],
                   "Idempotency-Key": str(key or uuid4())}
    response = client.request(method, ORIGIN + "/api/" + path, json=data, headers=headers, timeout=26)
    assert response.status_code == status, (method, path, response.status_code, response.text[:280])
    return response.json()


def login(user):
    client = requests.Session()
    client.trust_env = False
    client.get(ORIGIN + "/accounts/login/", timeout=8).raise_for_status()
    response = client.post(ORIGIN + "/accounts/login/", timeout=8, allow_redirects=False, data={
        "username": f"{user}@example.com", "password": PASSWORDS[user],
        "csrfmiddlewaretoken": client.cookies["csrftoken"],
    }, headers={"Origin": ORIGIN})
    assert response.status_code == 302
    return client


student = login("student01")
second = login("student02")
support = login("support01")
support_uuid = send(support, "GET", "me/")["uuid"]
agents = send(support, "GET", "support/agents/")
assert any(agent["id"] == support_uuid for agent in agents)
marker = uuid4().hex[:12]


def ticket(client, user, title):
    return send(client, "POST", "tickets/", 201, data={
        "title": f"{title} {marker}", "description": "Live exam portal sign-in returns HTTP 503 from Lab 2.",
        "category": "Academic Systems", "subcategory": "Examination portal", "location": "Science / Lab 2",
        "requester_email": f"{user}@example.com",
    })["id"]


a = ticket(student, "student01", "Exam portal HTTP 503")
b = ticket(student, "student01", "HTTP 503 from the exam portal")
c = ticket(second, "student02", "Live exam sign-in error 503")
d = ticket(second, "student02", "Exam portal returns HTTP 503")
match_path = f"tickets/{a}/matches/"
send(student, "GET", match_path, 403)
send(second, "GET", "incidents/", 403)
send(student, "GET", "support/review/", 403)
send(student, "GET", "support/agents/", 403)
queue = send(support, "GET", "support/review/")["items"]
assert {a, b, c, d} <= {row["id"] for row in queue}

ranking = send(support, "GET", match_path + f"?q={marker}")
assert ranking["version"] == "match-v1" and ranking["provisional"]
selected = next(row for row in ranking["items"] if row["id"] == b)
assert len(selected["components"]) == 5 and selected["score"] >= 65, selected
send(support, "POST", match_path, data={"candidate_kind": "ticket", "candidate_id": b,
                                       "reason": "Distinct fictional cause under review."})
assert b not in [row["id"] for row in send(support, "GET", match_path + f"?q={marker}")["items"]]
reverse = send(support, "GET", f"tickets/{b}/matches/?q={marker}")
assert a not in [row["id"] for row in reverse["items"]]
before_classification = send(support, "GET", f"tickets/{b}/")
classification = {
    "expected_revision": 1, "category": "Academic Systems", "subcategory": "Examination portal",
    "location": "Science / Lab 3", "reason": "The requester corrected the room.",
    "expected_modified": before_classification["modified_at"],
}
send(support, "PATCH", f"tickets/{b}/classification/", data=classification)
send(support, "PATCH", f"tickets/{b}/classification/", 409, data=classification | {"location": "Lab 8"})
assert b in [row["id"] for row in send(support, "GET", match_path + f"?q={marker}")["items"]]
print("Verified role-gated ranking, score components, manual search, rejection suppression and reclassification.")

command = {
    "title": f"Fictional exam incident {marker}", "description": f"Exam sign-in returns 503 {marker}.",
    "service": "live_exam", "severity": "blocked", "urgency": "active",
    "assignee_uuid": support_uuid, "ticket_ids": [a, b], "confirmed": True,
}
send(support, "POST", "incidents/", 400, data=command | {"confirmed": False})
send(student, "POST", "incidents/", 403, data=command)
create_key = uuid4()
created = send(support, "POST", "incidents/", 201, data=command, key=create_key)
incident_id = created["id"]
path = f"incidents/{incident_id}/"
assert send(support, "POST", "incidents/", data=command, key=create_key) == created
send(support, "POST", "incidents/", 409, data=command | {"title": "Different title"}, key=create_key)
send(second, "GET", path, 403)
details = send(support, "GET", path)
assert details["assignee_uuid"] == support_uuid and details["state"] == "Open"
assert details["priority"]["version"] == "priority-v2"
assert details["priority"]["reporter_count"] == details["saved_priority"]["reporter_count"] == 1
assert details["priority"]["effective_band"] == details["priority"]["critical_floor"] == "Urgent"
assert {item["id"] for item in details["tickets"]} == {a, b}
assert any(row["id"] == incident_id for row in send(support, "GET", "incidents/?priority=Urgent")["items"])
board = send(support, "GET", "incidents/")["items"]
bands = {None: -1, "Low": 0, "Medium": 1, "High": 2, "Urgent": 3}
order = []
for row in board:
    saved = row["saved_priority"] or {}
    score = saved.get("score")
    order.append((bands[saved.get("effective_band")], score if score is not None else -1))
assert order == sorted(order, reverse=True)
assert send(support, "GET", path)["priority"]["effective_band"] == "Urgent"
similar = send(support, "GET", f"tickets/{c}/matches/?q={marker}")
assert sum(row["kind"] == "incident" and row["id"] == incident_id for row in similar["items"]) == 1
assert not ({a, b} & {row["id"] for row in similar["items"] if row["kind"] == "ticket"})

link = {"action": "link", "ticket_ids": [c], "expected_revision": 1, "confirmed": True}
link_key = uuid4()
linked = send(support, "POST", path + "members/", data=link, key=link_key)
assert linked["revision"] == 2
assert send(support, "POST", path + "members/", data=link, key=link_key) == linked
send(support, "POST", path + "members/", 409, data=link | {"expected_revision": 2})
send(support, "POST", path + "members/", 409, data=link | {"ticket_ids": [d]})
assert send(support, "GET", path)["saved_priority"]["reporter_count"] == 2
original_history = send(second, "GET", f"tickets/{c}/history/")
send(student, "GET", f"tickets/{c}/", 404)
assert "incident" not in send(second, "GET", f"tickets/{c}/")

unlink = {"action": "unlink", "ticket_ids": [c], "expected_revision": 2, "confirmed": True}
send(support, "POST", path + "members/", 400, data=unlink)
send(support, "POST", path + "members/", data=unlink | {"reason": "A different root cause was confirmed."})
assert send(support, "GET", path)["saved_priority"]["reporter_count"] == 1
assert send(second, "GET", f"tickets/{c}/history/") == original_history
print("Verified explicit confirmation, durable replay, one row per incident, membership and unchanged private history.")

new_agent = subprocess.check_output([
    str(ROOT / ".venv/bin/python"), str(ROOT / "backend/manage.py"), "shell", "-c",
    "from accounts.models import User; from django.contrib.auth.models import Group; "
    "u, _ = User.objects.get_or_create(email='m3-agent@example.com', defaults={'first_name':'M3 Agent'}); "
    "u.groups.add(Group.objects.get(name='Support')); print(u.uuid)",
], cwd=ROOT, text=True, timeout=25).splitlines()[-1].strip()
expiry = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
updated = send(support, "PATCH", path, data={
    "expected_revision": 3, "assignee_uuid": new_agent, "reason": "Fictional lab handover.",
    "override": {"band": "Low", "reason": "Fictional manual decision.", "expires_at": expiry},
})
assert updated["revision"] == 4
record = send(support, "GET", path)
assert record["assignee_uuid"] == new_agent and record["priority"]["override"]["band"] == "Low"
assert record["priority"]["effective_band"] == "Urgent"
send(support, "PATCH", path, data={"expected_revision": 4, "severity": "degraded"})
assert send(support, "GET", path)["priority"]["effective_band"] == "Low"
send(support, "PATCH", path, data={"expected_revision": 5, "override": None})
assert send(support, "GET", path)["priority"]["override"] is None
send(support, "PATCH", path, data={"expected_revision": 6})

script = """
import json, sys, frappe
inc, a, b, c, actor, previous, current = sys.argv[1:]
frappe.init(site="campus.localhost")
frappe.connect()
try:
    link = "custom_campus_incident"
    assert frappe.db.get_value("HD Ticket", a, link) == inc
    assert frappe.db.get_value("HD Ticket", b, link) == inc
    assert not frappe.db.get_value("HD Ticket", c, link)
    decisions = frappe.get_all("Campus Review Decision", filters={"source_ticket": ["in", [a, b, c]]},
                               fields=["decision", "breakdown", "reviewer_uuid"])
    assert {decision.decision for decision in decisions} >= {"link", "unlink", "reject"}
    assert all(json.loads(decision.breakdown)["version"] == "match-v1" for decision in decisions)
    assert {decision.reviewer_uuid for decision in decisions} == {actor}
    audits = frappe.get_all("Campus Incident Audit", filters={"action": "update", "actor_uuid": actor},
                            fields=["details"])
    assert any(json.loads(row.details).get("assignment") == {"from": previous, "to": current} for row in audits)
    snapshot = json.loads(frappe.db.get_value("Campus Incident", inc, "priority_snapshot"))
    assert snapshot["version"] == "priority-v2" and len(snapshot["components"]) == 5
    assert frappe.db.get_value("Campus Incident", inc, "override_data") is None
finally:
    frappe.destroy()
"""
subprocess.run([str(ROOT / ".venv/m0/bench/env/bin/python"), "-c", script, incident_id, a, b, c,
                support_uuid, support_uuid, new_agent], cwd=credentials.parents[2], check=True,
               timeout=25, env=os.environ | {"PYTHONPATH": str(ROOT / "frappe_extension")})
print("Verified Frappe membership, reviewer UUID and score persistence, assignment audit, and priority overrides.")
