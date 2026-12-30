"""Import an authorized registrar export as the signup eligibility roster."""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from accounts.enrollment import CampusIdentityForm
from accounts.models import CampusEnrollment, User


class Command(BaseCommand):
    help = "Import a complete campus roster CSV (role,campus_id,email)."

    def add_arguments(self, parser):
        parser.add_argument("roster", type=Path)

    def handle(self, *args, roster, **options):
        rows, emails = {}, set()
        try:
            with roster.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream, strict=True)
                if reader.fieldnames != ["role", "campus_id", "email"]:
                    raise CommandError("Expected CSV header: role,campus_id,email")
                for row in reader:
                    if None in row or None in row.values():
                        raise CommandError(f"Malformed row {reader.line_num}.")
                    form = CampusIdentityForm({**row, "role": row["role"].strip().title()})
                    if not form.is_valid():
                        raise CommandError(f"Invalid campus identity on row {reader.line_num}.")
                    campus_id, email, role = (form.cleaned_data[key] for key in ("campus_id", "email", "role"))
                    if campus_id in rows or email in emails:
                        raise CommandError(f"Duplicate campus ID or email on row {reader.line_num}.")
                    rows[campus_id] = (role, email)
                    emails.add(email)
        except (OSError, UnicodeError, csv.Error) as error:
            raise CommandError("Could not read roster as UTF-8 CSV.") from error
        if not rows:
            raise CommandError("The roster must have at least one row.")

        try:
            with transaction.atomic():
                existing = {entry.campus_id: entry for entry in CampusEnrollment.objects.select_for_update().order_by("pk")}
                existing_users = {email.lower() for email in User.objects.filter(email__in=emails).values_list("email", flat=True)}
                linked_emails = {entry.email.lower() for entry in existing.values() if entry.enrolled_user_id}
                unlinked_matches = sorted(existing_users - linked_emails)
                new, changed = [], []
                for campus_id, (role, email) in rows.items():
                    entry = existing.get(campus_id)
                    if entry is None:
                        new.append(CampusEnrollment(campus_id=campus_id, role=role, email=email, roster_verified=True))
                    elif (entry.role, entry.email) != (role, email):
                        raise CommandError("A campus ID conflicts with an existing roster entry. No records were imported.")
                for campus_id, entry in existing.items():
                    eligible = campus_id in rows
                    if entry.roster_verified != eligible:
                        entry.roster_verified = eligible
                        changed.append(entry)
                CampusEnrollment.objects.bulk_create(new, batch_size=500)
                CampusEnrollment.objects.bulk_update(changed, ["roster_verified"], batch_size=500)
        except IntegrityError as error:
            raise CommandError("A campus ID or email conflicts with an existing entry. No records were imported.") from error
        for email in unlinked_matches:
            self.stderr.write(self.style.WARNING(f"Roster email already matches an existing account: {email}"))
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(rows)} eligible campus identities."))
