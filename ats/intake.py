"""Local integration pages. Raw file contents exist only for the preview request."""

import csv, datetime, os, hashlib
from django import forms
from django.db import transaction
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from .views import page, log, staff, admin
from .models import Application, Job, ImportBatch, Office, Source, token, MatchReview
from .providers import (
    BOARDS,
    CSVProvider,
    ExcelProvider,
    ImportProblem,
    read_upload,
    safe_cell,
    office_zip,
)
from .normalization import ALIASES, fields, normalize, classify, identifiers, forbidden

CSVImportProvider = CSVProvider
ExcelImportProvider = ExcelProvider
ManualImportProvider = CSVProvider
DEFAULT_MESSAGE = "Hello, regarding your application for {job}, please open this private link to continue. Do not forward it. {link}"


class PolicyForm(forms.ModelForm):
    default_job = forms.ModelChoiceField(queryset=Job.objects.all(), required=False)
    retention_days = forms.IntegerField(min_value=1, max_value=365, required=False)
    template = forms.CharField(
        required=False,
        max_length=1000,
        widget=forms.Textarea,
        label="HR-approved invitation message",
    )
    reviewed = forms.BooleanField(
        required=False,
        label="I verified our contract, export rights, retention period and permitted communications.",
    )

    class Meta:
        model = Source
        fields = ["default_job", "retention_days", "terms_reference", "template"]
        labels = {"terms_reference": "Policy or agreement reference (no secrets)"}

    def clean(self):
        d = super().clean()
        if self.instance.name == "Apna" and (d.get("retention_days") or 0) > 60:
            self.add_error("retention_days", "Apna allows at most 60 days here.")
        if d.get("reviewed") and not (
            d.get("terms_reference") and d.get("retention_days")
        ):
            self.add_error(
                "reviewed", "Record the reviewed policy reference and duration."
            )
        if d.get("template") and "{link}" not in d["template"]:
            self.add_error("template", "Include {link} in the invitation.")
        return d


def policy(config):
    office = Office.objects.first()
    if not office:
        raise ImportProblem("Set up the workplace first.")
    days = min(
        config.retention_days or (60 if config.name == "Apna" else 30),
        office.retention_days,
    )
    if config.name == "Apna":
        days = min(days, 60)
    if days < 1:
        raise ImportProblem("No authorized retention window.")
    if not office.demo and not (
        office.approved
        and config.reviewed_at
        and config.terms_reference
        and config.retention_days
        and os.getenv("ALLOW_AUTHORIZED_EXPORTS") == "1"
    ):
        raise ImportProblem(
            "Import locked. A reviewed contract, approved workplace and deployment authorization are required."
        )
    return days, office.demo


def config_for(name):
    if name not in BOARDS:
        raise Http404
    return Source.objects.filter(pk=name).first() or Source(name=name)


@admin
def configure(r, source):
    config = config_for(source)
    form = PolicyForm(
        r.POST if r.method == "POST" else None,
        instance=config,
        initial={
            "template": config.template or DEFAULT_MESSAGE,
            "reviewed": bool(config.reviewed_at),
        },
    )
    if form.is_valid():
        with transaction.atomic():
            config = form.save(commit=False)
            config.reviewed_at = (
                timezone.now() if form.cleaned_data["reviewed"] else None
            )
            config.reviewed_by = r.user.username if config.reviewed_at else ""
            config.save()
            # Shortening may bring records forward for erasure. Never extend old deadlines.
            if config.retention_days:
                for a in Application.objects.select_for_update().filter(
                    source=source, batch__isnull=False
                ):
                    cutoff = a.applied + datetime.timedelta(days=config.retention_days)
                    if cutoff < a.expires_on:
                        a.expires_on = cutoff
                        a.save(update_fields=["expires_on"])
            log(r, "Updated import policy", config)
        messages.success(r, "Settings saved. No account connection was made.")
        return redirect("/hr/integrations/")
    return page(r, "configure", source=source, form=form)


def import_allowed(user):
    return user.is_active and user.is_staff and user.has_perm("ats.add_importbatch")


def restricted():
    return HttpResponse("An administrator must grant import permission.", status=403)


@staff
def integrations(r):
    cards = []
    for name, provider in BOARDS.items():
        cfg = config_for(name)
        history = ImportBatch.objects.filter(source=name).order_by("-created")
        rows = list(
            Application.objects.filter(source=name, imported__isnull=False).defer(
                "resume", "answer"
            )
        )
        try:
            days, demo = policy(cfg)
        except ImportProblem:
            days = None
            demo = False
        from .reports import metrics

        cards.append(
            dict(
                name=name,
                health=provider.health(),
                days=days,
                demo=demo,
                total=metrics(rows, None)[1],
                new=sum(a.stage == "Applied" for a in rows),
                duplicates=sum(unresolved(rows)),
                failed=history.filter(status="Failed").count(),
                last=history.filter(status="Imported").first(),
                history=history[:3],
            )
        )
    return page(r, "integrations", cards=cards, can_import=import_allowed(r.user))


def unresolved(rows):
    if not rows:
        return
    from collections import defaultdict

    index = defaultdict(set)
    for a in Application.objects.only("source", "phone", "email", "external_id"):
        for key in identifiers(a):
            index[key].add(a.pk)
    reviewed = set(MatchReview.objects.values_list("left_id", "right_id"))
    for a in rows:
        matches = set().union(*(index[k] for k in identifiers(a))) - {a.pk}
        yield any(tuple(sorted((a.pk, b))) not in reviewed for b in matches)


@staff
def history(r, source):
    config_for(source)
    return page(
        r,
        "history",
        source=source,
        batches=ImportBatch.objects.filter(source=source).order_by("-created"),
    )


@staff
def errors_csv(r, id):
    if not import_allowed(r.user):
        return restricted()
    batch = get_object_or_404(ImportBatch, pk=id)
    out = HttpResponse(
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=import-errors.csv"},
    )
    w = csv.writer(out)
    w.writerow(["File number", "Row", "Problem"])
    for row in batch.errors:
        w.writerow([safe_cell(x) for x in row])
    log(r, "Downloaded import errors", batch)
    return out


@admin
@require_POST
@transaction.atomic
def rollback(r, id):
    batch = get_object_or_404(ImportBatch.objects.select_for_update(), pk=id)
    if r.POST.get("confirm") != "ROLLBACK" or batch.status != "Imported":
        return HttpResponse("Check confirmation or batch status.", status=400)
    rows = Application.all_records.select_for_update().filter(batch=batch)
    # Never delete work added by HR or applicants after import.
    if any(
        a.updated != a.imported
        or a.events
        or a.review
        or a.assessment
        or a.requests
        or a.slot_id
        or a.stage != "Applied"
        or a.left_reviews.exists()
        or a.right_reviews.exists()
        for a in rows
    ):
        return HttpResponse(
            "Rollback blocked. This batch has subsequent activity. Review individual records.",
            status=409,
        )
    count = rows.count()
    rows.delete()
    batch.status = "Rolled back"
    batch.rolled_back_by = r.user.username
    batch.save()
    log(r, f"Rolled back {count} applications", batch)
    return redirect(f"/hr/integrations/{batch.source}/history/")


def parse_rows(rows, mapping, job, source):
    # Compatibility helper for the original synthetic parser tests, never persists.
    try:
        records, errors, _ = normalize(
            rows, mapping, source, job, 60, True, 1, "preview"
        )
        preview, _ = classify(records, source, job)
        return [(a, status != "New") for _, _, a, status in preview], [
            e[-1] for e in errors
        ]
    except ImportProblem as e:
        return [], [str(e)]


def cache_key(r, ticket):
    return f"intake:{r.user.pk}:{r.session.session_key}:{ticket}"


def fail(r, batch, errors):
    batch.errors = errors
    batch.status = "Failed"
    batch.save()
    log(r, "Import failed · " + batch.source, batch)


def commit(r):
    ticket = r.POST.get("commit", "")
    if len(ticket) > 64 or not r.POST.get("authorized"):
        return HttpResponse("Authorization required.", status=400)
    key = cache_key(r, ticket)
    payload = cache.get(key)
    if not payload or not cache.delete(key):
        return HttpResponse(
            "Preview expired or already submitted. Preview again.", status=409
        )
    batch_id, records, mapping, expected = payload
    batch = get_object_or_404(
        ImportBatch, id=batch_id, status="Preview", actor=r.user.username
    )
    try:
        with transaction.atomic():
            batch = ImportBatch.objects.select_for_update().get(
                pk=batch.pk, status="Preview"
            )
            cfg, _ = Source.objects.select_for_update().get_or_create(name=batch.source)
            days, synthetic = policy(cfg)
            if (days, synthetic, cfg.reviewed_at) != (
                batch.policy_days,
                batch.synthetic,
                batch.policy_reviewed,
            ):
                raise ImportProblem("Policy changed. Preview again.")
            if any(d["expires_on"] <= timezone.localdate() for _, _, d in records):
                raise ImportProblem("An application expired. Preview again.")
            preview, new = classify(records, batch.source, batch.job)
            if [s for _, _, _, s in preview] != expected:
                raise ImportProblem("Matching records changed. Preview again.")
            now = timezone.now()
            for a in new:
                a.batch = batch
                a.imported = now
                a.consent = (
                    "Synthetic import"
                    if synthetic
                    else "Source export · HR authorization attested"
                )
            Application.objects.bulk_create(new)
            # auto_now timestamps are set at INSERT, so record the untouched baseline.
            from django.db.models import F

            Application.objects.filter(batch=batch).update(imported=F("updated"))
            batch.status = "Imported" if new else "Repeated"
            batch.committed = now
            batch.added = len(new)
            batch.save()
            cfg.mapping = mapping
            cfg.save(update_fields=["mapping"])
            log(r, f"Imported {len(new)} · {batch.source}", batch)
    except Exception as exc:
        batch.refresh_from_db()
        if batch.status == "Preview":
            fail(
                r,
                batch,
                [
                    [
                        0,
                        0,
                        (
                            str(exc)
                            if isinstance(exc, ImportProblem)
                            else "Transaction failed. No rows saved. Preview again."
                        ),
                    ]
                ],
            )
        messages.error(r, "Nothing saved. See import history for the error report.")
        return redirect(f"/hr/integrations/{batch.source}/history/")
    messages.success(
        r,
        f"{batch.added} imported · {batch.skipped} already present. Existing applications were left unchanged.",
    )
    return redirect("/hr/integrations/")


@staff
def imports(r):
    if not import_allowed(r.user):
        return restricted()
    if r.method == "POST" and "commit" in r.POST:
        return commit(r)
    source = r.POST.get("source", r.GET.get("source", "Apna"))
    cfg = config_for(source)
    mapping = cfg.mapping
    ctx = dict(
        source=source,
        jobs=Job.objects.order_by("title"),
        job_id=str(cfg.default_job_id),
        fields=fields(mapping),
    )
    try:
        days, synthetic = policy(cfg)
    except ImportProblem as exc:
        return page(r, "imports", locked=str(exc), **ctx)
    ctx.update(days=days, synthetic=synthetic)
    if r.method != "POST":
        return page(r, "imports", **ctx)
    uploads = r.FILES.getlist("file")
    manual = r.POST.get("manual", "").strip()
    batch = ImportBatch(
        source=source,
        actor=r.user.username,
        status="Preview",
        file_count=len(uploads) or 1,
        synthetic=synthetic,
        policy_days=days,
        policy_reviewed=cfg.reviewed_at,
    )
    errors = []
    records = []
    detected = []
    try:
        try:
            job = Job.objects.get(pk=r.POST.get("job"))
        except (Job.DoesNotExist, ValidationError):
            raise ImportProblem("Choose a job.")
        batch.job = job
        mapping = {}
        for k in ALIASES:
            value = r.POST.get(
                "map_" + k, r.POST.get(k, "") if k not in ("job", "source") else ""
            ).strip()
            if value:
                mapping[k] = value
        if any(forbidden(v) or len(v) > 100 for v in mapping.values()):
            raise ImportProblem("Use only short, recruitment-related header names.")
        ctx.update(fields=fields(mapping), job_id=str(job.pk), job=job)
        if len(uploads) > 5 or (uploads and manual):
            raise ImportProblem("Select up to five files or paste CSV separately.")
        if not uploads and not manual:
            if synthetic and r.POST.get("example"):
                manual = f"name,email,applied,external_id\nSynthetic {source},sample@example.invalid,{timezone.localdate()},example-1"
            else:
                raise ImportProblem("Select a file or paste exported CSV.")
        documents = [(u.name, u.read()) for u in uploads] or [
            ("manual.csv", manual.encode())
        ]
        for i, (filename, data) in enumerate(documents, 1):
            try:
                table = read_upload(filename, data)
                parsed, issues, info = normalize(
                    table,
                    mapping,
                    source,
                    job,
                    days,
                    synthetic,
                    i,
                    hashlib.sha256(data).hexdigest(),
                )
                errors.extend(issues)
                records.extend(parsed)
                detected.append(info)
            except ImportProblem as exc:
                errors.append([i, 0, str(exc)])
        if len(records) + len(errors) > 500:
            records = []
            raise ImportProblem("Limit of 500 total applications per preview.")
    except ImportProblem as exc:
        errors.append([0, 0, str(exc)])
    preview, new = classify(records, source, batch.job) if records else ([], [])
    statuses = [s for _, _, _, s in preview]
    batch.skipped = len(records) - len(new)
    batch.warnings = statuses.count("Possible duplicate")
    if errors:
        fail(r, batch, errors)
    else:
        batch.save()
        ticket = token()
        cache.set(cache_key(r, ticket), (batch.pk, records, mapping, statuses), 300)
        ctx["ticket"] = ticket
        log(r, "Preview " + source, batch)
    return page(
        r,
        "imports",
        **ctx,
        rows=preview,
        errors=errors,
        batch=batch,
        detected=detected,
        new_count=len(new),
    )
