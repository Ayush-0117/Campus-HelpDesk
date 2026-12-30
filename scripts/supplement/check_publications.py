"""Verify scoped publications through the real same-origin API."""
from datetime import datetime, timedelta, timezone
import time
from uuid import uuid4

from live_http import send, login

support, reader, staff = (login(x) for x in ("support01", "student01", "staff01"))
base = "support/publications/"
send(reader, "GET", base, 403)
values = {"kind":"Notice", "headline":"Fictional maintenance " + uuid4().hex[:8],
          "body":"Library sign-in is undergoing maintenance.", "audience":"Students", "pinned":True}
send(support, "POST", base, 400, data={"values": values | {"report_fields": {
    "resolution_actions": "Should be rejected.", "preventive_steps": "Should be rejected.",
}}, "action": "save", "expected_revision": 0})
draft = send(support, "POST", base, 201, data={"values":values, "action":"save","expected_revision":0})
path = base + draft["id"] + "/"
public = "publications/" + draft["id"] + "/"
send(reader, "GET", public, 404)
send(reader, "PATCH", path, 403, data={})
assert send(support, "GET", path)["state"] == "Draft"
publish = {"action":"publish", "expected_revision":1, "values":values, "confirmed":True}
send(support, "PATCH", path, 400, data=publish | {"confirmed":False})
send(support, "PATCH", path, data=publish)
notice_read = send(reader, "GET", public)
assert notice_read["body"] == values["body"] and "report_fields" not in notice_read
send(staff, "GET", public, 404)
send(support, "PATCH", path, 409, data=publish)
send(support, "PATCH", path, data=publish | {"expected_revision":2, "values":values | {"audience":"Department","department":"Arts"}})
send(reader, "GET", public, 404)
assert send(staff, "GET", public)["headline"] == values["headline"]
expiry = (datetime.now(timezone.utc)+timedelta(seconds=2)).isoformat()
send(support, "PATCH", path, data=publish | {"expected_revision":3, "values":values | {"expires_at":expiry}})
time.sleep(2.1)
send(reader, "GET", public, 404)
send(support, "PATCH", path, data={"action":"archive","expected_revision":4,"confirmed":True})
send(reader, "GET", public, 404)
assert send(support, "GET", path)["state"] == "Archived"
assert send(support, "PATCH", path, 409, data={
    "action": "archive", "expected_revision": 5, "confirmed": True,
})["error"]["code"] == "INVALID_STATE"
print("Draft, explicit publish, correction, stale revision, department, expiry and archive passed.",flush=True)

report = {**values,"kind":"Report","report_fields":{"resolution_actions":"Repaired the fictional service.",
          "preventive_steps":"Contact campus support if the issue returns."}}
active = send(support,"GET","incidents/?state=Open")["items"]
resolved = send(support,"GET","incidents/?state=Resolved")["items"]
assert active and resolved, "Run M3 and supplemental workflow checks first."
send(support,"POST",base,409,data={"action":"save","values":report|{"incident":active[0]["id"]},"expected_revision":0})
report["incident"]=resolved[0]["id"]
draft=send(support,"POST",base,201,data={"action":"save","values":report,"expected_revision":0})
send(support,"PATCH",base+draft["id"]+"/",data={"action":"publish","values":report,"expected_revision":1,"confirmed":True})
item=send(reader,"GET","publications/"+draft["id"]+"/?kind=Report")
assert item["report_fields"]["unique_reporters"] >= 1
assert not (set(item) & {"incident","department","author_uuid","actor_uuid","ticket","assignee_uuid","resolution_note"})
print("Unresolved report refused. Reviewed resolved report exposes allowlisted fields and unique reporter count.")
