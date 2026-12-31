from datetime import timedelta, timezone as dt_timezone
import hashlib
from html import escape, unescape
import json
import re

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import can_read_all
from core.errors import FrappeUnavailable, WorkflowConflict, load_json
from core.frappe_client import FrappeClient
from tickets.catalog import INCIDENT, LOCATION, OTHER_CATEGORY, OWNER, REVISION, SUBCATEGORY
from tickets.serializers import StrictSerializer, SubmissionHeader
from tickets.views import TicketText, scoped_ticket, timestamp
from .matching import Evidence, RankingUnavailable, normalize, rank_matches
from .policy import MATCH_VERSION, service_for
from .priority import score_priority
from .serializers import (
    Classification, IncidentQuery, MatchQuery, Membership, NewIncident, Reject, UpdateIncident,
)


ACTIVE = ("Open", "In Progress")
PAGE_SIZE = 75
SNAPSHOT_LIMIT = 525
REPORT_FIELDS = ["name", "subject", "description", "ticket_type", "status", "modified",
                 OWNER, INCIDENT, LOCATION, SUBCATEGORY, OTHER_CATEGORY, REVISION]


class ReviewQueueQuery(StrictSerializer):
    page = serializers.IntegerField(min_value=1, max_value=10_000, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)


class SupportAccess(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_active and can_read_all(request.user)


def validated(serializer, data):
    form = serializer(data=data)
    form.is_valid(raise_exception=True)
    return form.validated_data


def check_result(result):
    if result.get("error") == "NOT_FOUND":
        raise NotFound()
    if result.get("error") in WorkflowConflict.messages:
        raise WorkflowConflict(result["error"])
    if result.get("error"):
        raise FrappeUnavailable()
    return result


def operation(client, request, action, values, target=""):
    key = validated(SubmissionHeader, {"key": request.headers.get("Idempotency-Key", "")})["key"]
    digest = hashlib.sha256(json.dumps([action, target, values], sort_keys=True, default=str).encode()).hexdigest()
    identity = (str(request.user.uuid), str(key), digest)
    return identity, check_result(client.incident_replay(*identity))


def run_command(client, identity, action, data):
    try:
        return check_result(client.incident_command(*identity, action, data))
    except FrappeUnavailable as original:
        try:
            result = client.incident_replay(*identity)
        except FrappeUnavailable:
            raise original from None
        if not result:
            raise original
        return check_result(result)


def agent_queryset():
    return User.objects.filter(is_active=True, groups__name="Support").order_by("email")


def check_agent(value):
    if not agent_queryset().filter(uuid=value).exists():
        raise ValidationError({"assignee_uuid": "Select an active Support agent."})


def report_for(client, user, ticket_id):
    return scoped_ticket(client, user, ticket_id, REPORT_FIELDS)


def incident_for(client, incident_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", incident_id):
        raise NotFound()
    row = client.incident(incident_id)
    if row.get("error") == "NOT_FOUND":
        raise NotFound()
    return check_result(row)


def check_preview(records, expected):
    if expected is None:
        return
    actual = {str(row["name"]): as_evidence(row, "ticket").fingerprint + "|" + timestamp(row["modified"])
              for row in records}
    if expected != actual:
        raise WorkflowConflict("REVIEW_CHANGED")


def report_text(html):
    parser = TicketText()
    parser.feed(html or "")
    parser.close()
    return "".join(parser.parts).strip()


def as_evidence(row, kind):
    if kind == "ticket":
        subtype = row.get(SUBCATEGORY) or ""
        service = service_for(row["ticket_type"], subtype)
        return Evidence(kind, str(row["name"]), row["subject"], report_text(row.get("description")),
                        row["ticket_type"], subtype, unescape(row.get(LOCATION) or ""),
                        parse_datetime(timestamp(row["modified"])), service)
    activity = max(
        [parse_datetime(row["detected_at"])] +
        [parse_datetime(timestamp(member["modified"])) for member in row["members"]]
    )
    return Evidence(kind, row["id"], unescape(row["title"]), unescape(row["description"]),
                    row["category"], row.get("subcategory") or "", unescape(row.get("location") or ""),
                    activity, row["service"])


def pages(read):
    rows = []
    for start in range(0, SNAPSHOT_LIMIT, PAGE_SIZE):
        page = read(start, PAGE_SIZE)
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            return rows, False
    more = read(SNAPSHOT_LIMIT, 1)
    return rows, bool(more)


def candidate_snapshot(client):
    filters = [[OWNER, "is", "set"], [INCIDENT, "is", "not set"], ["status", "in", list(ACTIVE)]]
    reports, reports_truncated = pages(
        lambda start, limit: client.list_tickets(filters, REPORT_FIELDS, start=start, limit=limit))
    incidents, incidents_truncated = pages(lambda start, limit: client.incidents(start, limit, active=1))
    return ([as_evidence(row, "ticket") for row in reports] +
            [as_evidence(row, "incident") for row in incidents]), reports_truncated or incidents_truncated


def rejection_keys(history, query):
    latest = {}
    for row in history:
        if row["source_ticket"] == query.id:
            key = (row["candidate_kind"], row["candidate_id"])
            fingerprints = (row["source_fingerprint"], row["candidate_fingerprint"])
        else:
            key = ("ticket", row["source_ticket"])
            fingerprints = (row["candidate_fingerprint"], row["source_fingerprint"])
        latest.setdefault(key, (row["decision"], fingerprints))
    return {key: values[1] for key, values in latest.items() if values[0] == "reject"}


def review_entry(source, candidate, corpus, reason=""):
    if (source.kind, source.id) == (candidate.kind, candidate.id):
        breakdown = {"version": MATCH_VERSION, "basis": "manual_reference"}
    else:
        candidates = [row for row in corpus if (row.kind, row.id) != (candidate.kind, candidate.id)] + [candidate]
        try:
            breakdown = next(row for row in rank_matches(source, candidates)
                             if (row["kind"], row["id"]) == (candidate.kind, candidate.id))
        except RankingUnavailable:
            breakdown = {"version": MATCH_VERSION, "basis": "manual_without_score"}
    return {
        "source_ticket": source.id, "candidate_kind": candidate.kind, "candidate_id": candidate.id,
        "source_fingerprint": source.fingerprint, "candidate_fingerprint": candidate.fingerprint,
        "reason": reason, "breakdown": breakdown,
    }


def priority_for(row, members, now, changes=None):
    changes = changes or {}
    override = changes.get("override", load_json(row.get("override_data"), None))
    if override is not None:
        if not isinstance(override, dict) or not override.get("expires_at"):
            raise FrappeUnavailable()
        expires_at = parse_datetime(override["expires_at"])
        if expires_at is None or timezone.is_naive(expires_at):
            raise FrappeUnavailable()
        override = {**override, "expires_at": expires_at}
    detected_at = parse_datetime(row.get("detected_at") or "")
    if detected_at is None or timezone.is_naive(detected_at):
        raise FrappeUnavailable()
    reporters = sorted({member[OWNER] for member in members if member.get(OWNER)})
    priority = score_priority(
        severity=changes.get("severity", row["severity"]), service=changes.get("service", row["service"]),
        urgency=changes.get("urgency", row["urgency"]), reporters=reporters,
        detected_at=detected_at, now=now, state=row["state"], override=override,
    )
    return {"reporters": reporters, "priority": priority, "now": now.isoformat()}


def parse_aware_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    parsed = parse_datetime(value.strip())
    if parsed is None or parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt_timezone.utc)


def is_priority_due(row, saved, live, now):
    if row["state"] not in ACTIVE or row.get("active_batch"):
        return False
    if not isinstance(saved, dict):
        return True
    evaluated = parse_aware_datetime(saved.get("as_of"))
    if evaluated is None or now - evaluated > timedelta(minutes=15):
        return True
    override = saved.get("override")
    if override is not None:
        expires_at = parse_aware_datetime(override.get("expires_at")) if isinstance(override, dict) else None
        if expires_at is None or expires_at <= now:
            return True
    detected = parse_aware_datetime(row.get("detected_at"))
    age_floor = saved.get("age_floor")
    if detected is not None:
        hours = (now - detected).total_seconds() / 3600
        if hours >= 96 and age_floor != "High":
            return True
        if hours >= 48 and age_floor not in ("Medium", "High"):
            return True
    return bool(live and saved.get("effective_band") != live.get("effective_band"))


def public_incident(row, now):
    members = row["members"]
    raw_snapshot = row.get("priority_snapshot")
    if raw_snapshot in (None, "", "null"):
        saved = None
    else:
        saved = load_json(raw_snapshot, None)
        if not isinstance(saved, dict):
            raise FrappeUnavailable()
    live = saved if row["state"] == "Resolved" else priority_for(row, members, now)["priority"]
    completed_at = timestamp(row["completed_at"]) if row.get("completed_at") else None
    return {
        "id": row["id"], "title": unescape(row["title"]), "description": unescape(row["description"]),
        "category": row["category"], "state": row["state"], "revision": row["revision"],
        "service": row["service"], "severity": row["severity"], "urgency": row["urgency"],
        "assignee_uuid": row["assignee_uuid"], "assigned_at": row["assigned_at"],
        "detected_at": row["detected_at"], "active_batch": row.get("active_batch"),
        "restored_at": row.get("restored_at"), "completed_at": completed_at,
        "priority": live,
        "saved_priority": saved,
        "priority_due": is_priority_due(row, saved, live, now),
        "tickets": [{"id": member["name"], "title": member["subject"], "status": member["status"]}
                    for member in members],
    }


@api_view(["GET"])
@permission_classes([SupportAccess])
def agents(request):
    return Response([{"id": str(user.uuid), "name": user.get_full_name() or user.email}
                     for user in agent_queryset()])


@api_view(["GET"])
@permission_classes([SupportAccess])
def review_queue(request):
    filters = [[OWNER, "is", "set"], [INCIDENT, "is", "not set"], ["status", "in", list(ACTIVE)]]
    query = validated(ReviewQueueQuery, request.query_params)
    page, size = query["page"], query["page_size"]
    with FrappeClient() as client:
        rows = client.list_tickets(filters, ["name", "subject", "ticket_type", "status"],
                                   start=(page - 1) * size, limit=size + 1)
    return Response({"items": [{"id": row["name"], "title": row["subject"], "category": row["ticket_type"],
                                "status": row["status"]} for row in rows[:size]],
                     "page": page, "has_more": len(rows) > size, "truncated": False})


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def matches(request, ticket_id):
    with FrappeClient() as client:
        source_row = report_for(client, request.user, ticket_id)
        query = as_evidence(source_row, "ticket")
        if request.method == "POST":
            values = validated(Reject, request.data)
            identity, prior = operation(client, request, "reject", values, ticket_id)
            if prior:
                return Response(prior)
            if source_row.get(INCIDENT):
                raise WorkflowConflict("REVIEW_CHANGED")
            name, kind = values["candidate_id"], values["candidate_kind"]
            reports = {ticket_id: source_row["modified"]}
            if kind == "ticket":
                if name == ticket_id:
                    raise ValidationError({"candidate_id": "Choose a different ticket."})
                candidate = report_for(client, request.user, name)
                reports[name] = candidate["modified"]
            else:
                candidate = incident_for(client, name)
            candidate_evidence = as_evidence(candidate, kind)
            if values.get("expected_evidence") is not None:
                expected = {"source": query.fingerprint + "|" + query.activity.isoformat(),
                            "candidate": candidate_evidence.fingerprint + "|" + candidate_evidence.activity.isoformat()}
                if values["expected_evidence"] != expected:
                    raise WorkflowConflict("REVIEW_CHANGED")
            corpus, _ = candidate_snapshot(client)
            rejections = rejection_keys(client.review_history(ticket_id), query)
            available = [item for item in corpus if rejections.get((item.kind, item.id)) !=
                         (query.fingerprint, item.fingerprint)]
            data = {
                "review": review_entry(query, candidate_evidence, available, values["reason"]),
                "reports": reports, "candidate_modified": candidate["modified"],
            }
            return Response(run_command(client, identity, "reject", data))

        search = normalize(validated(MatchQuery, request.query_params)["q"])
        corpus, truncated = candidate_snapshot(client)
        rejections = rejection_keys(client.review_history(ticket_id), query)
        available = [item for item in corpus if rejections.get((item.kind, item.id)) !=
                     (query.fingerprint, item.fingerprint)]
        by_id = {(item.kind, item.id): item for item in available}
        try:
            ranked = rank_matches(query, available)
            pending = False
        except RankingUnavailable:
            pending = True
            ranked = [{"kind": item.kind, "id": item.id, "score": None, "band": None, "components": {},
                       "requires_individual_review": True}
                      for item in available if (item.kind, item.id) != (query.kind, query.id)]
        if search:
            ranked = [row for row in ranked if search in normalize(row["id"]) or
                      search in by_id[row["kind"], row["id"]].text]
        items = []
        for row in ranked[:5]:
            candidate = by_id[row["kind"], row["id"]]
            items.append({**row, "title": candidate.title, "description": candidate.description,
                          "category": candidate.category, "subcategory": candidate.subcategory,
                          "location": candidate.location, "activity_at": candidate.activity.isoformat(),
                          "evidence": candidate.fingerprint + "|" + candidate.activity.isoformat()})
    return Response({"items": items, "version": MATCH_VERSION, "provisional": True,
                     "truncated": truncated, "scoring_pending": pending,
                     "source_evidence": query.fingerprint + "|" + query.activity.isoformat()})


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def incidents(request):
    now = timezone.now()
    with FrappeClient() as client:
        if request.method == "GET":
            filters = validated(IncidentQuery, request.query_params)
            page, size = filters["page"], filters["page_size"]
            rows = client.incidents(
                start=(page - 1) * size, limit=size + 1,
                state=filters.get("state", ""),
                owner=str(filters["owner"]) if filters.get("owner") else "",
                priority=filters.get("priority", ""),
                category=filters.get("category", ""),
            )
            has_more = len(rows) > size
            # Preserve Frappe's global saved_priority sort across pages.
            items = [public_incident(row, now) for row in rows[:size]]
            return Response({"items": items, "page": page, "has_more": has_more, "truncated": False})

        values = validated(NewIncident, request.data)
        identity, prior = operation(client, request, "create", values)
        if prior:
            return Response(prior)
        check_agent(values["assignee_uuid"])
        records = [report_for(client, request.user, name) for name in values["ticket_ids"]]
        check_preview(records, values.get("expected_evidence"))
        evidences = [as_evidence(row, "ticket") for row in records]
        primary = evidences[0]
        details = {field: values[field] for field in ("title", "description", "service", "severity", "urgency")}
        details.update(assignee_uuid=str(values["assignee_uuid"]), category=primary.category,
                       subcategory=primary.subcategory, location=primary.location)
        scoring = priority_for({**details, "detected_at": now.isoformat(), "state": "Open"}, records, now)
        corpus, _ = candidate_snapshot(client) if len(evidences) > 1 else ([], False)
        # Initial member review breakdowns compare each selected ticket against the primary
        # ticket (records[0]) using the full active snapshot and link to incident.name in Frappe.
        data = {
            "details": details, "reports": {row["name"]: row["modified"] for row in records},
            "reviews": [review_entry(evidence, primary, corpus) for evidence in evidences], **scoring,
        }
        return Response(run_command(client, identity, "create", data), status=201)


@api_view(["GET", "PATCH"])
@permission_classes([SupportAccess])
def incident_detail(request, incident_id):
    now = timezone.now()
    with FrappeClient() as client:
        if request.method == "GET":
            return Response(public_incident(incident_for(client, incident_id), now))
        values = dict(validated(UpdateIncident, request.data))
        operational = {"service", "severity", "urgency", "assignee_uuid", "override"}
        action = "update" if (set(values) & operational) else "refresh"
        identity, prior = operation(client, request, action, values, incident_id)
        if prior:
            return Response(prior)
        row = incident_for(client, incident_id)
        revision = values.pop("expected_revision")
        if "assignee_uuid" in values:
            check_agent(values["assignee_uuid"])
            if str(values["assignee_uuid"]) != row["assignee_uuid"] and not values.get("reason"):
                raise ValidationError({"reason": "Explain this reassignment."})
            values["assignee_uuid"] = str(values["assignee_uuid"])
        if values.get("override"):
            override = values["override"]
            values["override"] = {**override, "actor_uuid": str(request.user.uuid),
                                  "expires_at": override["expires_at"].isoformat()}
        data = {"incident_id": incident_id, "expected_revision": revision, "changes": values,
                **priority_for(row, row["members"], now, values)}
        return Response(run_command(client, identity, action, data))


@api_view(["POST"])
@permission_classes([SupportAccess])
def members(request, incident_id):
    values = validated(Membership, request.data)
    now = timezone.now()
    with FrappeClient() as client:
        action = values["action"]
        identity, prior = operation(client, request, action, values, incident_id)
        if prior:
            return Response(prior)
        row = incident_for(client, incident_id)
        records = [report_for(client, request.user, name) for name in values["ticket_ids"]]
        check_preview(records, values.get("expected_evidence"))
        if action == "link":
            prospective = row["members"] + records
        else:
            prospective = [member for member in row["members"] if member["name"] not in values["ticket_ids"]]
        candidate = as_evidence(row, "incident")
        evidences = [as_evidence(record, "ticket") for record in records]
        corpus, _ = candidate_snapshot(client)
        data = {
            "incident_id": incident_id, "expected_revision": values["expected_revision"], "reason": values["reason"],
            "reports": {record["name"]: record["modified"] for record in records},
            "reviews": [review_entry(evidence, candidate, corpus, values["reason"])
                        for evidence in evidences],
            **priority_for(row, prospective, now),
        }
        if action == "unlink":
            from .ticket_priority import FIELDS, evaluate
            data["standalone_scores"] = {}
            for record in records:
                ticket = scoped_ticket(client, request.user, record["name"], FIELDS)
                if ticket["modified"] != record["modified"]:
                    raise WorkflowConflict("STALE_REVISION")
                if ticket["status"] != "Resolved":
                    data["standalone_scores"][ticket["name"]] = evaluate(ticket, now)[1]
        return Response(run_command(client, identity, action, data))


@api_view(["PATCH"])
@permission_classes([SupportAccess])
def classification(request, ticket_id):
    values = validated(Classification, request.data)
    with FrappeClient() as client:
        identity, prior = operation(client, request, "classify", values, ticket_id)
        if prior:
            return Response(prior)
        row = report_for(client, request.user, ticket_id)
        if values["expected_modified"] != parse_datetime(timestamp(row["modified"])):
            raise WorkflowConflict("STALE_REVISION")
        if not client.ticket_types([values["category"]]):
            raise ValidationError({"category": "Select an active ticket type."})
        data = {
            "ticket_id": ticket_id, "expected_revision": values["expected_revision"], "modified": row["modified"],
            "reason": values["reason"], "updates": {
                "ticket_type": values["category"], SUBCATEGORY: values["subcategory"] or "Other",
                LOCATION: escape(values["location"], quote=False),
                OTHER_CATEGORY: escape(values["other_category"], quote=False),
            },
        }
        from .ticket_priority import evaluate, FIELDS
        snapshot = scoped_ticket(client, request.user, ticket_id, FIELDS)
        if snapshot["modified"] != row["modified"]:
            raise WorkflowConflict("STALE_REVISION")
        if snapshot["status"] == "Resolved":
            raise WorkflowConflict("INVALID_TRANSITION")
        _, data["priority"] = evaluate(snapshot | data["updates"], timezone.now())
        return Response(run_command(client, identity, "classify", data))
