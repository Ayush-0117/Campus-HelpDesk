"""Apply M1 custom fields with Frappe's supported Custom Field API."""
from pathlib import Path
import sys

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from tickets.catalog import CATEGORIES, DIGEST, LOCATION, OTHER_CATEGORY, OWNER, SUBCATEGORY, SUBMISSION


def configure():
    fields = [
        dict(fieldname=OWNER, label="Campus Requester UUID", length=36, search_index=1, set_only_once=1),
        dict(fieldname=SUBMISSION, label="Campus Submission Key", length=73, unique=1, set_only_once=1),
        dict(fieldname=DIGEST, label="Campus Payload Digest", length=64, set_only_once=1),
        dict(fieldname=SUBCATEGORY, label="Campus Subcategory", length=100),
        dict(fieldname=LOCATION, label="Campus Location", length=140),
        dict(fieldname=OTHER_CATEGORY, label="Campus Other Category", length=100),
    ]
    after = "ticket_type"
    for field in fields:
        field.update(fieldtype="Data", insert_after=after, permlevel=8, hidden=1, no_copy=1)
        after = field["fieldname"]
    create_custom_fields({"HD Ticket": fields}, update=False)
    metadata = frappe.get_meta("HD Ticket")
    for expected in fields:
        field = metadata.get_field(expected["fieldname"])
        if not field or any(
            field.get(key) != expected.get(key, default)
            for key, default in (
                ("fieldtype", "Data"), ("permlevel", 8), ("hidden", 1), ("no_copy", 1),
                ("length", 0), ("unique", 0), ("set_only_once", 0), ("search_index", 0),
            )
        ):
            raise ValueError(f"Review existing custom field {expected['fieldname']}")
    if not frappe.db.get_column_index("tabHD Ticket", SUBMISSION, unique=True):
        raise ValueError("The Campus submission key is missing its MariaDB unique index.")
    for name in CATEGORIES:
        if not frappe.db.exists("HD Ticket Type", name):
            frappe.get_doc(doctype="HD Ticket Type", name=name).insert()
    frappe.db.commit()


if __name__ == "__main__":
    frappe.init(site="campus.localhost")
    frappe.connect()
    try:
        configure()
        print("Verified Campus ticket fields and categories")
    finally:
        frappe.destroy()
