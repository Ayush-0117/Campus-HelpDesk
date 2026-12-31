"""Verify T03–T05 through the real Django API on a disposable M2 site."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from threading import Barrier
import time
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

import requests


ORIGIN = os.environ.get("CAMPUS_TEST_ORIGIN", "http://127.0.0.1:8080").rstrip("/")
CREDENTIALS = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
VERIFY_OUTAGE = os.environ.get("CAMPUS_VERIFY_OUTAGE") == "1"
if VERIFY_OUTAGE:
    assert CREDENTIALS.parents[4].name in {"runtime-m2-verify", "runtime-fix-verify"}, "Use a disposable M2 runtime."
PASSWORDS = json.loads(Path(os.environ["CAMPUS_DEMO_CREDENTIAL_FILE"]).read_text())
PROJECT = Path(__file__).resolve().parents[2]


def send(session, method, path, expected, **kwargs):
    response = session.request(method, ORIGIN + path, allow_redirects=False, timeout=20, **kwargs)
    assert response.status_code == expected, (method, path, expected, response.status_code, response.text[:250])
    if response.headers.get("Content-Type", "").startswith("application/json"):
        return response.json()
    return response


def login(name):
    session = requests.Session()
    session.trust_env = False
    send(session, "GET", "/accounts/login/", 200)
    send(session, "POST", "/accounts/login/", 302, data={
        "username": f"{name}@example.com", "password": PASSWORDS[name],
        "csrfmiddlewaretoken": session.cookies["csrftoken"],
    }, headers={"Origin": ORIGIN})
    return session


def operation_headers(session, key, csrf=True):
    headers = {"Origin": ORIGIN, "Idempotency-Key": str(key)}
    if csrf:
        headers["X-CSRFToken"] = session.cookies["csrftoken"]
    return headers


def report(student, label):
    return send(student, "POST", "/api/tickets/", 201, headers=operation_headers(student, uuid4()), json={
        "title": f"M2 {label} {uuid4().hex[:8]}", "description": "Fictional examination portal issue.",
        "category": "Academic Systems", "requester_email": "student01@example.com",
    })["id"]


def change(session, path, target, revision, expected, *, key=None, note="", csrf=True):
    return send(session, "PATCH", path + "status/", expected, headers=operation_headers(session, key or uuid4(), csrf),
                json={"status": target, "expected_revision": revision, "resolution_note": note})


def snapshot(session, path):
    ticket = send(session, "GET", path, 200)
    history = send(session, "GET", path + "history/", 200)
    assert history["consistent"]
    assert all("actor_uuid" not in entry and "operation_id" not in entry for entry in history["items"])
    return ticket["status"], ticket["revision"], history["items"]


student, second, support = [login(name) for name in ("student01", "student02", "support01")]
ticket_id = report(student, "rollback")
path = f"/api/tickets/{ticket_id}/"
initial = snapshot(student, path)
assert initial[:2] == ("Open", 1) and len(initial[2]) == 1
assert initial[2][0]["from_status"] is None and initial[2][0]["status"] == "Open"
assert initial[2][0]["occurred_at"]
send(second, "GET", path + "history/", 404)
change(student, path, "In Progress", 1, 403)
change(support, path, "In Progress", 1, 403, csrf=False)
assert change(support, path, "Resolved", 1, 409, note="A skipped step.")["error"]["code"] == "INVALID_TRANSITION"
assert snapshot(student, path) == initial

start_key = uuid4()
started = change(support, path, "In Progress", 1, 200, key=start_key)
in_progress = snapshot(student, path)
assert in_progress[:2] == ("In Progress", 2) and in_progress[2][-1] == started["event"]
change(support, path, "Resolved", 2, 400, note="   ")
assert change(support, path, "Open", 2, 409)["error"]["code"] == "INVALID_TRANSITION"
assert change(support, path, "In Progress", 2, 409)["error"]["code"] == "INVALID_TRANSITION"
assert snapshot(student, path) == in_progress

resolve_key = uuid4()
actor = send(support, "GET", "/api/me/", 200)["uuid"]
bench = PROJECT / ".venv/m0/bench/env/bin/python"
subprocess.run([str(bench), str(PROJECT / "scripts/m2/prove_rollback.py"),
                ticket_id, actor, str(resolve_key), str(CREDENTIALS)],
               cwd=CREDENTIALS.parents[2], check=True, timeout=30, env=os.environ | {
                   "PYTHONPATH": str(PROJECT / "frappe_extension"),
               })
assert snapshot(student, path) == in_progress
resolution = "Restored fictional access for <Lab 2> & checked sign-in."
resolved = change(support, path, "Resolved", 2, 200, key=resolve_key, note=f"  {resolution}  ")
history = snapshot(student, path)
assert history[:2] == ("Resolved", 3)
assert [event["status"] for event in history[2]] == ["Open", "In Progress", "Resolved"]
assert history[2][-1]["resolution_note"] == resolution
assert all(event["occurred_at"] for event in history[2])
assert change(support, path, "In Progress", 1, 200, key=start_key) == started
assert change(support, path, "Resolved", 2, 200, key=resolve_key, note=resolution) == resolved
assert change(support, path, "Resolved", 2, 409, key=resolve_key, note="Different note.")["error"]["code"] == "IDEMPOTENCY_CONFLICT"
assert change(support, path, "Resolved", 3, 409, note="Repetition.")["error"]["code"] == "INVALID_TRANSITION"
assert snapshot(student, path) == history
print("T03 and T04: invalid, reversed and repeated transitions rejected; atomic rollback and original-result replay passed.")

race_path = f"/api/tickets/{report(student, 'race')}/"
gate = Barrier(2)


def race():
    with requests.Session() as session:
        session.trust_env = False
        session.cookies.update(support.cookies)
        gate.wait(timeout=10)
        response = session.patch(ORIGIN + race_path + "status/", timeout=20,
                                 headers=operation_headers(session, uuid4()),
                                 json={"status": "In Progress", "expected_revision": 1})
        return response.status_code, response.json()


with ThreadPoolExecutor(max_workers=2) as pool:
    results = [pool.submit(race) for _ in range(2)]
    winner, loser = sorted((job.result() for job in results), key=lambda result: result[0])
assert winner[0] == 200 and loser[0] == 409 and loser[1]["error"]["code"] == "STALE_REVISION", (winner, loser)
assert len(snapshot(student, race_path)[2]) == 2
print("T04: two concurrent updates at revision 1 yielded one event and one stale response.")

lost_path = f"/api/tickets/{report(student, 'lost response')}/"
lost_key = uuid4()
headers = operation_headers(support, lost_key)
headers.update({"Content-Type": "application/json",
                "Cookie": "; ".join(f"{key}={value}" for key, value in support.cookies.items())})
parsed_origin = urlsplit(ORIGIN)
conn_cls = HTTPSConnection if parsed_origin.scheme == "https" else HTTPConnection
origin_host = parsed_origin.hostname or "127.0.0.1"
origin_port = parsed_origin.port or (443 if parsed_origin.scheme == "https" else 80)
with closing(conn_cls(origin_host, origin_port, timeout=5)) as upstream:
    upstream.request("PATCH", lost_path + "status/",
                     body=json.dumps({"status": "In Progress", "expected_revision": 1}), headers=headers)
    # Deliberately discard the browser-facing response.
for _ in range(20):
    if snapshot(student, lost_path)[:2] == ("In Progress", 2):
        break
    time.sleep(0.2)
else:
    raise AssertionError("The original request did not commit.")
assert change(support, lost_path, "In Progress", 1, 200, key=lost_key)["revision"] == 2
assert len(snapshot(student, lost_path)[2]) == 2
print("T05: discarded the first response and recovered the committed result without another event.")

# Use Django's actual request stack and live Frappe while dropping only the
# adapter's response after the real upstream write has committed.
sys.path.insert(0, str(PROJECT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()
from django.test import Client
from core.errors import FrappeTimeout
from core.frappe_client import FrappeClient

recovery_path = f"/api/tickets/{report(student, 'upstream response lost')}/"
change(support, recovery_path, "In Progress", 1, 200)
django_client = Client(enforce_csrf_checks=True, HTTP_HOST=urlsplit(ORIGIN).netloc)
for name, value in support.cookies.items():
    django_client.cookies[name] = value
write = FrappeClient.transition_ticket


def drop_upstream_response(client, command):
    assert write(client, command)["status"] == "Resolved"
    raise FrappeTimeout()


with patch.object(FrappeClient, "transition_ticket", drop_upstream_response):
    outcome = django_client.patch(recovery_path + "status/", {
        "status": "Resolved", "expected_revision": 2, "resolution_note": "Recovered note.",
    }, content_type="application/json", headers=operation_headers(support, uuid4()))
assert outcome.status_code == 200, outcome.status_code
assert outcome.json()["event"]["resolution_note"] == "Recovered note."
assert len(snapshot(student, recovery_path)[2]) == 3
print("Verified automatic recovery after discarding the live upstream write's response inside Django.")

token_parts = dict(line.split("=", 1) for line in CREDENTIALS.read_text().splitlines())
record_url = "http://127.0.0.1:8082/api/method/campus_ops.tickets.transition_result"
with requests.Session() as upstream:
    upstream.trust_env = False
    upstream.headers.update({
        "Host": "campus.localhost",
        "Authorization": f"token {token_parts['FRAPPE_API_KEY']}:{token_parts['FRAPPE_API_SECRET']}",
    })
    response = upstream.post(record_url, timeout=8, json={
        "ticket_id": ticket_id, "actor_uuid": actor, "operation_id": str(resolve_key),
        "status": "Resolved", "expected_revision": 2, "resolution_note": resolution,
    })
    assert response.status_code == 200, response.status_code
    assert response.json()["message"]["event"]["resolution_note"] == resolution
    assert response.json()["message"]["revision"] == 3

    drift_id = report(student, "external status mismatch")
    response = upstream.put(f"http://127.0.0.1:8082/api/resource/HD%20Ticket/{drift_id}", timeout=8,
                            json={"status": "In Progress", "status_category": "Open"})
    assert response.status_code == 200, response.status_code
drift_path = f"/api/tickets/{drift_id}/"
assert change(support, drift_path, "Resolved", 1, 409, note=resolution)["error"]["code"] == "HISTORY_MISMATCH"
drift_history = send(student, "GET", drift_path + "history/", 200)
assert drift_history["consistent"] is False and len(drift_history["items"]) == 1
print("Verified authoritative replay lookup and blocked updates when a native edit made status and history disagree.")

gap_id = report(student, "history gap")
gap_path = f"/api/tickets/{gap_id}/"
change(support, gap_path, "In Progress", 1, 200)
subprocess.run([str(bench), "-c", """
import sys
import frappe
frappe.init(site="campus.localhost")
frappe.connect()
try:
    event = frappe.db.get_value("Campus Ticket Event", {"ticket": sys.argv[1], "sequence": 1})
    assert event
    # Simulate an altered older event on a newly created disposable ticket.
    frappe.db.set_value("Campus Ticket Event", event, "to_status", "Resolved")
    frappe.db.commit()
finally:
    frappe.destroy()
""", gap_id], cwd=CREDENTIALS.parents[2], timeout=20, check=True,
               env=os.environ | {"PYTHONPATH": str(PROJECT / "frappe_extension")})
gap_history = send(student, "GET", gap_path + "history/", 200)
assert gap_history["consistent"] is False and gap_history["items"][-1]["status"] == "In Progress"
assert change(support, gap_path, "Resolved", 2, 409, note=resolution)["error"]["code"] == "HISTORY_MISMATCH"
assert send(student, "GET", gap_path + "history/", 200) == gap_history
print("Verified an altered earlier event blocks status writes even when the latest event still matches.")

if VERIFY_OUTAGE:
    os.kill(int(os.environ["CAMPUS_FRAPPE_WEB_PID"]), signal.SIGTERM)
    for _ in range(40):
        try:
            with closing(HTTPConnection("127.0.0.1", 8082, timeout=1)) as upstream:
                upstream.connect()
        except OSError:
            break
        time.sleep(0.25)
    else:
        raise AssertionError("Frappe did not stop.")
    start = time.monotonic()
    failure = send(student, "GET", "/api/tickets/", 503)
    assert time.monotonic() - start < 9
    assert failure["error"]["code"] == "FRAPPE_UNAVAILABLE" and "items" not in failure
    print("T05: the live Django endpoint returned a bounded 503 with no ticket data after Frappe stopped.")
