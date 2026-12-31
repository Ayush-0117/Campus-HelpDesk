from datetime import datetime, timedelta, time, timezone as dt_timezone
from html import unescape
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from core.errors import FrappeTimeout, FrappeUnavailable, WorkflowConflict
from core.frappe_client import FrappeClient
from core.http import UPSTREAM_DEADLINE
from tickets.catalog import CATEGORIES
from tickets.serializers import StrictSerializer, TextInput
from tickets.views import scoped_ticket
from .matching import RankingUnavailable, rank_matches
from .policy import BANDS
from .ticket_priority import FIELDS, evaluate
from .views import (REPORT_FIELDS, SupportAccess, as_evidence, candidate_snapshot, incident_for,
                    parse_aware_datetime, priority_for, rejection_keys, run_command, validated)

REFRESH_TICKET_FIELDS = list(dict.fromkeys(FIELDS + REPORT_FIELDS))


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
    utc_now = options.get("utc_now") or now.astimezone(dt_timezone.utc).isoformat(timespec="microseconds")
    query_options = {**options, "utc_now": utc_now}
    payload = client.dashboard({**query_options, "mode": "refresh", "limit": 6})
    fetched = payload["items"]
    has_more = len(fetched) > 5
    rows = fetched[:5]
    total = payload.get("total")
    def estimate_remaining(done, idx=None):
        if isinstance(total, int) and not isinstance(total, bool):
            return max(0, total - done)
        left = len(rows) - idx if idx is not None else 0
        return left + (1 if has_more else 0)
    def recount_or_estimate(done, idx=None, *, force_estimate=False):
        if not force_estimate:
            deadline = UPSTREAM_DEADLINE.get()
            if deadline is None or deadline - monotonic() >= 2.5:
                try:
                    counted = client.dashboard({**query_options, "mode": "refresh", "limit": 1, "count_only": True})
                    actual = counted.get("total")
                    if isinstance(actual, int) and not isinstance(actual, bool) and actual >= 0:
                        return {"refreshed": done, "remaining": actual, "remaining_estimated": False}
                except (FrappeUnavailable, FrappeTimeout):
                    pass
        return {"refreshed": done, "remaining": estimate_remaining(done, idx), "remaining_estimated": True}
    if not rows:
        return {"refreshed": 0, "remaining": 0, "remaining_estimated": False}
    needs_snapshot = any(item["kind"] == "ticket" for item in rows)
    corpus, truncated = candidate_snapshot(client) if needs_snapshot else ([], False)
    updated = 0
    for idx, item in enumerate(rows):
        deadline = UPSTREAM_DEADLINE.get()
        if deadline is not None and deadline - monotonic() < 4:
            return recount_or_estimate(updated, idx, force_estimate=True)
        if item["kind"] == "incident":
            record = incident_for(client, item["id"])
            action = "refresh"
            data = {"incident_id": item["id"], "expected_revision": record["revision"], "changes": {},
                    **priority_for(record, record["members"], now)}
        else:
            row = scoped_ticket(client, user, item["id"], REFRESH_TICKET_FIELDS)
            evidence = as_evidence(row, "ticket")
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
        try:
            run_command(client, (str(user.uuid), str(uuid4()), "queue-refresh"), action, data)
        except WorkflowConflict:
            continue
        updated += 1
    return recount_or_estimate(updated)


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
    # offset_seconds assumes a non-DST site timezone (e.g. UTC, Asia/Kolkata).
    utc_now = now.astimezone(dt_timezone.utc).isoformat(timespec="microseconds")
    options = {"mode": mode, "offset_seconds": int(now.astimezone(site_tz).utcoffset().total_seconds()), "utc_now": utc_now}
    with FrappeClient() as client:
        if mode in ("summary", "admin_summary"):
            for key, value in (("start_day", midnight), ("end_day", midnight+timedelta(days=1))):
                options[key] = value.astimezone(site_tz).replace(tzinfo=None).isoformat(" ")
            if mode == "admin_summary":
                options["activity_days"] = activity_days(midnight, site_tz)
            data = client.dashboard(options)
            for item in data.get("recent_incidents") or ():
                if isinstance(item.get("title"), str):
                    item["title"] = unescape(item["title"])
            return Response({**data, "as_of": now.isoformat(), "timezone": "Asia/Kolkata"})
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
            if row.get("kind") == "incident" and isinstance(row.get("title"), str):
                row["title"] = unescape(row["title"])
            row["opened"] = format_opened(row, site_tz)
            evaluated = parse_aware_datetime(row.get("evaluated_at"))
            due = row.pop("due", None)
            row["stale"] = bool(due) if due is not None else (evaluated is None or now - evaluated > timedelta(minutes=15))
        return Response({"items":rows[:size], "has_more":len(rows)>size, "as_of":now.isoformat()})
