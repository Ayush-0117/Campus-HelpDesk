"""Check recovery of failed batches against a disposable Frappe site."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4

from live_http import ROOT, login, send


CREDENTIALS = Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve()
assert CREDENTIALS.parents[4].name == "runtime-fix-verify", "Use the disposable remediation runtime."


def bench(script, *args):
    setup = 'import frappe, sys\nfrappe.init(site="campus.localhost")\nfrappe.connect()\n'
    subprocess.run([str(ROOT / ".venv/m0/bench/env/bin/python"), "-c", setup + script, *args],
                   cwd=CREDENTIALS.parents[2], check=True, timeout=60)


@contextmanager
def hold_worker():
    bench("""import time
from frappe.utils.background_jobs import get_queue, get_redis_conn
from rq.suspension import suspend
job = get_queue('short').enqueue(time.sleep, 3)
for _ in range(100):
    if job.is_started:
        suspend(get_redis_conn(), ttl=90)
        break
    time.sleep(.05)
else:
    raise AssertionError('Disposable worker did not start the controlled wait.')
""")
    try:
        yield
    finally:
        bench("from frappe.utils.background_jobs import get_redis_conn\n"
              "from rq.suspension import resume\nresume(get_redis_conn())")


def fixture(student, support, size):
    marker = uuid4().hex[:10]
    ids = [send(student, "POST", "tickets/", 201, data={
        "title": f"Fictional portal recovery {marker} {index}", "description": "The training lab portal is unavailable.",
        "category": "Labs & Devices", "requester_email": "student01@example.com",
    })["id"] for index in range(size)]
    incident = send(support, "POST", "incidents/", 201, data={
        "title": f"Fictional batch recovery {marker}", "description": "Training lab incident.", "service": "shared_lab",
        "severity": "degraded", "urgency": "day", "assignee_uuid": send(support, "GET", "me/")["uuid"],
        "ticket_ids": ids, "confirmed": True,
    })["id"]
    return incident, ids


def launch(support, incident, action):
    route = f"incidents/{incident}/{action}/"
    preview = send(support, "GET", route)
    result = send(support, "POST", route, 202, data={
        "expected_revision": preview["revision"], "preview_key": preview["preview_key"],
        "resolution_note": "Fictional service restored." if action == "resolve" else "",
    })
    return result["batch_id"], result["revision"]


def wait_for(support, batch, *, state, counts):
    for _ in range(120):
        result = send(support, "GET", f"batches/{batch}/")
        if result["state"] == state and result["counts"] == counts:
            return result
        time.sleep(.25)
    raise AssertionError(result)


def edit_history(ticket, target):
    bench("""from campus_ops.tickets import EVENT
frappe.db.set_value(EVENT, {'ticket': sys.argv[1], 'sequence': 1}, 'to_status', sys.argv[2])
frappe.db.commit()
""", ticket, target)


def check_audit(support, incident, batch, action, key, reason, counts=None):
    actor = send(support, "GET", "me/")["uuid"]
    bench("""import json
from campus_ops.incidents import AUDIT, audit_id
incident, batch, action, actor, operation, reason, counts = sys.argv[1:]
record = frappe.get_doc(AUDIT, audit_id(actor, operation))
details = json.loads(record.details)
assert (record.actor_uuid, record.action) == (actor, action)
assert (details['operation_id'], details['incident'], details['batch'], details['reason']) == (operation, incident, batch, reason)
if counts:
    assert details['counts'] == json.loads(counts)
""", incident, batch, action, actor, str(key), reason, json.dumps(counts) if counts else "")


def check_audit_rollback(incident, actor):
    bench("""import json
from unittest.mock import patch
from uuid import uuid4
from campus_ops import batches, incidents
frappe.set_user('campus-api@example.com')
incident, actor = sys.argv[1:]
row = incidents.get_incident(incident)
preview = {str(member.name): [member.status, str(member.modified)] for member in incidents.read_members(incident)}
data = {'incident_id': incident, 'expected_revision': row.revision, 'preview': preview, 'note': '',
        'final_scores': {}, 'incident_priority': json.loads(row.priority_snapshot)}
operation = str(uuid4())
audit_key = incidents.audit_id(actor, operation)
set_value = frappe.db.set_value
def fail_audit(doctype, name, *args, **kwargs):
    if doctype == incidents.AUDIT:
        raise RuntimeError('controlled audit failure')
    return set_value(doctype, name, *args, **kwargs)
with patch.object(batches, 'enqueue_after_commit') as enqueue, patch.object(frappe.db, 'set_value', fail_audit):
    try:
        incidents.incident_command(actor, operation, 'controlled-audit-rollback', 'start', data)
    except RuntimeError as error:
        assert str(error) == 'controlled audit failure'
        frappe.db.rollback(save_point='campus_incident_operation')
    else:
        raise AssertionError('Expected the audit write to fail')
    enqueue.assert_not_called()
assert not frappe.db.exists(incidents.AUDIT, audit_key)
assert not frappe.db.exists(batches.BATCH, {'incident': incident})
assert not incidents.get_incident(incident).active_batch
frappe.db.rollback()
""", incident, actor)


def history(student, ticket):
    result = send(student, "GET", f"tickets/{ticket}/history/")
    assert result["consistent"]
    return result["items"]


def check_resolution_abort(student, support):
    incident, tickets = fixture(student, support, 3)
    first, second, bad = tickets
    check_audit_rollback(incident, send(support, "GET", "me/")["uuid"])
    start, _ = launch(support, incident, "start")
    wait_for(support, start, state="Completed", counts={"Pending": 0, "Succeeded": 3, "Failed": 0})
    edit_history(bad, "In Progress")
    batch, revision = launch(support, incident, "resolve")
    counts = {"Pending": 0, "Succeeded": 2, "Failed": 1}
    route = f"incidents/{incident}/batches/{batch}/"
    progress = wait_for(support, batch, state="Active", counts=counts)
    assert progress["failures"] == [{"ticket": bad, "failure_code": "HISTORY_MISMATCH", "attempts": 3}]
    assert send(support, "GET", f"incidents/{incident}/")["state"] == "Resolving"
    assert send(support, "POST", route + "retry-item/", 409, data={
        "ticket_id": bad, "expected_revision": 2, "reason": "Inspect the fictional report.",
    })["error"]["code"] == "HISTORY_MISMATCH"
    with hold_worker():
        bench("""frappe.db.set_value('Campus Batch', sys.argv[1], 'reconcile_requested_at', None)
frappe.db.commit()
""", batch)
        for _ in range(2):
            assert send(support, "POST", f"batches/{batch}/retry/", data={})["counts"] == counts
        bench("""from frappe.utils.background_jobs import get_queue
jobs = [job for job in get_queue('short').get_jobs() if job.kwargs.get('kwargs', {}).get('batch_id') == sys.argv[1]]
assert len(jobs) == 1, len(jobs)
""", batch)
        before = [history(student, ticket) for ticket in (first, second)]
        key, reason = uuid4(), "Investigate the inconsistent fictional history."
        data = {"expected_incident_revision": revision, "reason": reason}
        send(student, "POST", route + "abort/", 403, data=data)
        send(support, "POST", route + "abort/", 409, data={**data, "expected_incident_revision": revision - 1})
        aborted = send(support, "POST", route + "abort/", data=data, key=key)
        assert aborted["state"] == "Aborted" and aborted["counts"] == counts
        assert send(support, "POST", route + "abort/", data=data, key=key) == aborted
        assert send(support, "POST", route + "abort/", 409, data={**data, "reason": "Changed reason."},
                    key=key)["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        check_audit(support, incident, batch, "abort_batch", key, reason, counts)
    detail = send(support, "GET", f"incidents/{incident}/")
    assert detail["state"] == "In Progress" and not detail["active_batch"] and detail["revision"] == revision + 1
    assert [history(student, ticket) for ticket in (first, second)] == before
    edit_history(bad, "Open")
    restarted, _ = launch(support, incident, "resolve")
    wait_for(support, restarted, state="Completed", counts={"Pending": 0, "Succeeded": 1, "Failed": 0})
    assert send(support, "GET", f"incidents/{incident}/")["state"] == "Resolved"
    for ticket in tickets:
        assert [event["status"] for event in history(student, ticket)] == ["Open", "In Progress", "Resolved"]
    print("Audit rollback left no queue request. Two reconciliations queued one job. Abort preserved committed histories.")


def check_retry(student, support):
    incident, tickets = fixture(student, support, 2)
    with hold_worker():
        batch, revision = launch(support, incident, "start")
        route = f"incidents/{incident}/batches/{batch}/"
        assert send(support, "POST", route + "abort/", 409, data={
            "expected_incident_revision": revision, "reason": "The healthy batch has no failure.",
        })["error"]["code"] == "BATCH_HAS_NO_FAILURES"
        bench("""from unittest.mock import patch
from campus_ops import batches
batch = sys.argv[1]
with patch.object(batches, 'enqueue_after_commit'), patch.object(batches, 'apply_transition',
        side_effect=frappe.QueryTimeoutError('controlled lock timeout')):
    for attempts in (1, 2, 3, 3):
        batches.process(batch)
        failures = batches.progress(batch)['failures']
        assert len(failures) == 2 and all(item['attempts'] == attempts and item['failure_code'] == 'WORKER_ERROR'
                                         for item in failures), failures
""", batch)
        first = send(support, "GET", f"batches/{batch}/?failure_limit=1")
        second = send(support, "GET", f"batches/{batch}/?failure_start=1&failure_limit=1")
        assert first["failures_truncated"] and not second["failures_truncated"]
        assert {row["ticket"] for row in first["failures"] + second["failures"]} == set(tickets)
        send(support, "GET", f"batches/{batch}/?failure_start=-1", 400)
        for ticket in tickets:
            key, reason = uuid4(), "The fictional lock has been cleared."
            data = {"ticket_id": ticket, "expected_revision": 1, "reason": reason}
            result = send(support, "POST", route + "retry-item/", 202, data=data, key=key)
            assert result["outcome"] == "Pending"
            assert send(support, "POST", route + "retry-item/", 202, data=data, key=key) == result
            check_audit(support, incident, batch, "retry_batch_item", key, reason)
    wait_for(support, batch, state="Completed", counts={"Pending": 0, "Succeeded": 2, "Failed": 0})
    for ticket in tickets:
        assert [event["status"] for event in history(student, ticket)] == ["Open", "In Progress"]
    print("Transient failures stopped after three attempts. Failure pages and audited, idempotent manual retry passed.")


def check_partial_start(student, support):
    incident, (good, bad) = fixture(student, support, 2)
    edit_history(bad, "In Progress")
    batch, revision = launch(support, incident, "start")
    wait_for(support, batch, state="Active", counts={"Pending": 0, "Succeeded": 1, "Failed": 1})
    result = send(support, "POST", f"incidents/{incident}/batches/{batch}/abort/", data={
        "expected_incident_revision": revision, "reason": "Check the failed start item.",
    })
    assert result["incident_state"] == "In Progress"
    before = history(student, good)
    edit_history(bad, "Open")
    resumed, _ = launch(support, incident, "start")
    wait_for(support, resumed, state="Completed", counts={"Pending": 0, "Succeeded": 1, "Failed": 0})
    assert history(student, good) == before
    assert [event["status"] for event in history(student, bad)] == ["Open", "In Progress"]
    print("Aborted partial start resumed only the Open ticket and preserved the started ticket's history.")


if __name__ == "__main__":
    student, support = login("student01"), login("support01")
    check_resolution_abort(student, support)
    check_retry(student, support)
    check_partial_start(student, support)
