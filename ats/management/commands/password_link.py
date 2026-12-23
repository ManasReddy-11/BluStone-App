from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from ats.team import password_link


class Command(BaseCommand):
    help = "Print a new one-time password link for an active staff account."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *, email, **options):
        user = User.objects.filter(
            username__iexact=email.strip(), is_staff=True, is_active=True
        ).first()
        if not user:
            raise CommandError("No active staff account has this email.")
        self.stdout.write(password_link(user))
