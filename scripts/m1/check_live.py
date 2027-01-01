"""M1 acceptance checks using real HTTP endpoints on a disposable local stack."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from threading import Barrier
from uuid import uuid4

import requests
from PIL import Image


ORIGIN = os.environ.get("CAMPUS_TEST_ORIGIN", "http://127.0.0.1:8080").rstrip("/")
TICKETS = "/api/tickets/"
PASSWORDS = json.loads(Path(os.environ["CAMPUS_DEMO_CREDENTIAL_FILE"]).read_text())


def new_session():
    session = requests.Session()
    session.trust_env = False
    return session


def send(session, method, path, expected, **kwargs):
    response = session.request(method, ORIGIN + path, timeout=24, allow_redirects=False, **kwargs)
    assert response.status_code == expected, (method, path, expected, response.status_code)
    if response.headers.get("Content-Type", "").startswith("application/json"):
        body = response.json()
        if path.startswith(("/api/", "/admin/api/")) and expected >= 400:
            assert body["request_id"] == response.headers["X-Request-ID"]
            assert body["error"]["code"] and body["error"]["message"]
        return body
    return response


def login(name):
    session = new_session()
    path = "/admin/login/" if name == "admin01" else "/accounts/login/"
    send(session, "GET", path, 200)
    token = session.cookies["csrftoken"]
    send(session, "POST", path, 302, headers={"Origin": ORIGIN}, data={
        "username": f"{name}@example.com", "password": PASSWORDS[name], "csrfmiddlewaretoken": token,
    })
    identity_path = "/admin/api/me/" if name == "admin01" else "/api/me/"
    identity = send(session, "GET", identity_path, 200)
    assert identity["email"] == f"{name}@example.com"
    return session, identity


def create(session, payload, key, status=201, csrf=True):
    headers = {"Origin": ORIGIN}
    if key is not None:
        headers["Idempotency-Key"] = str(key)
    if csrf:
        headers["X-CSRFToken"] = session.cookies["csrftoken"]
    return send(session, "POST", TICKETS, status, json=payload, headers=headers)


with new_session() as guest:
    send(guest, "GET", TICKETS, 403)
    send(guest, "GET", "/accounts/login/", 200)
    send(guest, "POST", "/accounts/login/", 403, data={
        "username": "student01@example.com", "password": PASSWORDS["student01"],
    })

student, owner = login("student01")
second, peer = login("student02")
staff, staff_identity = login("staff01")
support, support_identity = login("support01")
admin, admin_identity = login("admin01")
assert owner["uuid"] != peer["uuid"]
assert staff_identity["groups"] == ["Staff"] and not staff_identity["capabilities"]["admin"]
assert support_identity["capabilities"] == {"read_all_tickets": True, "admin": False}
assert admin_identity["capabilities"] == {"read_all_tickets": True, "admin": True}
send(support, "GET", "/admin/", 302)
send(admin, "GET", "/admin/accounts/user/", 200)

send(support, "GET", "/admin/api/support/tickets/", 403)
send(admin, "GET", "/api/me/", 403)
send(student, "GET", "/api/unknown/", 404)
send(student, "POST", TICKETS, 413, data=b" " * (128 * 1024 + 1),
     headers={"Content-Type": "application/json", "Origin": ORIGIN, "X-CSRFToken": student.cookies["csrftoken"]})

marker = uuid4().hex[:10]
payload = {
    "title": f"Exam portal issue {marker}", "description": "Sign-in fails.\nDisplayed: <unavailable> & retry.",
    "category": "Academic Systems", "subcategory": "Examination portal",
    "requester_email": owner["email"],
}
recovery_key = uuid4()
recovery_header = {"Idempotency-Key": str(recovery_key)}
recovery_path = "/api/tickets/submission/"
send(student, "GET", recovery_path, 404, headers=recovery_header)
recovery_ticket = create(student, payload | {"title": f"Recoverable report {marker}"}, recovery_key)
assert send(student, "GET", recovery_path, 200, headers=recovery_header) == {"id": recovery_ticket["id"]}
send(second, "GET", recovery_path, 404, headers=recovery_header)

baseline = send(student, "GET", TICKETS + "?page_size=100", 200)
for bad in (
    {field: value for field, value in payload.items() if field != "title"},
    payload | {"title": "   "},
    payload | {"title": 123},
    payload | {"description": ""},
    payload | {"category": "Unknown"},
    payload | {"subcategory": "Wi-Fi"},
    payload | {"requester_email": "invalid-email"},
    payload | {"requester_email": peer["email"]},
    payload | {"requester_uuid": peer["uuid"]},
):
    create(student, bad, uuid4(), 400)
create(student, payload, None, 400)
create(student, payload, uuid4(), 403, csrf=False)
send(student, "POST", TICKETS, 403, json=payload, headers={
    "Origin": "http://127.0.0.1:8081", "Idempotency-Key": str(uuid4()),
    "X-CSRFToken": student.cookies["csrftoken"],
})
assert send(student, "GET", TICKETS + "?page_size=100", 200) == baseline

key = uuid4()
created = create(student, payload, key)
assert created["status"] == "Open" and created["revision"] == 1
assert create(student, payload, key, 200) == created
create(student, payload | {"title": "Different submission"}, key, 409)
ticket_path = f"{TICKETS}{created['id']}/"
detail = send(student, "GET", ticket_path, 200)
assert detail["description"] == payload["description"], detail["description"]
assert detail["title"] == payload["title"] and detail["category"] == payload["category"]
assert detail["requester_email"] == owner["email"] and detail["status"] == "Open"
assert not any(field.startswith("custom_") for field in detail)
send(second, "GET", ticket_path, 404)
send(staff, "GET", ticket_path, 404)
send(support, "GET", ticket_path, 200)
send(admin, "GET", ticket_path, 403)
send(admin, "GET", "/admin" + ticket_path, 200)
send(second, "GET", TICKETS + "?filters=unrestricted", 400)
peer_ticket = create(second, payload | {"requester_email": peer["email"]}, key)
assert peer_ticket["id"] != created["id"]
send(student, "GET", f"{TICKETS}{peer_ticket['id']}/", 404)
print("T01 passed with validated input, CSRF, live Frappe creation and private detail")

gate = Barrier(2)
race_key = uuid4()
race_payload = payload | {"title": f"Concurrent retry {marker}"}


def race_create():
    with new_session() as session:
        session.cookies.update(student.cookies)
        gate.wait(timeout=10)
        response = session.post(
            ORIGIN + TICKETS, json=race_payload, timeout=24, headers={
                "Origin": ORIGIN, "Idempotency-Key": str(race_key),
                "X-CSRFToken": session.cookies["csrftoken"],
            },
        )
        return response.status_code, response.json()


with ThreadPoolExecutor(max_workers=2) as executor:
    outcomes = [executor.submit(race_create) for _ in range(2)]
    a, b = [future.result() for future in outcomes]
assert sorted((a[0], b[0])) == [200, 201], (a[0], b[0])
assert a[1] == b[1]
print("Concurrent identical submissions produced one Frappe ticket and an identical replay")

network_ids = set()
for index in range(21):
    ticket = create(student, payload | {
        "title": f"Campus Wi-Fi {marker} {index:02}", "category": "Campus Network", "subcategory": "Wi-Fi",
    }, uuid4())
    network_ids.add(ticket["id"])
query = {"q": marker, "category": "Campus Network", "status": "Open"}
page1 = send(student, "GET", TICKETS, 200, params=query)
page2 = send(student, "GET", TICKETS, 200, params={**query, "page": 2})
assert page1["has_more"] and len(page1["items"]) == 20
assert not page2["has_more"] and len(page2["items"]) == 1
first = {ticket["id"] for ticket in page1["items"]}
later = {ticket["id"] for ticket in page2["items"]}
assert not first.intersection(later) and first.union(later) == network_ids
network_rows = page1["items"] + page2["items"]
timeline = [ticket["created_at"] for ticket in network_rows]
assert timeline == sorted(timeline, reverse=True)
assert all(row["category"] == "Campus Network" and row["status"] == "Open" for row in network_rows)
assert not send(student, "GET", TICKETS, 200, params={**query, "status": "Resolved"})["items"]
assert not send(second, "GET", TICKETS, 200, params=query)["items"]
assert send(student, "GET", TICKETS, 200, params=query) == page1
print("T02 passed with 21 new tickets, combined filters, newest-first paging, and requester isolation")

files_path = ticket_path + "files/"
def attach_image(session, key, content, expected):
    return send(session, "POST", files_path, expected, data={"upload_id": str(key)},
                files={"file": ("screenshot.png", content, "image/png")},
                headers={"Origin": ORIGIN, "X-CSRFToken": session.cookies["csrftoken"]})


def image_bytes(color):
    with BytesIO() as output:
        Image.new("RGB", (4, 4), (color, 0, 0)).save(output, format="PNG")
        return output.getvalue()


upload_id = uuid4()
attach_image(student, upload_id, b"text pretending to be an image", 400)
first_image = attach_image(student, upload_id, image_bytes(0), 201)
assert attach_image(student, upload_id, image_bytes(0), 200) == first_image
attach_image(student, upload_id, image_bytes(1), 409)
image_path = files_path + first_image["id"] + "/"
assert send(student, "GET", image_path, 200).headers["Content-Type"] == "image/png"
assert send(support, "GET", image_path, 200).headers["Content-Type"] == "image/png"
send(second, "GET", image_path, 404)
send(second, "GET", files_path, 404)
attach_image(second, uuid4(), image_bytes(0), 404)
send(second, "GET", f"{TICKETS}{peer_ticket['id']}/files/{first_image['id']}/", 404)
race_id, ready = uuid4(), Barrier(2)
def simultaneous_image(session):
    ready.wait(timeout=5)
    response = session.post(ORIGIN + files_path, timeout=24,
                            data={"upload_id": str(race_id)},
                            files={"file": ("screenshot.png", image_bytes(1), "image/png")},
                            headers={"Origin": ORIGIN, "X-CSRFToken": session.cookies["csrftoken"]})
    return response.status_code, response.json()
with ThreadPoolExecutor(max_workers=2) as pool:
    responses = list(pool.map(simultaneous_image, (student, support)))
assert sorted(status for status, _ in responses) == [200, 201], responses
assert responses[0][1] == responses[1][1]
for color in range(2, 5):
    attach_image(student, uuid4(), image_bytes(color), 201)
attach_image(student, uuid4(), image_bytes(5), 400)
assert len(send(student, "GET", files_path, 200)) == 5
print("Private images verified with replay, collision, concurrent upload, malformed-file rejection, five-file limit, and owner/support access")

# Independent server-side read from Frappe with the restricted Agent. Never used by React.
values = dict(line.split("=", 1) for line in Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).read_text().splitlines())
assert re.fullmatch(r"[A-Za-z0-9_-]+", created["id"])
with new_session() as service:
    service.headers.update({
        "Authorization": f"token {values['FRAPPE_API_KEY']}:{values['FRAPPE_API_SECRET']}",
        "Host": "campus.localhost",
    })
    frappe_resources = "http://127.0.0.1:8082/api/resource/"
    reply = service.get(f"{frappe_resources}HD%20Ticket/{created['id']}", timeout=10)
    assert reply.status_code == 200
    doc = reply.json()["data"]
    assert doc["raised_by"] == owner["email"] and doc["ticket_type"] == "Academic Systems"
    assert doc["status"] == "Open" and doc["custom_campus_requester_uuid"] == owner["uuid"]

# Inspect native communication as the disposable site's operator. The Agent
# token remains subject to Frappe's separate Communication permissions.
bench = Path(__file__).resolve().parents[2] / ".venv/m0/bench/env/bin/python"
sites = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve().parents[2]
subprocess.run([str(bench), "-c", """
import sys
import frappe

frappe.init(site="campus.localhost")
frappe.connect()
try:
    entries = frappe.get_all("Communication", filters={
        "reference_doctype": "HD Ticket", "reference_name": sys.argv[1],
        "communication_type": "Communication", "sent_or_received": "Received",
    }, pluck="creation")
    assert len(entries) == 1 and entries[0], "Expected one timestamped first communication"
finally:
    frappe.destroy()
""", created["id"]], cwd=sites, check=True, timeout=15)
print("Independent Frappe read matched the persisted ticket and its timestamped first communication")
