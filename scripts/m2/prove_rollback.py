"""Use the Frappe WSGI handler on a disposable site to fail an actual event insert."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

import frappe
from frappe.app import application
from werkzeug.test import Client

from campus_ops import tickets


ticket_id, actor, operation, credentials_path = sys.argv[1:]
credentials = dict(line.split("=", 1) for line in Path(credentials_path).read_text().splitlines())
headers = {"Authorization": f"token {credentials['FRAPPE_API_KEY']}:{credentials['FRAPPE_API_SECRET']}"}
seen = []


def fail_event(*args, **kwargs):
    status, revision = frappe.db.get_value(tickets.TICKET, ticket_id, ["status", tickets.REVISION])
    assert (status, revision) == ("Resolved", 3)
    seen.append(True)
    # Exercise a real failed DocType insert after the ticket was saved.
    frappe.get_doc(doctype=tickets.EVENT, ticket=ticket_id).insert(ignore_permissions=True)


client = Client(application)
with patch.object(tickets, "append_event", side_effect=fail_event):
    response = client.post(
        "/api/method/campus_ops.tickets.transition", base_url="http://campus.localhost",
        headers=headers, data=json.dumps({
            "ticket_id": ticket_id, "actor_uuid": actor, "operation_id": operation,
            "status": "Resolved", "expected_revision": 2, "resolution_note": "Restored fictional access.",
        }), content_type="application/json",
    )
assert seen == [True] and response.status_code >= 400, response.status_code
assert response.get_json()["exc_type"] == "MandatoryError"
print("Frappe event insertion failed after the transaction had written Resolved at revision 3.")
