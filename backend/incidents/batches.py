import hashlib
import json
from django.utils import timezone

from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from core.errors import WorkflowConflict
from core.frappe_client import FrappeClient
from tickets.serializers import TextInput
from .serializers import Revision
from .views import priority_for
from .ticket_priority import evaluate
from .views import SupportAccess, incident_for, operation, run_command, validated


class BatchRequest(Revision):
    preview_key = serializers.RegexField(r"^[a-f0-9]{64}$")
    resolution_note = TextInput(max_length=2000, allow_blank=True, default="")


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def batch_command(request, incident_id, action):
    with FrappeClient() as client:
        if request.method == "POST":
            values = validated(BatchRequest, request.data)
            identity, replay = operation(client, request, action, values, incident_id)
            if replay:
                return Response(replay, status=202)
            if (action == "resolve") != bool(values["resolution_note"]):
                raise ValidationError({"resolution_note": "Supply a resolution note only when resolving."})
        row = incident_for(client, incident_id)
        members = {str(t["name"]): [t["status"], t["modified"]] for t in row["members"]}
        key = hashlib.sha256(json.dumps([incident_id, action, row["revision"], members], sort_keys=True).encode()).hexdigest()
        source = "Open" if action == "start" else "In Progress"
        if request.method == "GET":
            return Response({"preview_key": key, "revision": row["revision"],
                             "eligible": [name for name, t in members.items() if t[0] == source],
                             "blocked": [name for name, t in members.items() if action == "resolve" and t[0] == "Open"],
                             "already_resolved": [name for name, t in members.items() if t[0] == "Resolved"]})
        if values["preview_key"] != key:
            raise WorkflowConflict("REVIEW_CHANGED")
        score_time = timezone.now()
        final_scores = {str(member["name"]): evaluate(member, score_time)[1] for member in row["members"]
                        if action == "resolve" and member["status"] == "In Progress"}
        result = run_command(client, identity, action, {"incident_id": incident_id, "note": values["resolution_note"],
                             "expected_revision": values["expected_revision"], "preview": members, "final_scores": final_scores,
                             "incident_priority": priority_for(row, row["members"], score_time)["priority"]})
        return Response(result, status=202)


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def batch_status(request, batch_id, retry=False):
    if retry != (request.method == "POST"):
        from rest_framework.exceptions import MethodNotAllowed
        raise MethodNotAllowed(request.method)
    with FrappeClient() as client:
        result = client.batch(batch_id, retry)
    if result.get("error") == "NOT_FOUND":
        raise NotFound()
    return Response(result)
