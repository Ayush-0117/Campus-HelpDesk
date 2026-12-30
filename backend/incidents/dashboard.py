from datetime import datetime, timedelta, time, timezone as dt_timezone
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.frappe_client import FrappeClient
from core.http import UPSTREAM_DEADLINE
from tickets.catalog import CATEGORIES
from tickets.serializers import StrictSerializer, TextInput
from tickets.views import scoped_ticket
from .matching import RankingUnavailable, rank_matches
from .policy import BANDS
from .ticket_priority import FIELDS, evaluate
from .views import (SupportAccess, as_evidence, candidate_snapshot, incident_for, priority_for, rejection_keys,
                    report_for, run_command, validated)


class QueueQuery(StrictSerializer):
    category = serializers.ChoiceField(choices=CATEGORIES, required=False)
    state = serializers.ChoiceField(choices=("Open", "In Progress", "Resolving", "Resolved"), required=False)
    assignee = serializers.UUIDField(required=False)
    priority = serializers.ChoiceField(choices=BANDS, required=False)
    incident = serializers.RegexField(r"^[A-Za-z0-9_-]{1,140}$", required=False)
    q = TextInput(max_length=140, required=False, allow_blank=True)
    page = serializers.IntegerField(min_value=1, max_value=10000, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    sort = serializers.ChoiceField(choices=("priority", "newest"), required=False)


def parse_aware_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    parsed = parse_datetime(value.strip())
    if parsed is None or parsed.tzinfo is None:
        return None
    return parsed.astimezone(dt_timezone.utc)


def format_opened(row, site_tz):
    raw = row.pop("raw_opened", None) or row.get("opened")
    if not isinstance(raw, str) or not raw.strip():
        return None
    parsed = parse_datetime(raw.strip().replace(" ", "T"))
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=site_tz if row.get("kind") == "ticket" else dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def refresh_page(client, user, now, options):
    rows = client.dashboard({**options, "mode": "refresh", "limit": 5})["items"]
    if not rows:
        return {"refreshed": 0, "remaining": 0}
    needs_snapshot = any(item["kind"] == "ticket" for item in rows)
    corpus, truncated = candidate_snapshot(client) if needs_snapshot else ([], False)
    updated = 0
    for idx, item in enumerate(rows):
        deadline = UPSTREAM_DEADLINE.get()
        if deadline is not None and deadline - monotonic() < 4:
            return {"refreshed": updated, "remaining": len(rows) - idx}
        if item["kind"] == "incident":
            record = incident_for(client, item["id"])
            action = "refresh"
            data = {"incident_id": item["id"], "expected_revision": record["revision"], "changes": {},
                    **priority_for(record, record["members"], now)}
        else:
            row = scoped_ticket(client, user, item["id"], FIELDS)
            evidence = as_evidence(report_for(client, user, item["id"]), "ticket")
            rejected = rejection_keys(client.review_history(item["id"]), evidence)
            candidates = [c for c in corpus if rejected.get((c.kind,c.id)) != (evidence.fingerprint,c.fingerprint)]
            try:
                matches = rank_matches(evidence, candidates)
                actionable = any(m["band"] != "keep_separate" or m["requires_individual_review"] for m in matches)
                review = "Actionable" if actionable else ("Pending" if truncated else "Independent")
            except RankingUnavailable:
                review = "Pending"
            triage, score = evaluate(row, now)
            action = "ticket_priority"
            data = {"ticket_id": item["id"], "expected_revision": row["custom_campus_revision"],
                    "modified": row["modified"], "triage": triage, "priority": score, "reason": "Queue refresh",
                    "review_state": review}
        from core.errors import WorkflowConflict
        try:
            run_command(client, (str(user.uuid), str(uuid4()), "queue-refresh"), action, data)
        except WorkflowConflict:
            continue
        updated += 1
    return {"refreshed": updated, "remaining": 0}


def activity_days(midnight, site_tz):
    days = []
    for offset in range(-6, 1):
        start = midnight + timedelta(days=offset)
        end = start + timedelta(days=1)
        days.append({
            "day": start.date().isoformat(),
            "start": start.astimezone(site_tz).replace(tzinfo=None).isoformat(" "),
            "end": end.astimezone(site_tz).replace(tzinfo=None).isoformat(" "),
        })
    return days


@api_view(["GET", "POST"])
@permission_classes([SupportAccess])
def dashboard(request, mode):
    from rest_framework.exceptions import MethodNotAllowed
    if (mode == "refresh") != (request.method == "POST"):
        raise MethodNotAllowed(request.method)
    now = timezone.now()
    site_tz = ZoneInfo(settings.FRAPPE_TIME_ZONE)
    midnight = datetime.combine(now.astimezone(ZoneInfo("Asia/Kolkata")).date(), time(), ZoneInfo("Asia/Kolkata"))
    options = {"mode": mode, "offset_seconds": int(now.astimezone(site_tz).utcoffset().total_seconds())}
    with FrappeClient() as client:
        if mode in ("summary", "admin_summary"):
            for key, value in (("start_day", midnight), ("end_day", midnight+timedelta(days=1))):
                options[key] = value.astimezone(site_tz).replace(tzinfo=None).isoformat(" ")
            if mode == "admin_summary":
                options["activity_days"] = activity_days(midnight, site_tz)
            return Response({**client.dashboard(options), "as_of": now.isoformat(), "timezone": "Asia/Kolkata"})
        if mode == "refresh":
            return Response(refresh_page(client, request.user, now, options))
        values = validated(QueueQuery, request.query_params)
        if "assignee" in values:
            values["assignee"] = str(values["assignee"])
        size = values.pop("page_size")
        start = (values.pop("page")-1)*size
        rows = client.dashboard({**options, **values, "start":start, "limit":size+1})["items"]
        for row in rows:
            row["id"] = str(row["id"])
            row["opened"] = format_opened(row, site_tz)
            evaluated = parse_aware_datetime(row.get("evaluated_at"))
            row["stale"] = evaluated is None or now - evaluated > timedelta(minutes=15)
        return Response({"items":rows[:size], "has_more":len(rows)>size, "as_of":now.isoformat()})
