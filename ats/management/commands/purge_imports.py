from django.core.management.base import BaseCommand
from ats.expiry import purge_expired


class Command(BaseCommand):
    help = "Delete only imported applications whose policy deadlines have passed."

    def handle(self, **options):
        self.stdout.write(f"Expired imports erased: {purge_expired()}")
