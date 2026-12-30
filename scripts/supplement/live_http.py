import json
import os
from pathlib import Path
from uuid import uuid4

import requests

ORIGIN = os.environ.get("CAMPUS_TEST_ORIGIN", "http://127.0.0.1:8080").rstrip("/")
ROOT = Path(__file__).resolve().parents[2]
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
    path = "/admin/login/" if user == "admin01" else "/accounts/login/"
    client.get(ORIGIN + path, timeout=8).raise_for_status()
    response = client.post(ORIGIN + path, timeout=8, allow_redirects=False, data={
        "username": f"{user}@example.com", "password": PASSWORDS[user],
        "csrfmiddlewaretoken": client.cookies["csrftoken"],
    }, headers={"Origin": ORIGIN})
    assert response.status_code == 302
    return client
