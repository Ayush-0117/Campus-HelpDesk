import hashlib
import json
import re
from django.utils import timezone

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from core.errors import FrappeUnavailable, WorkflowConflict
from core.frappe_client import FrappeClient
from tickets.serializers import StrictSerializer, TextInput
from .serializers import Revision
from .views import priority_for
from .ticket_priority import evaluate
from .views import SupportAccess, check_result, incident_for, operation, run_command, validated


class BatchRequest(Revision):
    preview_key = serializers.RegexField(r"^[a-f0-9]{64}$")
    resolution_note = TextInput(max_length=2000, allow_blank=True, default="")


class FailurePage(StrictSerializer):
    failure_start = serializers.IntegerField(min_value=0, max_value=2_147_483_647, default=0)
    failure_limit = serializers.IntegerField(min_value=1, default=50)


class RetryItem(Revision):
    ticket_id = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$")
    expected_revision = serializers.IntegerField(min_value=1, max_value=3)
    reason = TextInput(max_length=500)


class AbortBatch(StrictSerializer):
    expected_incident_revision = serializers.IntegerField(min_value=1)
    reason = TextInput(max_length=500)


def preview_key(incident_id, action, revision, members):
    return hashlib.sha256(json.dumps([incident_id, action, revision, members], sort_keys=True).encode()).hexdigest()


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def batch_command(request, incident_id, action):
    with FrappeClient() as client:
        if request.method == "GET":
            result = check_result(client.batch_preview(incident_id, action))
            try:
                fields = {key: result[key] for key in ("revision", "eligible", "blocked", "already_resolved", "blocked_reason")}
                key = preview_key(incident_id, action, fields["revision"], result["snapshot"])
            except KeyError:
                raise FrappeUnavailable() from None
            return Response({**fields, "preview_key": key, "can_submit": fields["blocked_reason"] is None})

        values = validated(BatchRequest, request.data)
        identity, replay = operation(client, request, action, values, incident_id)
        if replay:
            return Response(replay, status=202)
        if (action == "resolve") != bool(values["resolution_note"]):
            raise ValidationError({"resolution_note": "Supply a resolution note only when resolving."})
        row = incident_for(client, incident_id)
        members = {str(t["name"]): [t["status"], t["modified"]] for t in row["members"]}
        if values["preview_key"] != preview_key(incident_id, action, row["revision"], members):
            raise WorkflowConflict("REVIEW_CHANGED")
        score_time = timezone.now()
        final_scores = {str(member["name"]): evaluate({**member, "status": "Resolved"}, score_time)[1]
                        for member in row["members"] if action == "resolve" and member["status"] == "In Progress"}
        active_priority = priority_for(row, row["members"], score_time)["priority"]
        final_incident_priority = (
            priority_for({**row, "state": "Resolved"}, row["members"], score_time)["priority"]
            if action == "resolve" else None
        )
        result = run_command(client, identity, action, {
            "incident_id": incident_id, "note": values["resolution_note"],
            "expected_revision": values["expected_revision"], "preview": members,
            "final_scores": final_scores, "incident_priority": active_priority,
            "final_incident_priority": final_incident_priority,
        })
        return Response(result, status=202)


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def batch_status(request, batch_id, retry=False):
    if retry != (request.method == "POST"):
        from rest_framework.exceptions import MethodNotAllowed
        raise MethodNotAllowed(request.method)
    page = validated(FailurePage, request.query_params)
    page["failure_limit"] = min(page["failure_limit"], 100)
    with FrappeClient() as client:
        return Response(check_result(client.batch(batch_id, retry, **page)))


@api_view(["POST"])
@permission_classes([SupportAccess])
def batch_recovery(request, incident_id, batch_id, action):
    if any(not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", name) for name in (incident_id, batch_id)):
        raise NotFound()
    retrying = action == "retry_batch_item"
    values = validated(RetryItem if retrying else AbortBatch, request.data)
    data = {**values, "incident_id": incident_id, "batch_id": batch_id}
    with FrappeClient() as client:
        identity, replay = operation(client, request, action, data, incident_id)
        result = replay or run_command(client, identity, action, data)
    return Response(result, status=202 if retrying else 200)
