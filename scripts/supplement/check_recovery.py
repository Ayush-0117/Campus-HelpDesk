"""Interrupt a disposable site's worker after one real item commit, then resume through Django."""
import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

from live_http import ROOT, login, send

credentials = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
assert credentials.parents[4].name in {"runtime-m3-verify", "runtime-fix-verify"}, "Use a disposable site for recovery."


def bench(script, *args, expected=0):
    code = 'import frappe, sys, os\nfrappe.init(site="campus.localhost")\nfrappe.connect()\n' + script
    proc = subprocess.run([str(ROOT/".venv/m0/bench/env/bin/python"), "-c", code, *args],
                          cwd=credentials.parents[2], timeout=60)
    assert proc.returncode == expected, proc.returncode


student, support = login("student01"), login("support01")
ids = []
for i in range(3):
    data = {"title":"Fictional recovery check "+uuid4().hex[:8], "description":"The lab service is offline.",
            "category":"Labs & Devices", "requester_email":"student01@example.com"}
    ids.append(send(student,"POST","tickets/",201,data=data)["id"])
owner=send(support,"GET","me/")["uuid"]
incident=send(support,"POST","incidents/",201,data={"title":"Fictional recovery","description":"Test lab.",
    "service":"shared_lab","severity":"degraded","urgency":"day","assignee_uuid":owner,"ticket_ids":ids,"confirmed":True})
path="incidents/"+incident["id"]+"/"


def start(action, note=""):
    preview=send(support,"GET",path+action+"/")
    return send(support,"POST",path+action+"/",202,data={"expected_revision":preview["revision"],
                "preview_key":preview["preview_key"], "resolution_note":note})["batch_id"]


def wait(batch):
    for _ in range(100):
        result=send(support,"GET",f"batches/{batch}/")
        if result["state"]=="Completed":
            assert result["counts"]["Succeeded"]==3
            return
        time.sleep(.3)
    raise AssertionError(result)


wait(start("start"))
# Occupy the disposable site's sole queue consumer so it cannot race the interrupted child.
bench("""import time
from rq import Queue
from frappe.utils.background_jobs import get_queue
job = get_queue("short").enqueue(time.sleep, 14)
for _ in range(100):
    if job.is_started:
        break
    time.sleep(.1)
else:
    raise AssertionError("Disposable worker did not start the controlled wait.")
""")
batch=start("resolve","Fictional lab restored.")
bench('''from campus_ops.batches import process
commit = frappe.db.commit
def stop_after_commit():
    commit()
    os._exit(73)
frappe.db.commit = stop_after_commit
process(sys.argv[1])
''',batch,expected=73)
partial=send(support,"GET",f"batches/{batch}/")
assert partial["counts"]=={"Pending":2,"Succeeded":1,"Failed":0}, partial
revision=send(support,"GET",path)["revision"]
send(support,"POST",path+"members/",409,data={"action":"unlink","ticket_ids":[ids[-1]],"reason":"Test freeze",
                                             "confirmed":True,"expected_revision":revision})
send(support,"POST",f"batches/{batch}/retry/",data={})
wait(batch)
send(support,"POST",f"batches/{batch}/retry/",data={})
for ticket in ids:
    events=send(student,"GET",f"tickets/{ticket}/history/")["items"]
    assert [e["status"] for e in events]==["Open","In Progress","Resolved"]
print("After worker-process exit: 1 succeeded, 2 pending; membership frozen; reconciled 3/3 with exactly one event each.")
