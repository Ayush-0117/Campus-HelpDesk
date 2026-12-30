from rest_framework import serializers

from .catalog import CATEGORIES, STATUSES


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = sorted(set(data) - set(self.fields))
            if unknown:
                raise serializers.ValidationError({key: ["Unknown field."] for key in unknown})
        return super().to_internal_value(data)


class TextInput(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class SingleLineText(TextInput):
    def to_internal_value(self, data):
        if isinstance(data, str) and any(char in data for char in ("\r", "\n")):
            raise serializers.ValidationError("Enter this value on one line.")
        return super().to_internal_value(data)


class NewTicket(StrictSerializer):
    title = SingleLineText(max_length=140)
    description = TextInput(max_length=5000)
    category = serializers.ChoiceField(choices=CATEGORIES)
    other_category = SingleLineText(max_length=100, allow_blank=True, default="")
    subcategory = TextInput(max_length=100, allow_blank=True, default="")
    location = SingleLineText(max_length=140, allow_blank=True, default="")
    follow_up_of = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$", required=False)
    requester_email = serializers.EmailField(max_length=254)

    def validate(self, data):
        account_email = self.context["user"].email.strip().lower()
        if data["requester_email"].strip().lower() != account_email:
            raise serializers.ValidationError({"requester_email": "Use your signed-in account email."})
        data["requester_email"] = self.context["user"].email
        other_category = data["other_category"]
        if data["category"] == "Other":
            if not other_category:
                raise serializers.ValidationError({"other_category": "Enter a category name on one line."})
        elif other_category:
            raise serializers.ValidationError({"other_category": "Choose Other to enter a category name."})
        if data["subcategory"] and data["subcategory"] not in CATEGORIES[data["category"]]:
            raise serializers.ValidationError({"subcategory": "Choose a subtype for the selected category."})
        return data


class TicketQuery(StrictSerializer):
    q = TextInput(max_length=140, allow_blank=True, default="")
    scope = serializers.ChoiceField(choices=("mine", "all"), required=False)
    category = serializers.ChoiceField(choices=CATEGORIES, required=False)
    status = serializers.ChoiceField(choices=STATUSES, required=False)
    page = serializers.IntegerField(min_value=1, max_value=10_000, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)


class SubmissionHeader(serializers.Serializer):
    key = serializers.UUIDField()


class StatusTransition(StrictSerializer):
    status = serializers.ChoiceField(choices=STATUSES)
    expected_revision = serializers.IntegerField(min_value=1, max_value=3)
    resolution_note = TextInput(max_length=2000, allow_blank=True, default="")

    def validate(self, data):
        note = data["resolution_note"]
        if data["status"] == "Resolved" and not note:
            raise serializers.ValidationError({"resolution_note": "Enter a resolution note."})
        if data["status"] != "Resolved" and note:
            raise serializers.ValidationError({"resolution_note": "Enter a note only when resolving."})
        return data
