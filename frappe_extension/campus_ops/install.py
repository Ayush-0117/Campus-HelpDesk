"""Install Campus workflow fields and retain the original timestamp of M1 tickets."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from campus_ops.tickets import EVENT, OWNER, REVISION, SUBMISSION, TICKET, initial_event


def configure():
    create_custom_fields({TICKET: [{
        "fieldname": REVISION, "fieldtype": "Int", "label": "Campus Revision",
        "insert_after": SUBMISSION, "permlevel": 8, "hidden": 1, "no_copy": 1,
    }, {
        "fieldname": "custom_campus_incident", "fieldtype": "Link", "label": "Campus Incident",
        "options": "Campus Incident", "insert_after": REVISION, "permlevel": 8,
        "hidden": 1, "no_copy": 1, "search_index": 1,
    }, {
        "fieldname": "custom_campus_follow_up_of", "fieldtype": "Link", "label": "Resolved parent ticket",
        "options": TICKET, "permlevel": 8, "hidden": 1, "no_copy": 1, "set_only_once": 1,
    }] + [{
        "fieldname": name, "fieldtype": "Long Text", "label": label, "permlevel": 8, "hidden": 1, "no_copy": 1,
    } for name, label in [("custom_campus_review_state", "Campus review state"), ("custom_campus_triage", "Campus triage"), ("custom_campus_priority", "Campus priority")]],
        "File": [{
            "fieldname": "custom_campus_original_sha256", "fieldtype": "Data",
            "label": "Campus Original SHA-256", "length": 64, "read_only": 1,
            "hidden": 1, "no_copy": 1, "permlevel": 8,
        }],
    }, update=False)
    for fields, name in [
        (["ticket", "sequence"], "campus_ticket_event_sequence"),
        (["ticket", "operation_id"], "campus_ticket_event_operation"),
    ]:
        if not frappe.db.has_index(f"tab{EVENT}", name):
            frappe.db.add_unique(EVENT, fields, constraint_name=name)

    if not frappe.db.has_index("tabCampus Batch Item", "campus_batch_ticket"):
        frappe.db.add_unique("Campus Batch Item", ["batch", "ticket"], constraint_name="campus_batch_ticket")

    for doctype, fields, name in [
        (TICKET, [OWNER, "status", "creation"], "campus_hd_ticket_owner_status_creation"),
        (EVENT, ["to_status", "occurred_at"], "campus_event_status_occurred"),
        ("Campus Incident", ["state", "detected_at"], "campus_incident_state_detected"),
        ("Campus Incident", ["assignee_uuid"], "campus_incident_assignee"),
        ("Campus Batch Item", ["outcome"], "campus_batch_item_outcome"),
        ("Campus Publication", ["kind", "state", "pinned", "published_at"], "campus_pub_kind_state_pin_pub"),
    ]:
        if not frappe.db.has_index(f"tab{doctype}", name):
            frappe.db.add_index(doctype, fields, index_name=name)

    filters = [[OWNER, "is", "set"], [REVISION, "=", 0], ["status", "=", "Open"]]
    for name in frappe.get_all(TICKET, filters=filters, pluck="name"):
        ticket = frappe.get_doc(TICKET, name, for_update=True)
        if ticket.status != "Open" or ticket.get(REVISION) or frappe.db.exists(EVENT, {"ticket": name}):
            continue
        initial_event(ticket)
        frappe.db.set_value(TICKET, name, REVISION, 1, update_modified=False)
