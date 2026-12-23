"""A company's full copy of its applications, and erasing those past its own limit."""

import csv
from datetime import timedelta
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse, StreamingHttpResponse
from django.shortcuts import redirect
from .models import Application, Audit, Job, timezone
from .providers import safe_cell
from .templatetags.clock import when


def history(entries, moment, *keys):
    """One line per entry, such as: 22 Dec 2026, 18:01 · Interested · owner."""
    return "\n".join(
        " · ".join(str(x) for x in [when(e.get(moment)), *map(e.get, keys)] if x)
        for e in entries or []
    )


def outcome(recorded):
    from .reports import Employment

    # In the order of the form, because PostgreSQL does not keep the order of a record.
    return "\n".join(
        f"{field.label or k.title()} · {'yes' if recorded[k] is True else recorded[k]}"
        for k, field in Employment.base_fields.items()
        if recorded.get(k)
    )


def everything(a):
    """All that is recorded about one application, as column and value."""
    resume = a.resume.get("text", "")
    return {
        "Application": a.pk,
        "Name": a.name,
        "Email": a.email,
        "Phone": a.phone,
        "Locality": a.locality,
        "Commute": a.commute,
        "Job": a.job.title,
        "Source": a.source,
        "Campaign": a.campaign or "",
        "Job board ID": a.external_id,
        "Applied": a.applied,
        "Stage": a.stage,
        "Contact": a.contact_status,
        "Interest": a.interest,
        "Experience": a.experience,
        "Skills": a.skills,
        "Qualification": a.qualification,
        "Languages": a.languages,
        "Notice period": a.notice,
        "Salary expectations": a.expectations,
        "Interview availability": a.availability,
        "Question": a.job.question,
        "Answer": a.answer,
        "Interview": a.slot or "",
        "Contact history": history(
            a.review.get("contacts"),
            *("at", "channel", "contact", "interest", "availability", "notes", "by"),
        ),
        "Check-in": history(a.review.get("answers"), "at", "label", "answer"),
        "Exercise": history(a.assessment.get("turns"), "time", "prompt", "quote"),
        "Decisions": history(a.events, "time", "stage", "reviewer", "notes"),
        "Checks": history(
            a.review.get("checks"),
            *("date", "item", "status", "source", "notes", "reviewer"),
        ),
        "Outcome": outcome(a.review.get("employment", {})),
        "Corrections": history(a.review.get("corrections"), "at", "actor", "reason"),
        "Privacy requests": history(a.requests, "time", "kind", "detail"),
        "Consent": a.consent,
        "Talent pool": "yes" if a.pool else "no",
        # Excel shows at most 32,767 characters in a cell. A résumé has up to 60,000.
        "Résumé text": resume[:30000],
        "Résumé text, continued": resume[30000:],
    }


class Line:
    """Hands each finished CSV line back instead of storing the whole file."""

    def write(self, text):
        return text


def download(r, rows):
    rows = rows.defer(None).select_related("job", "slot", "campaign")
    Audit.objects.create(
        actor=r.user.get_username(),
        action=f"Downloaded full copy · {rows.count()}",
    )
    write = csv.writer(Line()).writerow

    def content():
        # Excel needs the mark at the start to read Hindi and Kannada.
        yield "\ufeff" + write(everything(Application(job=Job())))
        for a in rows.iterator(chunk_size=200):
            yield write(safe_cell(x) for x in everything(a).values())

    name = f"applications-{timezone.localdate()}.csv"
    return StreamingHttpResponse(
        content(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


def overdue(rows, office):
    """Past the company's own limit. People who were hired stay out of this list."""
    limit = timezone.localdate() - timedelta(days=office.retention_days)
    return rows.filter(applied__lte=limit).exclude(stage="Hired")


def erase(r, rows):
    """The typed number proves that the list is still the one the person reviewed."""
    with transaction.atomic():
        ids = list(rows.order_by().values_list("pk", flat=True))
        if not ids or r.POST.get("confirm", "").strip() != f"ERASE {len(ids)}":
            messages.error(r, "Nothing was erased. Check the list and the number.")
            return redirect(r.get_full_path())
        # One entry each, so that a restored backup can erase the same people again.
        Audit.objects.bulk_create(
            Audit(
                actor=r.user.get_username(), action="Erased application", target=str(pk)
            )
            for pk in ids
        )
        for i in range(0, len(ids), 300):
            Application.objects.filter(pk__in=ids[i : i + 300]).delete()
    messages.success(r, f"Erased {len(ids)} applications.")
    return redirect("/hr/")
