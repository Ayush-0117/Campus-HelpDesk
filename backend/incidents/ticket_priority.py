"""Support-only priority using the ticket's native timestamps and immutable requester."""
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from core.errors import FrappeUnavailable, WorkflowConflict, load_json
from core.frappe_client import FrappeClient
from tickets.catalog import INCIDENT, OWNER, REVISION, SUBCATEGORY
from tickets.serializers import TextInput
from tickets.views import scoped_ticket, timestamp
from .priority import score_priority
from .serializers import Override, Revision
from .policy import SERVICES, SEVERITY, URGENCY, service_for
from .views import SupportAccess, incident_for, operation, public_incident, run_command, validated

TRIAGE = "custom_campus_triage"
SCORE = "custom_campus_priority"
FIELDS = ["name", "creation", "modified", "ticket_type", "status", OWNER, INCIDENT, REVISION, SUBCATEGORY, TRIAGE, SCORE]


class TicketTriage(Revision):
    expected_modified = serializers.DateTimeField()
    severity = serializers.ChoiceField(choices=SEVERITY, required=False)
    urgency = serializers.ChoiceField(choices=URGENCY, required=False)
    service = serializers.ChoiceField(choices=SERVICES, required=False)
    override = Override(required=False, allow_null=True)
    reason = TextInput(max_length=500, required=False)

    def validate(self, values):
        if set(values) & {"severity", "urgency", "service", "override"} and not values.get("reason"):
            raise ValidationError({"reason": "Explain the priority change."})
        return values


def evaluate(row, now, changes=None):
    stored = load_json(row.get(TRIAGE), {})
    if not isinstance(stored, dict):
        raise FrappeUnavailable()
    inputs = {**stored, **(changes or {})}
    service = inputs.get("service") or service_for(row["ticket_type"], row.get(SUBCATEGORY)) or "ordinary"
    override = inputs.get("override")
    if override is not None:
        if not isinstance(override, dict) or not override.get("expires_at"):
            raise FrappeUnavailable()
        expires_at = parse_datetime(override["expires_at"])
        if expires_at is None or timezone.is_naive(expires_at):
            raise FrappeUnavailable()
        override = {**override, "expires_at": expires_at}
        if override["expires_at"] <= now:
            inputs["override"] = None

    priority = score_priority(severity=inputs.get("severity", "minor"), urgency=inputs.get("urgency", "routine"),
                              service=service, reporters=[row[OWNER]], detected_at=parse_datetime(timestamp(row["creation"])),
                              now=now, state=row["status"], override=override)
    return inputs, priority


def stored_snapshot(row):
    return load_json(row.get(SCORE), None)


@api_view(["GET", "PATCH"])
@permission_classes([SupportAccess])
def ticket_priority(request, ticket_id):
    with FrappeClient() as client:
        if request.method == "PATCH":
            values = validated(TicketTriage, request.data)
            identity, replay = operation(client, request, "ticket_priority", values, ticket_id)
            if replay:
                return Response(replay)
        row = scoped_ticket(client, request.user, ticket_id, FIELDS)
        now = timezone.now()
        if request.method == "GET":
            triage, own = evaluate(row, now)
            saved = stored_snapshot(row)
            if row["status"] == "Resolved":
                own = saved
            linked = incident_for(client, row[INCIDENT]) if row.get(INCIDENT) else None
            effective = public_incident(linked, now)["priority"] if linked and linked["state"] != "Resolved" else own
            inferred_service = triage.get("service") or service_for(row["ticket_type"], row.get(SUBCATEGORY))
            return Response({"own": own, "effective": effective, "saved": saved, "triage": triage,
                             "service": inferred_service or "ordinary",
                             "triaged": bool(triage.get("reviewed")), "incident": row.get(INCIDENT),
                             "pending": saved is None, "modified_at": timestamp(row["modified"]),
                             "revision": row[REVISION], "service_conflict": bool(linked and
                             (row["ticket_type"] != linked["category"] or (inferred_service and
                              inferred_service != linked["service"])))})
        if row["status"] == "Resolved":
            raise WorkflowConflict("INVALID_TRANSITION")
        if values["expected_modified"] != parse_datetime(timestamp(row["modified"])):
            raise WorkflowConflict("STALE_REVISION")
        changes = {key: values[key] for key in ("severity", "urgency", "service", "override") if key in values}
        if changes.get("override"):
            entry = changes["override"]
            changes["override"] = {**entry, "expires_at": entry["expires_at"].isoformat(),
                                   "actor_uuid": str(request.user.uuid), "set_at": now.isoformat()}
        if changes:
            changes["reviewed"] = True
        triage, priority = evaluate(row, now, changes)
        data = {"ticket_id": ticket_id, "expected_revision": values["expected_revision"],
                "modified": row["modified"], "triage": triage, "priority": priority, "reason": values.get("reason", "")}
        return Response(run_command(client, identity, "ticket_priority", data))
