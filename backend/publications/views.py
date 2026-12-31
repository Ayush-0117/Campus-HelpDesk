from datetime import timezone as dt_timezone
from html import unescape

from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import can_read_all, group_names
from core.errors import FrappeUnavailable, load_json
from core.frappe_client import FrappeClient
from incidents.views import SupportAccess, check_result, operation, run_command, validated
from tickets.views import timestamp
from tickets.serializers import SingleLineText, StrictSerializer, TextInput

KINDS = ("Notice", "Report")
TYPES = ("Announcement", "Outage", "Maintenance", "Investigation update", "Restoration update", "Urgent alert")


class Query(StrictSerializer):
    kind = serializers.ChoiceField(choices=KINDS, default="Notice")
    page = serializers.IntegerField(min_value=1, max_value=10000, default=1)


class ReportFields(StrictSerializer):
    verified_start = TextInput(max_length=100, default="Unknown")
    root_cause = TextInput(max_length=1000, default="Unknown")
    resolution_actions = TextInput(max_length=2000)
    preventive_steps = TextInput(max_length=2000)


class Content(StrictSerializer):
    kind = serializers.ChoiceField(choices=KINDS)
    headline = SingleLineText(max_length=140)
    body = TextInput(max_length=5000)
    audience = serializers.ChoiceField(choices=("All", "Students", "Staff", "Department"))
    department = TextInput(max_length=80, default="", allow_blank=True)
    incident = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$", required=False, allow_blank=True)
    pinned = serializers.BooleanField(default=False)
    expires_at = serializers.DateTimeField(required=False, allow_null=True)
    notice_type = serializers.ChoiceField(choices=TYPES, default="Announcement")
    report_fields = ReportFields(required=False)

    def validate(self, values):
        if values["audience"] == "Department":
            if not values["department"] or not User.objects.filter(department=values["department"], is_active=True).exists():
                raise ValidationError({"department": "Choose an existing department."})
        else:
            values["department"] = ""
        if values["kind"] == "Report" and not (values.get("incident") and values.get("report_fields")):
            raise ValidationError({"incident": "Select a resolved incident and complete the reviewed report."})
        if values["kind"] == "Notice" and values.get("report_fields"):
            raise ValidationError({"report_fields": "Notices cannot include report fields."})
        if values.get("expires_at"):
            values["expires_at"] = values["expires_at"].astimezone(dt_timezone.utc).isoformat(timespec="microseconds")
        return values


class Change(StrictSerializer):
    action = serializers.ChoiceField(choices=("save", "publish", "archive"))
    expected_revision = serializers.IntegerField(min_value=0)
    values = Content(required=False)
    confirmed = serializers.BooleanField(default=False)
    reason = TextInput(max_length=500, required=False, allow_blank=True)
    # No default so omitted preview_token preserves legacy Idempotency-Key digests.
    preview_token = serializers.RegexField(r"^[a-f0-9]{64}$", required=False)


class PreviewRequest(StrictSerializer):
    publication_id = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$", required=False, allow_blank=False)
    expected_revision = serializers.IntegerField(min_value=0, default=0)
    values = Content()


def safe_row(row, editor):
    data = {key: row[key] for key in ("kind", "headline", "body", "notice_type", "published_at", "pinned", "expires_at")}
    data["id"] = row["name"]
    data["updated_at"] = timestamp(row["modified"])
    if row["kind"] == "Report":
        fields = load_json(row.get("report_fields"), {})
        if not isinstance(fields, dict):
            raise FrappeUnavailable()
        report_fields = {key: fields[key] for key in ("service", "area", "unique_reporters", "restored_at",
                         "verified_start", "root_cause", "resolution_actions", "preventive_steps") if key in fields}
        if isinstance(report_fields.get("area"), str):
            report_fields["area"] = unescape(report_fields["area"])
        data["report_fields"] = report_fields
    if editor:
        data.update({key: row[key] for key in ("state", "audience", "department", "revision", "incident")})
    return data


@api_view(["POST"])
@permission_classes([SupportAccess])
def preview_publication(request):
    now = timezone.now().isoformat(timespec="microseconds")
    data = validated(PreviewRequest, request.data)
    publication_id = data.get("publication_id")
    revision = data["expected_revision"]
    values = data["values"]
    if (publication_id is None) != (revision == 0):
        raise ValidationError({"expected_revision": "Provide the current revision for an existing publication, or 0 for a new draft."})
    if values["kind"] != "Report":
        raise ValidationError({"values": {"kind": "Preview is supported for resolved incident reports."}})
    if values.get("expires_at") and values["expires_at"] <= now:
        raise ValidationError({"expires_at": "Choose a future expiry."})
    with FrappeClient() as client:
        result = check_result(client.publication_preview({
            "publication_id": publication_id, "expected_revision": revision, "values": values,
        }))
    report_facts = result.get("report_facts")
    normalized_values = result.get("values")
    revision_out = result.get("revision")
    preview_token = result.get("preview_token")
    if (
        not isinstance(report_facts, dict)
        or not isinstance(normalized_values, dict)
        or isinstance(revision_out, bool)
        or not isinstance(revision_out, int)
        or not isinstance(preview_token, str)
    ):
        raise FrappeUnavailable()
    facts = dict(report_facts)
    if isinstance(facts.get("area"), str):
        facts["area"] = unescape(facts["area"])
    return Response({
        "revision": revision_out,
        "preview_token": preview_token,
        "values": normalized_values,
        "report_facts": facts,
    })


@api_view(["GET", "POST", "PATCH"])
def publications(request, publication_id=None, editor=False):
    user = request.user
    if (editor or request.method != "GET") and not can_read_all(user):
        raise PermissionDenied()
    now = timezone.now().isoformat(timespec="microseconds")
    with FrappeClient() as client:
        if request.method == "GET":
            query = validated(Query, request.query_params)
            groups = group_names(user)
            args = {"kind": query["kind"], "audiences": [label for role, label in (("Student", "Students"), ("Staff", "Staff"))
                                                         if role in groups], "department": user.department,
                    "all_audiences": user.is_superuser or "Admin" in groups, "now": now, "editor": editor,
                    "publication_id": publication_id, "start": (query["page"]-1)*20, "limit": 21}
            rows = client.publications(args)["items"]
            if publication_id:
                if not rows:
                    raise NotFound()
                return Response(safe_row(rows[0], editor))
            return Response({"items": [safe_row(row, editor) for row in rows[:20]], "has_more": len(rows)>20})
        if not editor or (request.method == "POST") == bool(publication_id):
            from rest_framework.exceptions import MethodNotAllowed
            raise MethodNotAllowed(request.method)
        data = validated(Change, request.data)
        identity, replay = operation(client, request, "publication", data, publication_id or "")
        if replay:
            return Response(replay)
        action, values = data["action"], data.get("values", {})
        if (not publication_id and (action != "save" or data["expected_revision"] != 0)) or (action != "archive" and not values):
            raise ValidationError("Save a complete draft before publishing.")
        if action in ("publish", "archive") and not data["confirmed"]:
            raise ValidationError("Review and confirm the publication action.")
        if (action != "publish" or values.get("kind") != "Report") and "preview_token" in data:
            raise ValidationError({"preview_token": "Supply a preview token only when publishing a report."})
        if values.get("expires_at") and values["expires_at"] <= now:
            raise ValidationError({"expires_at": "Choose a future expiry."})
        payload = {"id": publication_id, "verb": action, "values": values,
                   "expected_revision": data["expected_revision"], "now": now, "reason": data.get("reason", "")}
        if "preview_token" in data:
            payload["preview_token"] = data["preview_token"]
        result = run_command(client, identity, "publication", payload)
        return Response(result, status=200 if publication_id else 201)
