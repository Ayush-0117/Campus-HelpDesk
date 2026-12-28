"""Run with the Bench Python interpreter from the sites directory."""
from pathlib import Path
import sys

import frappe

STATUSES = {
    "Open": "Open",
    "Resolved": "Resolved",
    "In Progress": "Open",
    "Replied": "Paused",
    "Closed": "Resolved",
}


def inspect_site():
    for kind in ("HD Ticket", "HD Ticket Type", "HD Ticket Status", "HD Settings"):
        meta = frappe.get_meta(kind)
        print(kind, "naming:", meta.autoname)
        for field in meta.fields:
            if field.reqd or "status" in field.fieldname or field.fieldname in (
                "subject", "description", "raised_by", "ticket_type", "contact", "enabled", "category"
            ):
                print(field.fieldname, field.fieldtype, field.options, "required:", field.reqd)
    print(frappe.get_all("HD Ticket Status", fields=["name", "label_agent", "category", "enabled"]))


def configure():
    ticket = frappe.get_meta("HD Ticket")
    for name, fieldtype, options in (
        ("subject", "Data", None),
        ("description", "Text Editor", None),
        ("raised_by", "Data", "Email"),
        ("status", "Link", "HD Ticket Status"),
        ("ticket_type", "Link", "HD Ticket Type"),
        ("contact", "Link", "Contact"),
    ):
        field = ticket.get_field(name)
        if not field or field.fieldtype != fieldtype or (options and field.options != options):
            raise ValueError(f"Review installed {name} mapping")
    if ticket.get_field("contact").reqd:
        raise ValueError("Review required contact mapping")
    settings = frappe.get_single("HD Settings")
    defaults = [f.fieldname for f in settings.meta.fields if f.options == "HD Ticket Status"
                and f.fieldname in ("default_ticket_status", "default_status")]
    if len(defaults) != 1:
        raise ValueError("Review the installed default status field")
    for sla in frappe.get_all("HD Service Level Agreement", filters={"enabled": 1},
                              pluck="default_ticket_status"):
        if sla and sla != "Open":
            raise ValueError("An enabled SLA overrides the Open creation default. Review its settings.")
    for label, category in STATUSES.items():
        name = frappe.db.get_value("HD Ticket Status", {"label_agent": label}, "name")
        if not name and label == "In Progress":
            name = frappe.get_doc(dict(doctype="HD Ticket Status", label_agent=label,
                                       enabled=1, category=category)).insert().name
        if name != label:
            raise ValueError(f"Review status ID for {label}")
        status = frappe.get_doc("HD Ticket Status", name)
        if status.category != category:
            raise ValueError(f"Review category for {label}")
        if not status.enabled:
            if label in ("Replied", "Closed"):
                raise ValueError(f"Review disabled built-in status {label}")
            status.enabled = 1
            status.save()
    if settings.get(defaults[0]) != "Open":
        settings.set(defaults[0], "Open")
        settings.save()
    naming = frappe.get_meta("HD Ticket Type").autoname or ""
    if naming.lower() != "prompt" and not naming.startswith("field:"):
        raise ValueError("Review installed type naming")
    name_field = "name" if naming.lower() == "prompt" else naming[6:]
    for category in ("Academic Systems", "Campus Network"):
        if not frappe.db.exists("HD Ticket Type", category):
            frappe.get_doc({"doctype": "HD Ticket Type", name_field: category}).insert()
        if not frappe.db.exists("HD Ticket Type", category):
            raise ValueError("Unexpected ticket type ID")
    frappe.db.commit()


if __name__ == "__main__":
    frappe.init(site="campus.localhost", sites_path=str(Path.cwd()))
    frappe.connect()
    try:
        inspect_site()
        if sys.argv[1:] == ["--apply"]:
            configure()
            inspect_site()
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
