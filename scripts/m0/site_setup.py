"""Bootstrap the disposable TCP-only M0 site in a local Bench layout."""
from configparser import ConfigParser
from pathlib import Path
import os

import frappe
from frappe.config import get_site_config
from frappe.installer import _new_site, install_app
import helpdesk
import pymysql
import telephony

project = Path(__file__).resolve().parents[2]
config = dict(line.split("=", 1) for line in (project / ".env").read_text().splitlines()
              if "=" in line and not line.startswith("#"))
admin = ConfigParser()
admin.read("native.cnf")
server = dict(host="127.0.0.1", port=13306)
admin_password = admin["client"]["password"]

versions = {"frappe": frappe.__version__, "helpdesk": helpdesk.__version__, "telephony": telephony.__version__}
if versions != {"frappe": "16.68.0", "helpdesk": "16.4.0", "telephony": "0.0.1"}:
    raise RuntimeError("Unexpected M0 app versions")
print("M0 app versions", versions)

site = "campus.localhost"
sites = Path("bench/sites")
site_path = sites / site
if site_path.exists() and not (site_path / "site_config.json").is_file():
    raise RuntimeError("Existing M0 site is missing its configuration. Inspect it privately.")
effective = get_site_config(sites_path=str(sites), site_path=str(site_path) if site_path.exists() else None)
redis = "redis://127.0.0.1:16379"
for key, value in {
    "db_host": server["host"], "db_port": server["port"], "db_type": "mariadb", "mute_emails": 1,
    "redis_queue": redis, "redis_cache": redis, "redis_socketio": redis,
}.items():
    if effective.get(key) != value:
        raise RuntimeError(f"Unexpected M0 setting {key}. Inspect site configuration privately.")
if effective.db_socket or "campus_auth" in (effective.db_name, effective.db_user):
    raise RuntimeError("Expected a separate Frappe database and account on local TCP")

with pymysql.connect(**server, user="m0setup", password=admin_password) as db:
    with db.cursor() as cursor:
        cursor.execute("CREATE DATABASE IF NOT EXISTS campus_auth CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute("CREATE USER IF NOT EXISTS 'campus_auth'@'127.0.0.1' IDENTIFIED BY %s", (config["DB_PASSWORD"],))
        cursor.execute(r"GRANT ALL ON `campus\_auth`.* TO 'campus_auth'@'127.0.0.1'")

os.chdir(sites)
if not Path(site).exists():
    frappe.init(site, new_site=True)
    # Same installer as bench new-site, without sending passwords in process arguments.
    _new_site(None, site, db_root_username="m0setup", db_root_password=admin_password,
              admin_password=config["FRAPPE_ADMIN_PASSWORD"], db_type="mariadb",
              db_host=server["host"], db_port=server["port"], mariadb_user_host_login_scope=server["host"])
    frappe.destroy()

frappe.init(site)
try:
    if frappe.conf.db_name == "campus_auth" or frappe.conf.db_user == "campus_auth":
        raise RuntimeError("Expected a dedicated Frappe database and account")
    frappe.connect()
    for app in ("telephony", "helpdesk"):
        if app not in frappe.get_installed_apps():
            install_app(app)
    installed = frappe.get_installed_apps()
    if set(installed) - {"campus_ops"} != set(versions):
        raise RuntimeError("Unexpected installed apps for the disposable M0 site")
    print("Installed apps", installed)
    # Test DB access directly with each DB identity. Never read ticket tables from Django.
    for username, password, own, other in [
        ("campus_auth", config["DB_PASSWORD"], "campus_auth", frappe.conf.db_name),
        (frappe.conf.db_user, frappe.conf.db_password, frappe.conf.db_name, "campus_auth"),
    ]:
        with pymysql.connect(**server, user=username, password=password, database=own) as db:
            try:
                db.select_db(other)
            except pymysql.err.OperationalError as exc:
                if exc.args[0] != 1044:
                    raise
            else:
                raise RuntimeError("Cross-database access was allowed")
    print("Both cross-database checks denied (1044)")
finally:
    frappe.destroy()
