"""Optional repeatable 300-reporter fixture. Use only on the disposable verification site."""
from pathlib import Path
import os
import sys
import subprocess
import time
from uuid import NAMESPACE_URL, uuid5

from live_http import ROOT, login, send

credentials = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
assert credentials.parents[4].name in {"runtime-m3-verify", "runtime-fix-verify"}
sys.path.insert(0, str(ROOT/"backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.contrib.auth.models import Group
from django.test import Client
from accounts.models import User


interrupt = sys.argv[1:] == ["--interrupt"]
assert not sys.argv[1:] or interrupt
fresh_run = os.environ.get("CAMPUS_SCALE_RUN", "")
assert not fresh_run or (fresh_run.isascii() and fresh_run.isalnum() and len(fresh_run) <= 24)


def key(label):
    scenario = "interruption/" if interrupt and "@" not in label.removeprefix("ticket-") else ""
    if interrupt and label.startswith("ticket-"):
        scenario = "interruption/"
    if fresh_run and (label.startswith("ticket-") or "@" not in label):
        scenario += f"{fresh_run}/"
    return str(uuid5(NAMESPACE_URL, "campus-helpdesk-scale-fixture/"+scenario+label))


def bench(code, *args, expected=0):
    init = 'import frappe,sys,os,time\nfrappe.init(site="campus.localhost")\nfrappe.connect()\n'
    proc = subprocess.run([str(ROOT/".venv/m0/bench/env/bin/python"), "-c", init+code, *args],
                          cwd=credentials.parents[2], timeout=150)
    assert proc.returncode == expected, proc.returncode



start=time.monotonic()
ids=[]
group=Group.objects.get(name="Student")
for index in range(300):
    email=f"scale{index:03d}@example.com"
    user, created=User.objects.get_or_create(email=email, defaults={"uuid":key(email), "first_name":"Fictional reporter"})
    assert str(user.uuid)==key(email) and user.is_active and not user.is_staff
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
        user.groups.add(group)
    requester=Client(HTTP_HOST="localhost")
    requester.force_login(user)
    payload={"title":f"Fictional laboratory outage {index:03d}", "description":"Shared laboratory service returns LAB-503.",
             "category":"Labs & Devices","subcategory":"Lab workstation","requester_email":email}
    res=requester.post("/api/tickets/",data=payload,content_type="application/json",HTTP_IDEMPOTENCY_KEY=key("ticket-"+email))
    assert res.status_code in (200,201), (res.status_code,index)
    ids.append(res.json()["id"])
    if len(ids)%50==0:
        print(f"{len(ids)} independent reports confirmed",flush=True)
assert len(set(ids))==300
support=login("support01")
owner=send(support,"GET","me/")["uuid"]
create={"title":"Fictional 300-reporter laboratory outage","description":"Confirmed fictional service outage.",
        "assignee_uuid":owner,"service":"shared_lab","severity":"outage","urgency":"day","ticket_ids":[ids[0]],"confirmed":True}
def mutate(path, data, op, statuses):
    response=support.post("http://127.0.0.1:8080/api/"+path,json=data,timeout=60,
                          headers={"Origin":"http://127.0.0.1:8080","X-CSRFToken":support.cookies["csrftoken"],
                                   "Idempotency-Key":key(op)})
    assert response.status_code in statuses,(path,response.status_code,response.text[:200])
    return response.json()
incident=mutate("incidents/",create,"incident",(200,201))
path="incidents/"+incident["id"]+"/"
revision=1
for start_index in range(1,300,15):
    selection=ids[start_index:start_index+15]
    result=mutate(path+"members/",{"action":"link","expected_revision":revision,"confirmed":True,"ticket_ids":selection},
                  f"membership-{start_index}",(200,))
    revision=result["revision"]
detail=send(support,"GET",path)
assert len(detail["tickets"])==300 and detail["saved_priority"]["reporter_count"]==300
matches=send(support,"GET","support/queue/?q=Fictional%20300-reporter%20laboratory")["items"]
if detail["state"]!="Resolved":
    assert any(str(m["id"])==incident["id"] and m["tickets"]==300 and m["reporters"]==300 for m in matches)
for action in ("start","resolve"):
    state="Open" if action=="start" else "In Progress"
    current=send(support,"GET",path)
    batch=current.get("active_batch")
    if not batch and current["state"]!=state:
        continue
    if not batch:
        if interrupt and action == "resolve":
            # Let the idle RQ consumer observe suspension before a batch is queued.
            bench("""from frappe.utils.background_jobs import get_queue, get_redis_conn
from rq.suspension import suspend
job = get_queue("short").enqueue(time.sleep, 3)
while not job.is_started:
    time.sleep(.05)
suspend(get_redis_conn(), ttl=150)
while not job.is_finished:
    time.sleep(.1)
""")
        preview=send(support,"GET",path+action+"/")
        assert len(preview["eligible"])==300
        begin_time = time.monotonic()
        batch=mutate(path+action+"/",{"expected_revision":preview["revision"],"preview_key":preview["preview_key"],
                     "resolution_note":"Fictional laboratory access restored." if action=="resolve" else ""},
                     "batch-"+action,(202,))["batch_id"]
        print(f"{action} created the 300-item batch in {time.monotonic() - begin_time:.2f}s.", flush=True)
    if interrupt and action == "resolve":
        try:
            bench("""from campus_ops import batches
batches.enqueue_after_commit = lambda batch_id: None
batch_id = sys.argv[1]
commit = frappe.db.commit
def stop_at_checkpoint():
    commit()
    if frappe.db.count("Campus Batch Item", {"batch":batch_id,"outcome":"Succeeded"}) == 185:
        os._exit(73)
frappe.db.commit = stop_at_checkpoint
while True:
    batches.process(batch_id)
""", batch, expected=73)
            partial=send(support,"GET",f"batches/{batch}/")["counts"]
            assert partial == {"Pending":115,"Failed":0,"Succeeded":185}, partial
            print("Independent read after worker exit: 185 committed, 115 pending.",flush=True)
            send(support,"POST",f"batches/{batch}/retry/",data={})
        finally:
            bench("from frappe.utils.background_jobs import get_redis_conn\nfrom rq.suspension import resume\nresume(get_redis_conn())")
    for _ in range(900):
        status=send(support,"GET",f"batches/{batch}/")
        if status["state"]=="Completed":
            assert status["counts"]["Succeeded"]==300
            break
        assert not status["failures"],status["failures"][:1]
        time.sleep(1)
    else:
        raise AssertionError(status)
    print(action,"completed for 300 reports",flush=True)
assert send(support,"GET",path)["state"]=="Resolved"
print(f"300 distinct identities and tickets, one incident, completed in {time.monotonic()-start:.1f}s.",flush=True)

bench("""from campus_ops.incidents import read_members
for row in read_members(sys.argv[1]):
    statuses = frappe.get_all("Campus Ticket Event", filters={"ticket":row.name}, pluck="to_status", order_by="sequence")
    assert statuses == ["Open","In Progress","Resolved"]
print("Verified three ordered native events for each of 300 private tickets.")
""", incident["id"])
