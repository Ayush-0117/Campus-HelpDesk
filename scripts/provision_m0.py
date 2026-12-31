"""Provision the dedicated Helpdesk Agent on a disposable M0 site only."""
import os
from pathlib import Path
import stat
from tempfile import NamedTemporaryFile

import frappe
from frappe.core.doctype.user.user import generate_keys
from frappe.installer import update_site_config
from frappe.utils import get_system_timezone

USER = os.environ.get("CAMPUS_API_USER", "campus-api@example.com").strip() or "campus-api@example.com"
SITE = "campus.localhost"


def read_private(target):
    if target.is_symlink() or (target.exists() and (
        not target.is_file() or target.stat().st_uid != os.getuid()
        or stat.S_IMODE(target.stat().st_mode) != 0o600
    )):
        raise ValueError("Expected a private, owner-only m0.env file")
    return target.read_text() if target.exists() else None


def save_private(target, credentials):
    fd = os.open(target, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write(credentials)


def export_for_django(directory, credentials):
    target = directory / "m0.env"
    existing = read_private(target)
    if existing is None:
        save_private(target, credentials)
    elif existing != credentials:
        raise ValueError("Django integration credentials differ from the site's Agent. Review them before replacing.")
    timezone = frappe.db.get_single_value("System Settings", "time_zone") or get_system_timezone() or "UTC"
    with NamedTemporaryFile("w", dir=directory, delete=False) as out:
        out.write(timezone + "\n")
    os.replace(out.name, directory / "timezone")


def provision():
    target = Path(SITE, "private", "m0.env")
    saved_credentials = read_private(target)
    if not frappe.db.exists("User", USER):
        if saved_credentials is not None:
            raise ValueError("Private credentials exist without their Frappe account. Review the site.")
        frappe.get_doc(dict(doctype="User", email=USER, first_name="Campus Integration",
                            send_welcome_email=0, roles=[{"role": "Agent"}])).insert()
    frappe.clear_cache(user=USER)
    roles = set(frappe.get_roles(USER))
    if "Agent" not in roles or roles - {"Agent", "All", "Guest", "Desk User"}:
        raise ValueError("Unexpected integration roles. Inspect the account before continuing.")
    for right in ("read", "create", "write", "delete"):
        if bool(frappe.has_permission("HD Ticket", right, user=USER)) != (right != "delete"):
            raise ValueError(f"Unexpected document permission for {right}")
    account = frappe.get_doc("User", USER)
    if not account.enabled:
        raise ValueError("The integration account is disabled")
    if not account.api_key:
        if saved_credentials is not None:
            raise ValueError("The integration account key is missing. Review the existing credentials.")
        generate_keys(USER)
        account.reload()
    secret = account.get_password("api_secret")
    credentials = f"FRAPPE_API_KEY={account.api_key}\nFRAPPE_API_SECRET={secret}\n"
    if saved_credentials is not None and saved_credentials != credentials:
        raise ValueError("Private credentials changed. Review before replacing them.")
    # Commit the account first. A retry can reread its key if file creation fails.
    frappe.db.commit()
    if frappe.conf.get("campus_api_user") != USER:
        update_site_config("campus_api_user", USER)
    if saved_credentials is None:
        save_private(target, credentials)
    if handoff := os.environ.get("CAMPUS_FRAPPE_HANDOFF"):
        export_for_django(Path(handoff), credentials)
    print("Verified dedicated Agent with HD Ticket read/create/write and no delete")


if __name__ == "__main__":
    frappe.init(site=SITE, sites_path=str(Path.cwd()))
    frappe.connect()
    try:
        provision()
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        frappe.destroy()
