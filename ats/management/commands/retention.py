import datetime
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from ats.models import Application, Office


class Command(BaseCommand):
    help = "List application IDs due for manual retention review. Never deletes."

    def handle(self, **options):
        office = Office.objects.first()
        if not office:
            raise CommandError("Configure organization first.")
        cutoff = timezone.localdate() - datetime.timedelta(days=office.retention_days)
        for key in Application.objects.filter(applied__lte=cutoff).values_list(
            "id", flat=True
        ):
            self.stdout.write(f"/hr/person/{key}/")
