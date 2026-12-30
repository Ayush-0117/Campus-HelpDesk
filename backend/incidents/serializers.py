from django.utils import timezone
from rest_framework import serializers

from tickets.catalog import CATEGORIES
from tickets.serializers import SingleLineText, StrictSerializer, TextInput
from .policy import BANDS, SERVICES, SEVERITY, URGENCY


class TicketIDs(serializers.ListField):
    child = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$")

    def __init__(self, **kwargs):
        super().__init__(min_length=1, max_length=50, **kwargs)

    def to_internal_value(self, data):
        ids = super().to_internal_value(data)
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError("Select each ticket only once.")
        return ids


class PreviewEvidence(serializers.DictField):
    child = serializers.CharField(max_length=160)


class NewIncident(StrictSerializer):
    expected_evidence = PreviewEvidence(required=False)
    title = SingleLineText(max_length=140)
    description = TextInput(max_length=2000)
    service = serializers.ChoiceField(choices=SERVICES)
    severity = serializers.ChoiceField(choices=SEVERITY)
    urgency = serializers.ChoiceField(choices=URGENCY)
    assignee_uuid = serializers.UUIDField()
    ticket_ids = TicketIDs()
    confirmed = serializers.BooleanField()

    def validate_confirmed(self, value):
        if not value:
            raise serializers.ValidationError("Confirm the selected tickets.")
        return value


class Revision(StrictSerializer):
    expected_revision = serializers.IntegerField(min_value=1)


class Override(StrictSerializer):
    band = serializers.ChoiceField(choices=BANDS)
    reason = TextInput(max_length=500)
    expires_at = serializers.DateTimeField()

    def validate_expires_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Choose a future expiration.")
        return value


class UpdateIncident(Revision):
    reason = TextInput(max_length=500, required=False, allow_blank=True)
    service = serializers.ChoiceField(choices=SERVICES, required=False)
    severity = serializers.ChoiceField(choices=SEVERITY, required=False)
    urgency = serializers.ChoiceField(choices=URGENCY, required=False)
    assignee_uuid = serializers.UUIDField(required=False)
    override = Override(required=False, allow_null=True)


class Membership(Revision):
    expected_evidence = PreviewEvidence(required=False)
    action = serializers.ChoiceField(choices=("link", "unlink"))
    ticket_ids = TicketIDs()
    confirmed = serializers.BooleanField()
    reason = TextInput(max_length=500, default="", allow_blank=True)

    def validate(self, data):
        if not data["confirmed"]:
            raise serializers.ValidationError({"confirmed": "Confirm the selected tickets."})
        if data["action"] == "unlink" and not data["reason"]:
            raise serializers.ValidationError({"reason": "Explain why these tickets should be unlinked."})
        return data


class Reject(StrictSerializer):
    expected_evidence = PreviewEvidence(required=False)
    candidate_kind = serializers.ChoiceField(choices=("ticket", "incident"))
    candidate_id = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$")
    reason = TextInput(max_length=500)


class Classification(Revision):
    expected_modified = serializers.DateTimeField()
    category = serializers.ChoiceField(choices=CATEGORIES)
    subcategory = TextInput(max_length=100, allow_blank=True, default="")
    location = SingleLineText(max_length=140, allow_blank=True, default="")
    other_category = SingleLineText(max_length=100, allow_blank=True, default="")
    reason = TextInput(max_length=500)

    def validate(self, data):
        if data["subcategory"] and data["subcategory"] not in CATEGORIES[data["category"]]:
            raise serializers.ValidationError({"subcategory": "Choose a subtype for the category."})
        if (data["category"] == "Other") != bool(data["other_category"]):
            raise serializers.ValidationError({"other_category": "Supply a custom name only for Other."})
        return data


class IncidentQuery(StrictSerializer):
    state = serializers.ChoiceField(choices=("Active", "Open", "In Progress", "Resolving", "Resolved"), required=False)
    owner = serializers.UUIDField(required=False)
    priority = serializers.ChoiceField(choices=BANDS, required=False)
    category = serializers.ChoiceField(choices=CATEGORIES, required=False)
    page = serializers.IntegerField(min_value=1, max_value=10_000, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=50)


class MatchQuery(StrictSerializer):
    q = TextInput(max_length=140, allow_blank=True, default="")
