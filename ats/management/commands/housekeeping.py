import sys
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection
from ats.expiry import purge_expired
from ats.models import Application


class Command(BaseCommand):
    help = "Daily upkeep. Erases expired imports, ended sessions and used previews."

    def add_arguments(self, parser):
        parser.add_argument(
            "--erased",
            action="store_true",
            help="After restoring a backup, erase again the application IDs on standard input.",
        )

    def handle(self, *, erased=False, **options):
        if erased:
            again = Application.all_records.filter(pk__in=sys.stdin.read().split())
            self.stdout.write(f"Erased again: {again.count()}")
            again.delete()
        self.stdout.write(f"Expired imports erased: {purge_expired()}")
        call_command("clearsessions")
        # Import previews hold applicant details, so expired ones must not linger.
        if connection.vendor == "postgresql":
            with connection.cursor() as c:
                c.execute("DELETE FROM shared_state WHERE expires < now()")
