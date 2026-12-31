"""Serialize private file creation with other uploads to the same HD Ticket."""
import hashlib
import os
from pathlib import Path
import re

import frappe
from frappe.utils.file_manager import get_content_hash

from .tickets import load_ticket, require_integration_user

SHA256_FIELD = "custom_campus_original_sha256"


def _register_orphan_cleanup(file_path, *, content_hash, file_url, doc_name):
    private_dir = Path(frappe.get_site_path("private", "files")).resolve()
    target = Path(file_path).resolve() if file_path else None
    if not target or not target.is_relative_to(private_dir):
        return

    def cleanup():
        try:
            if frappe.db.exists("File", {"file_url": file_url, "name": ["!=", doc_name]}):
                return
            if frappe.db.exists("File", {"content_hash": content_hash, "is_private": 1, "name": ["!=", doc_name]}):
                return
            if target.is_file():
                os.remove(target)
        except Exception:
            pass

    frappe.db.after_rollback.add(cleanup)


@frappe.whitelist(methods=["POST"])
def attach(ticket_id, filename, original_sha256=""):
    require_integration_user()
    ticket = load_ticket(ticket_id, for_update=True)
    prefix = hashlib.sha256(ticket_id.encode()).hexdigest()[:16]
    uuid_pattern = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
    matches = re.fullmatch(rf"campus-{prefix}-({uuid_pattern})\.(jpg|png|webp)", filename)
    uploaded = frappe.request.files.get("file")
    if not matches or not uploaded or (original_sha256 and not re.fullmatch(r"[0-9a-f]{64}", original_sha256)):
        frappe.throw("Invalid evidence request.")
    content = uploaded.stream.read(5 * 1024 * 1024 + 1)
    if not content or len(content) > 5 * 1024 * 1024:
        frappe.throw("Invalid evidence size.")
    files = frappe.db.get_values(
        "File",
        {"attached_to_doctype": "HD Ticket", "attached_to_name": ticket.name, "is_private": 1,
         "file_name": ["like", f"campus-{prefix}-%"]},
        ["name", "file_name", "file_size", "content_hash", SHA256_FIELD],
        as_dict=True, for_update=True,
    )
    stem = filename.rsplit(".", 1)[0]
    for row in files:
        if row.file_name.rsplit(".", 1)[0] == stem:
            saved_sha = row.get(SHA256_FIELD)
            matches_bytes = (saved_sha == original_sha256) if (saved_sha and original_sha256) else (
                row.content_hash == get_content_hash(content)
            )
            if row.file_name != filename or not matches_bytes:
                return {"error": "IDEMPOTENCY_CONFLICT"}
            return {"name": row.name, "file_name": row.file_name, "file_size": row.file_size, "replayed": True}
    if len(files) >= 5:
        return {"error": "IMAGE_LIMIT"}
    if ticket.status == "Resolved":
        return {"error": "INVALID_STATE"}
    content_hash = get_content_hash(content)
    already_shared = bool(frappe.db.exists("File", {"content_hash": content_hash, "is_private": 1}))
    doc = frappe.get_doc(
        doctype="File", file_name=filename, content=content, attached_to_doctype="HD Ticket",
        attached_to_name=ticket.name, is_private=1, **{SHA256_FIELD: original_sha256 or None},
    ).insert(ignore_permissions=True)
    if not already_shared:
        _register_orphan_cleanup(
            doc.get_full_path(),
            content_hash=doc.content_hash or content_hash,
            file_url=doc.file_url,
            doc_name=doc.name,
        )
    return {"name": doc.name, "file_name": doc.file_name, "file_size": doc.file_size, "replayed": False}
