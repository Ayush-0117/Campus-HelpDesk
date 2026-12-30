from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import APIException

from core.health import check_dependencies


class Command(BaseCommand):
    help = "Verify Django database and Frappe connectivity from the application container."

    def handle(self, *args, **options):
        try:
            check_dependencies()
        except APIException as error:
            raise CommandError(error.default_detail) from None
        self.stdout.write("Django database, configured cache and Frappe are ready.")
