"""Support-only SQL projections within Frappe. All filters are bound values."""
from datetime import datetime, timezone

import frappe

from .tickets import require_integration_user


def utc_iso_sql(expr):
    """Convert an offset-bearing ISO-8601 timestamp string to UTC DATETIME(6) without mysql.time_zone_name."""
    iso_pattern = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?([Zz]|[+-][0-9]{2}:?[0-9]{2})$"
    stripped = f"REGEXP_REPLACE(REPLACE({expr},'T',' '),'([Zz]|[+-][0-9]{{2}}:?[0-9]{{2}})$','')"
    suffix = f"UPPER(REGEXP_SUBSTR({expr},'([Zz]|[+-][0-9]{{2}}:?[0-9]{{2}})$'))"
    offset_mins = (
        f"CASE WHEN {suffix}='Z' THEN 0 "
        f"WHEN {suffix} REGEXP '^[+-](0[0-9]|1[0-4]):?[0-5][0-9]$' THEN "
        f"(IF(LEFT({suffix},1)='-',-1,1))*(CAST(SUBSTRING({suffix},2,2) AS SIGNED)*60+CAST(RIGHT({suffix},2) AS SIGNED)) "
        f"ELSE NULL END"
    )
    return (
        f"CASE WHEN {expr} REGEXP '{iso_pattern}' AND ({offset_mins}) IS NOT NULL "
        f"AND ABS({offset_mins}) <= 840 "
        f"THEN TIMESTAMPADD(MINUTE, -({offset_mins}), CAST({stripped} AS DATETIME(6))) "
        f"ELSE NULL END"
    )


def due_work_sql(now_param="%(utc_now)s"):
    """Shared predicate for refresh eligibility, counting and queue stale indicators."""
    stale_cutoff = f"DATE_SUB({now_param}, INTERVAL 15 MINUTE)"
    floor_48 = f"DATE_SUB({now_param}, INTERVAL 48 HOUR)"
    floor_96 = f"DATE_SUB({now_param}, INTERVAL 96 HOUR)"
    return (
        "state IN ('Open','In Progress') AND COALESCE(active_batch,'')='' AND ("
        "evaluated_at_utc IS NULL "
        f"OR evaluated_at_utc < {stale_cutoff} "
        "OR (kind='ticket' AND COALESCE(incident,'')='' AND COALESCE(review_state,'')='') "
        f"OR (raw_override_expires IS NOT NULL AND raw_override_expires != '' "
        f"AND (override_expires_utc IS NULL OR override_expires_utc <= {now_param})) "
        f"OR (opened IS NOT NULL AND opened <= {floor_48} AND COALESCE(age_floor,'') NOT IN ('Medium','High')) "
        f"OR (opened IS NOT NULL AND opened <= {floor_96} AND COALESCE(age_floor,'') != 'High')"
        ")"
    )


def normalize_utc_now(value):
    if value is None:
        return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")
    if not isinstance(value, str) or not value.strip():
        frappe.throw("Invalid utc_now timestamp.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        frappe.throw("Invalid utc_now timestamp.")
    if parsed.tzinfo is None:
        frappe.throw("Invalid utc_now timestamp.")
    return parsed.astimezone(timezone.utc).replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")


def resolution_activity(days):
    if not days or len(days) > 31:
        frappe.throw("Invalid activity day range.")
    cases = []
    params = {
        "min_start": min(entry["start"] for entry in days),
        "max_end": max(entry["end"] for entry in days),
    }
    for index, entry in enumerate(days):
        params[f"s{index}"] = entry["start"]
        params[f"e{index}"] = entry["end"]
        params[f"d{index}"] = entry["day"]
        cases.append(f"WHEN {{column}} >= %(s{index})s AND {{column}} < %(e{index})s THEN %(d{index})s")
    reported_case = " ".join(clause.format(column="creation") for clause in cases)
    resolved_case = " ".join(clause.format(column="occurred_at") for clause in cases)
    reported = {
        row.day: int(row.reported) for row in frappe.db.sql(f"""
            SELECT day, COUNT(*) AS reported FROM (
              SELECT CASE {reported_case} END AS day
              FROM `tabHD Ticket`
              WHERE custom_campus_requester_uuid IS NOT NULL
                AND creation >= %(min_start)s AND creation < %(max_end)s
            ) bucketed
            WHERE day IS NOT NULL
            GROUP BY day
        """, params, as_dict=True)
    }
    resolved = {
        row.day: int(row.resolved) for row in frappe.db.sql(f"""
            SELECT day, COUNT(DISTINCT ticket) AS resolved FROM (
              SELECT ticket, CASE {resolved_case} END AS day
              FROM `tabCampus Ticket Event`
              WHERE to_status = 'Resolved'
                AND occurred_at >= %(min_start)s AND occurred_at < %(max_end)s
            ) bucketed
            WHERE day IS NOT NULL
            GROUP BY day
        """, params, as_dict=True)
    }
    return [
        {"day": entry["day"], "reported": reported.get(entry["day"], 0), "resolved": resolved.get(entry["day"], 0)}
        for entry in days
    ]


@frappe.whitelist(methods=["POST"])
def dashboard(options):
    require_integration_user()
    mode = options["mode"]
    if mode in ("summary", "admin_summary"):
        counts = frappe.db.sql("""
            SELECT
              (SELECT COUNT(*) FROM `tabHD Ticket` WHERE custom_campus_requester_uuid IS NOT NULL
                AND status='Open') AS open_tickets,
              (SELECT COUNT(*) FROM `tabHD Ticket` WHERE custom_campus_requester_uuid IS NOT NULL
                AND status='In Progress') AS in_progress,
              (SELECT COUNT(*) FROM `tabCampus Incident` WHERE state IN ('Open','In Progress','Resolving')) AS incidents,
              (SELECT COUNT(*) FROM `tabHD Ticket` WHERE custom_campus_requester_uuid IS NOT NULL
                AND COALESCE(custom_campus_incident,'')='' AND status IN ('Open','In Progress')
                AND JSON_VALUE(custom_campus_priority,'$.effective_band')='Urgent') AS urgent_tickets,
              (SELECT COUNT(*) FROM `tabCampus Incident` WHERE state IN ('Open','In Progress','Resolving')
                AND JSON_VALUE(priority_snapshot,'$.effective_band')='Urgent') AS urgent_incidents,
              (SELECT COUNT(*) FROM `tabHD Ticket` WHERE custom_campus_requester_uuid IS NOT NULL
                AND COALESCE(custom_campus_incident,'')='' AND status IN ('Open','In Progress')
                AND custom_campus_review_state='Actionable') AS pending_reviews,
              (SELECT COUNT(*) FROM `tabHD Ticket` WHERE custom_campus_requester_uuid IS NOT NULL
                AND COALESCE(custom_campus_incident,'')='' AND status IN ('Open','In Progress')
                AND COALESCE(custom_campus_review_state,'') IN ('','Pending')) AS scoring_pending,
              (SELECT COUNT(DISTINCT ticket) FROM `tabCampus Ticket Event`
                WHERE to_status='Resolved' AND occurred_at >= %(start_day)s AND occurred_at < %(end_day)s) AS resolved_today,
              (SELECT COUNT(DISTINCT bi.batch) FROM `tabCampus Batch Item` bi
                JOIN `tabCampus Batch` b ON b.name = bi.batch
                WHERE bi.outcome='Failed' AND b.state='Active') AS failed_batches
        """, {key: options[key] for key in ("start_day", "end_day")}, as_dict=True)[0]
        counts["urgent_work"] = counts.pop("urgent_tickets") + counts["urgent_incidents"]
        counts["recent_incidents"] = frappe.db.sql("""
            SELECT name AS id, title, state,
                   JSON_VALUE(priority_snapshot,'$.effective_band') AS priority,
                   CAST(JSON_VALUE(priority_snapshot,'$.reporter_count') AS UNSIGNED) AS reporters
            FROM `tabCampus Incident`
            ORDER BY detected_at DESC, name DESC LIMIT 4
        """, as_dict=True)
        if mode == "admin_summary":
            counts["activity"] = resolution_activity(options["activity_days"])
        return counts
    if mode not in ("tickets", "queue", "refresh"):
        frappe.throw("Unknown dashboard query.")
    ticket_list = mode == "tickets"
    # The only interpolated clauses are constant strings selected by the server.
    standalone = "" if ticket_list else "AND COALESCE(t.custom_campus_incident,'')='' AND t.status!='Resolved'"
    source = f"""
        SELECT t.name AS id, 'ticket' AS kind, t.subject AS title, t.subject AS search_title,
          t.ticket_type AS category, t.status AS state,
          t.raised_by AS requester, i.assignee_uuid AS assignee, t.custom_campus_incident AS incident, 1 AS tickets,
          CASE WHEN i.name IS NULL THEN t.custom_campus_priority ELSE i.priority_snapshot END AS snapshot,
          t.custom_campus_review_state AS review_state, NULL AS active_batch,
          DATE_SUB(t.creation, INTERVAL %(offset_seconds)s SECOND) AS opened,
          t.creation AS raw_opened
        FROM `tabHD Ticket` t LEFT JOIN `tabCampus Incident` i ON t.custom_campus_incident=i.name
        WHERE t.custom_campus_requester_uuid IS NOT NULL AND t.status IN ('Open','In Progress','Resolved') {standalone}"""
    if not ticket_list:
        detected_utc = utc_iso_sql("i.detected_at")
        source += f"""
            UNION ALL
            SELECT i.name, 'incident', i.title,
              REPLACE(REPLACE(REPLACE(i.title,'&lt;','<'),'&gt;','>'),'&amp;','&'),
              i.category, i.state, NULL, i.assignee_uuid, i.name,
              COALESCE(m.total,0), i.priority_snapshot, NULL, i.active_batch,
              {detected_utc},
              i.detected_at
            FROM `tabCampus Incident` i LEFT JOIN
              (SELECT custom_campus_incident AS id, COUNT(*) AS total FROM `tabHD Ticket`
               WHERE custom_campus_incident IS NOT NULL GROUP BY custom_campus_incident) m ON m.id=i.name
            WHERE i.state IN ('Open','In Progress','Resolving')"""
    filters = ["1=1"]
    for field in ("category", "state", "incident", "assignee", "priority"):
        if options.get(field):
            filters.append(f"{field}=%({field})s")
    if options.get("q"):
        filters.append("(LOCATE(%(q)s,search_title)>0 OR id=%(q)s)")
    due_expr = due_work_sql("%(utc_now)s")
    ordering = "FIELD(priority,'Low','Medium','High','Urgent') DESC, raw_score DESC, opened ASC, id ASC, kind ASC"
    if ticket_list and options.get("sort") != "priority":
        ordering = "opened DESC, id DESC"
    if mode == "refresh":
        filters.append(due_expr)
        ordering = "COALESCE(evaluated_at_utc, '1000-01-01 00:00:00') ASC, opened ASC, id ASC, kind ASC"
    limit = int(options.get("limit", 21))
    start = int(options.get("start", 0))
    if not 1 <= limit <= 101 or not 0 <= start <= 1000000:
        frappe.throw("Invalid work queue page.")
    utc_now = normalize_utc_now(options.get("utc_now"))
    query_params = {**options, "utc_now": utc_now, "start": start, "limit": limit}
    evaluated_utc = utc_iso_sql("JSON_VALUE(snapshot,'$.as_of')")
    override_utc = utc_iso_sql("JSON_VALUE(snapshot,'$.override.expires_at')")
    cte = f"""
        WITH work AS ({source}), scored AS (
          SELECT id,kind,title,search_title,category,state,requester,assignee,incident,tickets,review_state,active_batch,opened,raw_opened,
            JSON_VALUE(snapshot,'$.effective_band') AS priority,
            CAST(JSON_VALUE(snapshot,'$.score') AS DOUBLE) AS raw_score,
            CAST(JSON_VALUE(snapshot,'$.reporter_count') AS UNSIGNED) AS reporters,
            JSON_VALUE(snapshot,'$.as_of') AS evaluated_at,
            {evaluated_utc} AS evaluated_at_utc,
            JSON_VALUE(snapshot,'$.age_floor') AS age_floor,
            JSON_VALUE(snapshot,'$.override.expires_at') AS raw_override_expires,
            {override_utc} AS override_expires_utc FROM work)"""
    if mode == "refresh":
        total = int(frappe.db.sql(f"{cte} SELECT COUNT(*) FROM scored WHERE {' AND '.join(filters)}", query_params)[0][0])
        if options.get("count_only"):
            return {"items": [], "total": total}
        rows = frappe.db.sql(f"""
            {cte}
            SELECT id,kind,title,category,state,requester,assignee,incident,tickets,review_state,active_batch,opened,raw_opened,
                   priority,raw_score,reporters,evaluated_at,({due_expr}) AS due
            FROM scored WHERE {' AND '.join(filters)} ORDER BY {ordering} LIMIT %(limit)s OFFSET %(start)s
        """, query_params, as_dict=True)
        return {"items": rows, "total": total}
    rows = frappe.db.sql(f"""
        {cte}
        SELECT id,kind,title,category,state,requester,assignee,incident,tickets,review_state,active_batch,opened,raw_opened,
               priority,raw_score,reporters,evaluated_at,({due_expr}) AS due
        FROM scored WHERE {' AND '.join(filters)} ORDER BY {ordering} LIMIT %(limit)s OFFSET %(start)s
    """, query_params, as_dict=True)
    return {"items": rows}
