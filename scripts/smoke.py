"""M0 only. Run serially on the disposable local site, never from React."""
from http.client import HTTPConnection
import json
from pathlib import Path
import re
from urllib.parse import urlencode

SITE = "campus.localhost"
RESOURCE = "/api/resource/HD%20Ticket"
USER = "campus-api@example.com"
SAMPLE = {
    "subject": "[M0] Exam portal returns 503 in Lab 2",
    "description": "The fictional exam portal is unavailable.",
    "raised_by": "student01@example.com",
    "ticket_type": "Academic Systems",
}


def request(path, token=None, data=None):
    headers = {"Host": SITE, "Accept": "application/json"}
    if token:
        headers["Authorization"] = "token " + token
    if data:
        headers["Content-Type"] = "application/json"
    # Fixed loopback destination. Each call has a new connection and no cookies.
    conn = HTTPConnection("127.0.0.1", 8082, timeout=15)
    try:
        conn.request("POST" if data else "GET", path, json.dumps(data) if data else None, headers)
        response = conn.getresponse()
        if not token:
            if response.status not in (401, 403, 404):
                raise SystemExit(f"Guest check failed (HTTP {response.status})")
            return response.status
        if response.status not in (200, 201):
            raise SystemExit(f"Authenticated call failed (HTTP {response.status})")
        return json.load(response)
    finally:
        conn.close()


def run(token):
    identity = request("/api/method/frappe.auth.get_logged_user", token)
    if identity["message"] != USER:
        raise SystemExit("Expected the dedicated campus-api user")
    query = urlencode({"filters": json.dumps({"subject": SAMPLE["subject"]}), "limit_page_length": 2})
    rows = request(RESOURCE + "?" + query, token)["data"]
    if len(rows) > 1:
        raise SystemExit("Multiple M0 samples found, inspect the site")
    # Omit status so the first run also tests Helpdesk's creation default.
    row = rows[0] if rows else request(RESOURCE, token, SAMPLE)["data"]
    name = str(row["name"])
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise SystemExit("Unexpected ticket ID")
    path = RESOURCE + "/" + name
    saved = request(path, token)["data"]
    if str(saved["name"]) != name:
        raise SystemExit("Ticket ID mismatch")
    for field in ("subject", "description", "ticket_type", "raised_by"):
        if saved.get(field) != SAMPLE[field]:
            raise SystemExit(f"Persisted {field} mismatch")
    if saved.get("status") != "Open":
        raise SystemExit("Ticket did not persist as Open")
    guest = request(path)
    action = "reused" if rows else "created"
    print(f"{action} HD Ticket {name}, Open, subject, description, type and email matched, guest HTTP {guest}")


if __name__ == "__main__":
    try:
        config = dict(line.split("=", 1) for line in
                      (Path(__file__).resolve().parents[1] / ".env").read_text().splitlines()
                      if "=" in line and not line.startswith("#"))
        if config["FRAPPE_BASE_URL"] != "http://127.0.0.1:8082":
            raise SystemExit("Only the local M0 site is allowed")
        keys = [config[k].strip() for k in ("FRAPPE_API_KEY", "FRAPPE_API_SECRET")]
        if not all(keys):
            raise SystemExit("Configure the restricted Frappe API credentials first")
        run(":".join(keys))
    except Exception as exc:
        raise SystemExit(f"M0 failed ({type(exc).__name__}). Inspect the local site privately.") from None
