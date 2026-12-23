from .views import (
    staff,
    page,
    log,
    get_object_or_404,
    redirect,
    HttpResponse,
    transaction,
    messages,
)
from .models import Application, Slot, timezone
from django import forms as f
import datetime as dt
from django.db import IntegrityError
from django.views.decorators.http import require_POST

CHECKS = [
    "Contact",
    "Résumé review",
    "Employment history",
    "Reference with consent",
    "Interview",
    "Practical review",
    "Joining availability",
]


class TimeForm(f.ModelForm):
    class Meta:
        model = Slot
        fields = "__all__"
        widgets = {
            "start": f.DateTimeInput(attrs={"type": "datetime-local", "step": 1800})
        }

    def clean_start(self):
        t = self.cleaned_data["start"]
        if t <= timezone.now() or t.minute not in (0, 30) or t.second or t.microsecond:
            raise f.ValidationError("Choose a future half-hour boundary.")
        return t


@staff
def calendar(r):
    form = TimeForm(r.POST if r.method == "POST" else None)
    if form.is_valid():
        log(r, "Created slot", form.save())
        return redirect(r.path)
    slots = Slot.objects.select_related("application__job")
    now = timezone.now()
    return page(
        r,
        "calendar",
        form=form,
        upcoming=slots.filter(start__gt=now).order_by("start"),
        past=slots.filter(start__lte=now).order_by("-start")[:50],
    )


@staff
@require_POST
@transaction.atomic
def change_slot(r, id):
    """Cancel a booking or remove an open time. Locks in the same order as booking()."""
    a = Application.objects.select_for_update().filter(slot=id).first()
    slot = get_object_or_404(
        Slot.objects.select_for_update(), pk=id, start__gt=timezone.now()
    )
    if a and "cancel" in r.POST:
        release(r, a)
        a.save()
        messages.success(r, f"Booking cancelled. Let {a.name} know, nothing was sent.")
    elif "remove" in r.POST and not Application.all_records.filter(slot=slot).exists():
        log(r, "Removed slot", slot)
        slot.delete()
        messages.success(r, "Time removed.")
    else:
        messages.error(r, "This time has just changed. Check it and try again.")
    return redirect("/hr/interviews/")


def available():
    return Slot.objects.filter(start__gt=timezone.now(), application=None).order_by(
        "start"
    )


def release(r, a):
    """Free an upcoming interview time. Past ones stay on record. The caller saves."""
    if a.slot and a.slot.start > timezone.now():
        a.slot = None
        log(r, "Booking released", a)


@transaction.atomic
def booking(r):
    a = get_object_or_404(
        Application.objects.select_for_update(), reference=r.session.get("key")
    )
    if r.method == "GET" and a.slot:
        t = a.slot.start.astimezone(dt.timezone.utc)
        fmt = "%Y%m%dT%H%M%SZ"
        body = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//HireLocal//EN",
            "BEGIN:VEVENT",
            f"UID:{a.slot_id}@hirelocal.invalid",
            "DTSTAMP:" + timezone.now().strftime(fmt),
            "DTSTART:" + t.strftime(fmt),
            "DTEND:" + (t + dt.timedelta(minutes=30)).strftime(fmt),
            "SUMMARY:Interview",
            "LOCATION:"
            + a.slot.location.replace("\\", "\\\\")
            .replace(",", "\\,")
            .replace(";", "\\;")
            .replace("\r", "")
            .replace("\n", ""),
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
        return HttpResponse(
            "\r\n".join(body),
            content_type="text/calendar",
            headers={"Content-Disposition": "attachment; filename=interview.ics"},
        )
    if r.method != "POST" or a.stage != "Interview scheduled":
        return HttpResponse(status=403)
    try:
        with transaction.atomic():
            a.slot = (
                Slot.objects.select_for_update().get(
                    pk=r.POST["slot"], start__gt=timezone.now()
                )
                if r.POST.get("slot")
                else None
            )
            a.save()
            log(r, "Booking changed", a)
    except (IntegrityError, Slot.DoesNotExist, f.ValidationError):
        messages.error(r, "Slot unavailable. Please choose another.")
    return redirect("/portal/")


@staff
@transaction.atomic
def verify(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    k = r.POST.get("item")
    if (
        k not in CHECKS
        or not r.POST.get("evidence")
        or r.POST.get("result") not in ["Verified", "Unverified", "Correction needed"]
    ):
        return HttpResponse(status=400)
    if k == CHECKS[3] and not r.POST.get("permission"):
        return HttpResponse(status=400)
    a.review.setdefault("checks", []).append(
        dict(
            item=k,
            status=r.POST["result"],
            notes=r.POST.get("notes", "")[:1000],
            source=r.POST["evidence"][:250],
            reviewer=r.user.username,
            date=timezone.now().isoformat(),
        )
    )
    a.save()
    log(r, "Checklist · " + k, a)
    return redirect(f"/hr/person/{id}/")
