import hashlib
from html import escape, unescape
from html.parser import HTMLParser
import json
import re
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from accounts.permissions import can_read_all
from core.errors import FrappeUnavailable, KeyConflict, WorkflowConflict
from incidents.policy import service_for
from incidents.priority import score_priority
from core.frappe_client import FrappeClient
from .catalog import CATEGORIES, DIGEST, FOLLOW_UP, catalog_key, LOCATION, OTHER_CATEGORY, OWNER, REVISION, STATUSES, SUBCATEGORY, SUBMISSION
from .serializers import NewTicket, SubmissionHeader, TicketQuery


SUMMARY_FIELDS = ["name", "subject", "ticket_type", "status", "creation"]
DETAIL_FIELDS = SUMMARY_FIELDS + ["description", "raised_by", SUBCATEGORY, LOCATION]


class TicketText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("p", "div", "li", "tr"):
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(" ")


def timestamp(value):
    try:
        created = parse_datetime(value)
        if created is None:
            raise ValueError("Missing creation time")
        if timezone.is_naive(created):
            created = timezone.make_aware(created, ZoneInfo(settings.FRAPPE_TIME_ZONE))
        return created.astimezone(ZoneInfo("UTC")).isoformat()
    except (TypeError, ValueError):
        raise FrappeUnavailable() from None


def summary(row):
    try:
        return {
            "id": str(row["name"]), "title": row["subject"], "category": row["ticket_type"],
            "status": row["status"], "created_at": timestamp(row["creation"]),
        }
    except (KeyError, TypeError, ValueError):
        raise FrappeUnavailable() from None


def ticket_scope(user, *, known_status=True):
    filters = [["status", "in", list(STATUSES)]] if known_status else []
    if can_read_all(user):
        filters.append([OWNER, "is", "set"])
    else:
        filters.append([OWNER, "=", str(user.uuid)])
    return filters


def list_tickets(request):
    query = TicketQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    values = query.validated_data
    filters = ticket_scope(request.user)
    if values.get("scope") == "mine" and can_read_all(request.user):
        filters.append([OWNER, "=", str(request.user.uuid)])
    if values["q"]:
        term = re.sub(r"([\\%_])", r"\\\1", values["q"])
        filters.append(["subject", "like", f"%{term}%"])
    for param, field in (("category", "ticket_type"), ("status", "status")):
        if param in values:
            filters.append([field, "=", values[param]])
    size, page = values["page_size"], values["page"]
    with FrappeClient() as client:
        rows = client.list_tickets(filters, SUMMARY_FIELDS, start=(page - 1) * size, limit=size + 1)
    return Response({"items": [summary(row) for row in rows[:size]], "page": page, "has_more": len(rows) > size})


def create_ticket(request):
    form = NewTicket(data=request.data, context={"user": request.user})
    form.is_valid(raise_exception=True)
    header = SubmissionHeader(data={"key": request.headers.get("Idempotency-Key", "")})
    if not header.is_valid():
        raise ValidationError({"idempotency_key": "Supply an Idempotency-Key UUID."})
    fields = form.validated_data
    owner = str(request.user.uuid)
    scoped_key = f"{owner}:{header.validated_data['key']}"
    other_category = fields.pop("other_category")
    digest_fields = fields | ({"other_category": other_category} if other_category else {})
    digest = hashlib.sha256(json.dumps(digest_fields, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    lookup = [[OWNER, "=", owner], [SUBMISSION, "=", scoped_key]]
    payload = {
        "subject": fields["title"], "description": escape(fields["description"], quote=False),
        "ticket_type": fields["category"], "raised_by": fields["requester_email"], "status": "Open",
        OWNER: owner, SUBMISSION: scoped_key, DIGEST: digest,
        SUBCATEGORY: fields["subcategory"] or "Other", LOCATION: escape(fields["location"], quote=False),
    }
    if other_category:
        payload[OTHER_CATEGORY] = escape(other_category, quote=False)
    with FrappeClient() as client:
        rows = client.list_tickets(lookup, ["name", DIGEST])
        if not rows:
            if not client.ticket_types([fields["category"]]):
                raise ValidationError({"category": "Select an active ticket type."})
            if "follow_up_of" in fields:
                parent = scoped_ticket(client, request.user, fields["follow_up_of"], ["name", "status", OWNER])
                if parent.get(OWNER) != owner:
                    raise NotFound("Ticket not found.")
                if parent["status"] != "Resolved":
                    raise ValidationError({"follow_up_of": "Choose a resolved ticket."})
                payload[FOLLOW_UP] = str(parent["name"])
            now = timezone.now()
            initial = score_priority(severity="minor", urgency="routine",
                                     service=service_for(fields["category"], fields["subcategory"]) or "ordinary",
                                     reporters=[owner], detected_at=now, now=now)
            payload["custom_campus_priority"] = json.dumps(initial)
            try:
                row = client.create_ticket(payload)
            except FrappeUnavailable as original_error:
                # The response may have been lost, or another request won the unique key.
                try:
                    rows = client.list_tickets(lookup, ["name", DIGEST])
                except FrappeUnavailable:
                    raise original_error from None
                if not rows:
                    raise original_error
            else:
                if row.get("error") == "NOT_FOUND":
                    raise NotFound("Ticket not found.")
                if row.get("error") == "HISTORY_MISMATCH":
                    raise WorkflowConflict("HISTORY_MISMATCH")
                if row.get("status") != "Open" or row.get(OWNER) != owner or row.get(DIGEST) != digest:
                    raise FrappeUnavailable()
                return Response({"id": str(row["name"]), "status": "Open", "revision": 1}, status=201)
    if rows[0].get(DIGEST) != digest:
        raise KeyConflict()
    return Response({"id": str(rows[0]["name"]), "status": "Open", "revision": 1})


@api_view(["GET"])
def submissions(request):
    header = SubmissionHeader(data={"key": request.headers.get("Idempotency-Key", "")})
    if not header.is_valid():
        raise ValidationError({"idempotency_key": "Supply an Idempotency-Key UUID."})
    owner = str(request.user.uuid)
    key = f"{owner}:{header.validated_data['key']}"
    with FrappeClient() as client:
        rows = client.list_tickets([[OWNER, "=", owner], [SUBMISSION, "=", key]], ["name"])
    if not rows:
        raise NotFound()
    return Response({"id": str(rows[0]["name"])})


@api_view(["GET"])
def categories(request):
    with FrappeClient() as client:
        active = set(client.ticket_types(CATEGORIES))
    return Response([{"name": name, "key": catalog_key(name), "type_id": name, "subcategories": subtypes,
                      "subtype_keys": {value: catalog_key(value) for value in subtypes}} for name, subtypes in CATEGORIES.items() if name in active])


@api_view(["GET", "POST"])
def tickets(request):
    if request.method == "POST":
        return create_ticket(request)
    return list_tickets(request)


def scoped_ticket(client, user, ticket_id, fields, *, known_status=True):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", ticket_id):
        raise NotFound("Ticket not found.")
    filters = ticket_scope(user, known_status=known_status)
    rows = client.list_tickets(filters + [["name", "=", ticket_id]], fields)
    if not rows:
        raise NotFound("Ticket not found.")
    return rows[0]


@api_view(["GET"])
def detail(request, ticket_id):
    with FrappeClient() as client:
        row = scoped_ticket(client, request.user, ticket_id, DETAIL_FIELDS + [OWNER, FOLLOW_UP, OTHER_CATEGORY, REVISION, "modified"],
                            known_status=False)
    text = TicketText()
    text.feed(row.get("description") or "")
    text.close()
    is_owner = row.get(OWNER) == str(request.user.uuid)
    return Response({
        **summary(row), "description": "".join(text.parts).strip(),
        "follow_up_of": str(row[FOLLOW_UP]) if row.get(FOLLOW_UP) else None,
        "can_follow_up": bool(is_owner and row.get("status") == "Resolved"),
        "requester_email": row.get("raised_by"), "subcategory": row.get(SUBCATEGORY) or "",
        "location": unescape(row.get(LOCATION) or ""), "revision": row.get(REVISION) or 0,
        "other_category": unescape(row.get(OTHER_CATEGORY) or ""),
        **({"modified_at": timestamp(row["modified"])} if can_read_all(request.user) else {}),
    })
