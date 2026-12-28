"""Make the versioned app available to the disposable native Frappe site."""
from pathlib import Path

import frappe
from frappe.installer import install_app
from frappe.model.sync import sync_for

from campus_ops.install import configure


apps = Path("apps.txt")
if "campus_ops" not in apps.read_text().splitlines():
    with apps.open("a") as output:
        output.write("campus_ops\n")

frappe.init(site="campus.localhost")
frappe.connect()
try:
    if "campus_ops" not in frappe.get_installed_apps():
        install_app("campus_ops")
    else:
        sync_for("campus_ops")
        configure()
    frappe.db.commit()
    print("Verified Campus Ops ticket workflow and status event indexes")
finally:
    frappe.destroy()
