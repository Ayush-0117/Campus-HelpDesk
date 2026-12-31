import json
import os
from pathlib import Path
import secrets
import stat
from tempfile import NamedTemporaryFile

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from config.settings import config


DEMO_ACCOUNTS = {
    "student01": ("Student One", "Student"),
    "student02": ("Student Two", "Student"),
    "staff01": ("Campus Staff", "Staff"),
    "support01": ("Campus Support", "Support"),
    "admin01": ("Campus Admin", "Admin"),
}
DEMO_PASSWORD = "CampusDemo2026!"


class Command(BaseCommand):
    help = "Create fictional local demo accounts with credentials in a private file."

    def add_arguments(self, parser):
        parser.add_argument("credentials_file", type=Path)
        parser.add_argument("--simple-passwords", action="store_true")

    def handle(self, *args, credentials_file, simple_passwords, **options):
        bind_ip = config("CAMPUS_BIND_IP", "127.0.0.1")
        if simple_passwords and bind_ip not in ("127.0.0.1", "::1", ""):
            self.stderr.write(self.style.WARNING(
                "WARNING: --simple-passwords is active while CAMPUS_BIND_IP is non-loopback "
                f"({bind_ip}). Use fictional data on a trusted private network only."
            ))
        if credentials_file.is_symlink():
            raise CommandError("Use a regular private credential file.")
        if credentials_file.exists():
            if not credentials_file.is_file() or stat.S_IMODE(credentials_file.stat().st_mode) != 0o600:
                raise CommandError("The credential file must have mode 0600.")
            saved = json.loads(credentials_file.read_text())
        else:
            saved = {}
        passwords = {
            name: saved.get(name) or (DEMO_PASSWORD if simple_passwords else secrets.token_urlsafe(24))
            for name in DEMO_ACCOUNTS
        }

        with transaction.atomic():
            for name, (display_name, role) in DEMO_ACCOUNTS.items():
                email = f"{name}@example.com"
                admin = role == "Admin"
                password = passwords[name]
                user = User.objects.filter(email=email).first()
                if user is not None:
                    if name not in saved:
                        raise CommandError(f"Existing account {email} has no seed record. It was preserved.")
                    # An administrator may have deactivated, reassigned or changed this account's password.
                    continue
                user = User.objects.create_user(
                    email, password, first_name=display_name,
                    department={"student01": "Engineering", "student02": "Arts", "staff01": "Arts"}.get(name, ""), is_staff=admin, is_superuser=admin,
                )
                user.groups.add(Group.objects.get(name=role))
        if saved != passwords:
            with NamedTemporaryFile(mode="w", dir=credentials_file.parent, delete=False) as output:
                json.dump(passwords, output, indent=2)
            os.replace(output.name, credentials_file)
        self.stdout.write("Fictional demo accounts ready. Read the credential file locally.")
