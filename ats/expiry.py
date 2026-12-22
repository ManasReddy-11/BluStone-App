"""Enforce export deadlines independently of candidate or staff activity."""

from django.db import transaction
from django.utils import timezone
from .models import Application, Audit


def purge_expired():
    due = Application.all_records.filter(expires_on__lte=timezone.localdate())
    if not due.exists():
        return 0
    with transaction.atomic():
        ids = list(due.select_for_update().values_list("id", flat=True))
        for i in range(0, len(ids), 300):
            Application.all_records.filter(pk__in=ids[i : i + 300]).delete()
        if ids:
            Audit.objects.create(
                actor="Retention",
                action=f"Erased {len(ids)} expired imported applications",
            )
        return len(ids)
