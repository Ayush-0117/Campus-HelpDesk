"""Verify roster signup against an isolated native Django and Frappe runtime."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import os
import sys

import requests

from live_http import ORIGIN, ROOT, PASSWORDS, login, send

assert Path(os.environ["FRAPPE_CREDENTIAL_FILE"]).resolve().parents[4].name == "runtime-enrollment-verify"
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

from django.core.management import call_command, CommandError
from accounts.models import CampusEnrollment, User

suffix = uuid4().hex[:10]
student = f"ST-{suffix.upper()}"
staff = f"EMP-{suffix.upper()}"
email = f"fixture-{suffix}@example.com"
staff_email = f"fixture-staff-{suffix}@example.com"
password = "Zebra!Orbit73"
signup = ORIGIN + "/accounts/signup/"

with TemporaryDirectory() as directory:
    roster = Path(directory) / "roster.csv"
    original = f"role,campus_id,email\nStudent,{student},{email}\nStaff,{staff},{staff_email}\n"
    original += "".join(f"Student,ST-{suffix}-{i},row-{suffix}-{i}@example.com\n" for i in range(1003))
    roster.write_text(original)
    call_command("import_campus_roster", roster)
    call_command("import_campus_roster", roster)
    assert CampusEnrollment.objects.filter(roster_verified=True).count() == 1005
    roster.write_text(original + f"Staff,{student},duplicate@example.com\n")
    try:
        call_command("import_campus_roster", roster)
    except CommandError:
        pass
    else:
        raise AssertionError("Duplicate ID accepted across roles")
    assert CampusEnrollment.objects.filter(roster_verified=True).count() == 1005


def guest():
    client = requests.Session()
    client.trust_env = False
    login_page = client.get(ORIGIN + "/accounts/login/?next=%2F", timeout=8)
    assert "/accounts/signup/" in login_page.text and 'href="/admin/"' in login_page.text
    client.get(signup, timeout=8).raise_for_status()
    return client


def post(client, url, data):
    return client.post(url, data=data | {"csrfmiddlewaretoken": client.cookies["csrftoken"]},
                       headers={"Origin": ORIGIN}, timeout=12, allow_redirects=False)


client = guest()
data = {"role": "Student", "campus_id": student.lower(), "email": email.upper(),
        "password": password, "confirm_password": password}
assert client.post(signup, data=data, timeout=8).status_code == 403
for wrong in [{"campus_id": "UNKNOWN"}, {"role": "Staff"}, {"role": "Admin"}, {"email": "other@example.com"},
              {"confirm_password": "Wrong!123"}, {"password": "weak"}]:
    response = post(client, signup, data | wrong)
    assert response.status_code == 200 and 'class="errorlist' in response.text
assert not User.objects.filter(email=email).exists()
with ThreadPoolExecutor(max_workers=2) as pool:
    def register(session):
        return post(session, signup, data | {"is_staff": "1", "is_superuser": "1"}).status_code
    assert sorted(pool.map(register, [client, guest()])) == [200, 302]


def verify(account_email, role):
    account = User.objects.get(email=account_email)
    assert account.check_password(password) and not account.is_staff and not account.is_superuser
    session = guest()
    assert post(session, ORIGIN + "/accounts/login/", {"username": account_email, "password": password}).status_code == 302
    assert send(session, "GET", "me/")["groups"] == [role]
    send(session, "GET", "support/dashboard/", 403)


verify(email, "Student")
assert post(client, signup, data | {"role": "Staff", "campus_id": staff, "email": staff_email}).status_code == 302
verify(staff_email, "Staff")
blocked = guest()
assert post(blocked, ORIGIN + "/accounts/login/", {"username": "admin01@example.com", "password": PASSWORDS["admin01"]}).status_code == 200
send(blocked, "GET", "me/", 403)
assert post(guest(), ORIGIN + "/admin/login/", {"username": email, "password": password}).status_code == 200
admin = login("admin01")
dashboard = admin.get(ORIGIN + "/admin/", timeout=8)
assert dashboard.ok and "unfold/css/styles.css" in dashboard.text and "Campus IT operations at a glance" in dashboard.text
assert "Campus roster" in dashboard.text and "Invite a Student or Staff member" not in dashboard.text
for path in ("campusenrollment/", "user/"):
    assert admin.get(ORIGIN + "/admin/accounts/" + path, timeout=8).ok
assert admin.get(ORIGIN + "/admin/auth/group/", timeout=8).ok
print("1,005-row roster, both signup roles, wrong identity, CSRF, concurrent duplicate denial and Unfold Admin passed.")
