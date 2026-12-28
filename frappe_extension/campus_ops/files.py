"""Serialize private file creation with other uploads to the same HD Ticket."""
import hashlib
import re

import frappe
from frappe.utils.file_manager import get_content_hash

from .tickets import load_ticket, require_integration_user


@frappe.whitelist(methods=["POST"])
def attach(ticket_id, filename):
    require_integration_user()
    ticket = load_ticket(ticket_id, for_update=True)
    prefix = hashlib.sha256(ticket_id.encode()).hexdigest()[:16]
    matches = re.fullmatch(rf"campus-{prefix}-([0-9a-f-]{{36}})\.(jpg|png|webp)", filename)
    uploaded = frappe.request.files.get("file")
    if not matches or not uploaded:
        frappe.throw("Invalid evidence request.")
    content = uploaded.stream.read(5 * 1024 * 1024 + 1)
    if not content or len(content) > 5 * 1024 * 1024:
        frappe.throw("Invalid evidence size.")
    files = frappe.db.get_values("File", {"attached_to_doctype": "HD Ticket", "attached_to_name": ticket.name,
                                 "is_private": 1}, ["name", "file_name", "file_size", "content_hash"], as_dict=True,
                                 for_update=True)
    stem = filename.rsplit(".", 1)[0]
    for row in files:
        if row.file_name.rsplit(".", 1)[0] == stem:
            if row.file_name != filename or row.content_hash != get_content_hash(content):
                return {"error": "IDEMPOTENCY_CONFLICT"}
            return {"name": row.name, "file_name": row.file_name, "file_size": row.file_size, "replayed": True}
    if len(files) >= 5:
        return {"error": "IMAGE_LIMIT"}
    doc = frappe.get_doc(doctype="File", file_name=filename, content=content, attached_to_doctype="HD Ticket",
                         attached_to_name=ticket.name, is_private=1).insert(ignore_permissions=True)
    return {"name": doc.name, "file_name": doc.file_name, "file_size": doc.file_size, "replayed": False}
