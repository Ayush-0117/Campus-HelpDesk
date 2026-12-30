"""Support-only SQL projections within Frappe. All filters are bound values."""
import frappe

from .tickets import require_integration_user


def resolution_activity(days):
    return [frappe.db.sql("""
        SELECT %(day)s AS day,
          (SELECT COUNT(*) FROM `tabHD Ticket` t
            WHERE t.custom_campus_requester_uuid IS NOT NULL
              AND t.creation >= %(start)s AND t.creation < %(end)s) AS reported,
          (SELECT COUNT(DISTINCT e.ticket) FROM `tabCampus Ticket Event` e
            WHERE e.to_status='Resolved' AND e.occurred_at >= %(start)s
              AND e.occurred_at < %(end)s) AS resolved
    """, day, as_dict=True)[0] for day in days]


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
              (SELECT COUNT(DISTINCT batch) FROM `tabCampus Batch Item` WHERE outcome='Failed') AS failed_batches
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
        SELECT t.name AS id, 'ticket' AS kind, t.subject AS title, t.ticket_type AS category, t.status AS state,
          t.raised_by AS requester, i.assignee_uuid AS assignee, t.custom_campus_incident AS incident, 1 AS tickets,
          CASE WHEN i.name IS NULL THEN t.custom_campus_priority ELSE i.priority_snapshot END AS snapshot,
          t.custom_campus_review_state AS review_state, NULL AS active_batch,
          DATE_SUB(t.creation, INTERVAL %(offset_seconds)s SECOND) AS opened
        FROM `tabHD Ticket` t LEFT JOIN `tabCampus Incident` i ON t.custom_campus_incident=i.name
        WHERE t.custom_campus_requester_uuid IS NOT NULL AND t.status IN ('Open','In Progress','Resolved') {standalone}"""
    if not ticket_list:
        source += """
            UNION ALL
            SELECT i.name, 'incident', i.title, i.category, i.state, NULL, i.assignee_uuid, i.name,
              COALESCE(m.total,0), i.priority_snapshot, NULL, i.active_batch,
              CAST(LEFT(REPLACE(i.detected_at,'T',' '),26) AS DATETIME(6))
            FROM `tabCampus Incident` i LEFT JOIN
              (SELECT custom_campus_incident AS id, COUNT(*) AS total FROM `tabHD Ticket`
               WHERE custom_campus_incident IS NOT NULL GROUP BY custom_campus_incident) m ON m.id=i.name
            WHERE i.state IN ('Open','In Progress','Resolving')"""
    filters = ["1=1"]
    for field in ("category", "state", "incident", "assignee", "priority"):
        if options.get(field):
            filters.append(f"{field}=%({field})s")
    if options.get("q"):
        filters.append("(LOCATE(%(q)s,title)>0 OR id=%(q)s)")
    ordering = "FIELD(priority,'Low','Medium','High','Urgent') DESC, raw_score DESC, opened ASC, id ASC, kind ASC"
    if ticket_list and options.get("sort") != "priority":
        ordering = "opened DESC, id DESC"
    if mode == "refresh":
        filters.append("state IN ('Open','In Progress') AND COALESCE(active_batch,'')=''")
        ordering = "evaluated_at ASC, opened ASC, id ASC"
    limit = int(options.get("limit", 21))
    start = int(options.get("start", 0))
    if not 1 <= limit <= 101 or not 0 <= start <= 1000000:
        frappe.throw("Invalid work queue page.")
    rows = frappe.db.sql(f"""
        WITH work AS ({source}), scored AS (
          SELECT id,kind,title,category,state,requester,assignee,incident,tickets,review_state,active_batch,opened,
            JSON_VALUE(snapshot,'$.effective_band') AS priority,
            CAST(JSON_VALUE(snapshot,'$.score') AS DOUBLE) AS raw_score,
            CAST(JSON_VALUE(snapshot,'$.reporter_count') AS UNSIGNED) AS reporters,
            JSON_VALUE(snapshot,'$.as_of') AS evaluated_at FROM work)
        SELECT * FROM scored WHERE {' AND '.join(filters)} ORDER BY {ordering} LIMIT %(limit)s OFFSET %(start)s
    """, {**options, "start": start, "limit": limit}, as_dict=True)
    return {"items": rows}
