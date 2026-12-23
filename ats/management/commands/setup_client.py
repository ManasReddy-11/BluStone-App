from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from ats.models import Office
from ats.team import new_member, password_link


class Command(BaseCommand):
    help = "Prepare an empty workspace for one company and print its administrator's one-time link."

    def add_arguments(self, parser):
        parser.add_argument("--company", required=True)
        parser.add_argument("--email", required=True)

    @transaction.atomic
    def handle(self, *, company, email, **options):
        if Office.objects.exists() or User.objects.exists():
            raise CommandError("This workspace is already set up.")
        email = email.strip().lower()
        office = Office(name=company.strip(), contact=email)
        try:
            # The administrator adds the location and approves the details after signing in.
            office.full_clean(exclude=["location"])
        except ValidationError as e:
            raise CommandError("; ".join(e.messages)) from None
        office.save()
        self.stdout.write(password_link(new_member("", email, "admin")))
