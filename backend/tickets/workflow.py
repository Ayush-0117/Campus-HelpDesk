import json
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.permissions import can_read_all
from core.errors import FrappeUnavailable, WorkflowConflict
from core.frappe_client import FrappeClient
from .serializers import StatusTransition, SubmissionHeader
from .views import scoped_ticket, timestamp


def serialize_event(event):
    try:
        return {
            "revision": event["revision"], "from_status": event["from_status"], "status": event["status"],
            "occurred_at": timestamp(event["occurred_at"]), "resolution_note": event["resolution_note"],
        }
    except (KeyError, TypeError):
        raise FrappeUnavailable() from None


@api_view(["GET"])
def history(request, ticket_id):
    with FrappeClient() as client:
        scoped_ticket(client, request.user, ticket_id, ["name"], known_status=False)
        result = client.ticket_history(ticket_id)
    if not isinstance(result.get("items"), list) or not isinstance(result.get("consistent"), bool):
        raise FrappeUnavailable()
    return Response({
        "items": [serialize_event(event) for event in result["items"]],
        "consistent": result["consistent"],
    })


@api_view(["PATCH"])
def change_status(request, ticket_id):
    if not can_read_all(request.user):
        raise PermissionDenied()
    form = StatusTransition(data=request.data)
    form.is_valid(raise_exception=True)
    header = SubmissionHeader(data={"key": request.headers.get("Idempotency-Key", "")})
    if not header.is_valid():
        raise ValidationError({"idempotency_key": "Supply an Idempotency-Key UUID."})
    command = {
        "ticket_id": ticket_id, "actor_uuid": str(request.user.uuid),
        "operation_id": str(header.validated_data["key"]), **form.validated_data,
    }
    with FrappeClient() as client:
        extra = {}
        if command["status"] == "Resolved":
            from incidents.ticket_priority import FIELDS, evaluate
            snapshot = scoped_ticket(client, request.user, ticket_id, FIELDS, known_status=False)
            extra = {
                "expected_modified": snapshot["modified"],
                "final_priority": json.dumps(evaluate({**snapshot, "status": "Resolved"}, timezone.now())[1]),
            }
        else:
            scoped_ticket(client, request.user, ticket_id, ["name"], known_status=False)
        try:
            result = client.transition_ticket({**command, **extra})
        except FrappeUnavailable as error:
            # An upstream failure can arrive after commit. Reconcile with a read only.
            try:
                result = client.transition_result(command)
            except FrappeUnavailable:
                raise error from None
            if not result:
                raise error
    if result.get("error") in WorkflowConflict.messages:
        raise WorkflowConflict(result["error"])
    if not {"id", "status", "revision", "event"} <= result.keys():
        raise FrappeUnavailable()
    return Response({
        "id": result["id"], "status": result["status"], "revision": result["revision"],
        "event": serialize_event(result["event"]),
    })
