import csv, uuid
from django.contrib.auth.decorators import user_passes_test
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, Http404
from django.db import connection, transaction
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django import forms as f
from .models import Application, Audit, Campaign, Office, Job, STAGES, SOURCES, timezone
from .forms import Apply, Opening, Settings, Outreach, duplicates
import segno

staff = user_passes_test(lambda u: u.is_active and u.is_staff)
admin = user_passes_test(lambda u: u.is_active and u.is_superuser)


def log(r, action, obj=None):
    Audit.objects.create(
        actor=r.user.get_username() or "Candidate",
        action=action,
        target=str(obj.pk) if obj else "",
    )


def page(r, t, **kw):
    return render(r, t + ".html", kw)


def healthz(r):
    """For the hosting kit and uptime checks. Reports only that the database answers."""
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


def entry(r):
    if r.GET.get("lang") in ("en", "hi", "kn"):
        return home(r)
    if r.user.is_staff:
        return redirect("/hr/")
    from .team import SignIn

    return page(r, "login", form=SignIn())


def home(r):
    if r.GET.get("lang") in ("en", "hi", "kn"):
        r.session["lang"] = r.GET["lang"]
    return page(r, "home", jobs=Job.objects.filter(state="Published").order_by("title"))


def apply(r, id):
    if not Office.objects.filter(approved=True).exists():
        raise Http404
    j = get_object_or_404(Job, id=id, state="Published")
    c = None
    if "c" in r.GET:
        try:
            c = get_object_or_404(Campaign, id=uuid.UUID(r.GET["c"]), job=j)
        except ValueError:
            raise Http404
    from .languages import localize

    form = Apply(r.POST, r.FILES, job=j) if r.method == "POST" else Apply(job=j)
    localize(form, r.session.get("lang"))
    if form.is_valid():
        a = form.save(commit=False)
        a.job = j
        a.campaign = c
        a.source = c.source if c else "Direct"
        a.consent = "Recruitment v1"
        a.resume = form.cleaned_data.get("document") or {}
        a.save()
        r.session.cycle_key()
        r.session["key"] = a.reference
        log(r, "Applied", a)
        return redirect("/portal/")
    return page(r, "apply", job=j, form=form)


def status(r):
    if r.method == "POST":
        if Application.objects.filter(
            reference=r.POST.get("key", ""), imported__isnull=True
        ).exists():
            r.session.cycle_key()
            r.session["key"] = r.POST["key"]
            return redirect("/portal/")
        messages.error(r, "Check your private reference.")
    return page(r, "status")


@transaction.atomic
def portal(r):
    a = (
        Application.objects.select_for_update()
        .filter(reference=r.session.get("key"))
        .first()
    )
    if not a:
        return redirect("/status/")
    if r.method == "POST":
        if "leave" in r.POST:
            r.session.pop("key")
            return redirect("/")
        kind = r.POST.get("kind")
        if kind in ["Access", "Correction", "Deletion", "Withdraw"]:
            if kind in ("Withdraw", "Deletion"):
                from .followup import cancel
                from .operations import release

                cancel(a)
                release(r, a)
                a.review.pop("checkin", None)
                a.contact_status = "Do not contact"
            a.requests.append(
                dict(
                    kind=kind,
                    detail=r.POST.get("detail", "")[:500],
                    time=timezone.now().isoformat(),
                )
            )
            a.save()
            log(r, "Privacy request", a)
            messages.success(r, "Request recorded for HR.")
        return redirect("/portal/")
    from .operations import available

    return page(r, "portal", a=a, slots=available())


def setup_steps(office):
    """What a new company still has to do. Empty once candidates are arriving."""
    if office and office.demo:
        return []
    steps = [
        (
            "Add and approve your workplace details",
            "/hr/settings/",
            bool(office and office.approved),
        ),
        (
            "Publish your first job",
            "/hr/jobs/",
            Job.objects.filter(state="Published").exists(),
        ),
        (
            "Add your HR team",
            "/hr/team/",
            User.objects.filter(is_staff=True).count() > 1,
        ),
        (
            "Share the job link or import candidates",
            "/hr/campaigns/",
            Application.objects.exists(),
        ),
    ]
    required = [steps[0], steps[1], steps[3]]
    return [] if all(done for _, _, done in required) else steps


@staff
def dashboard(r):
    # Long text is never shown in lists, so it stays in the database.
    rows = (
        Application.objects.select_related("job", "slot")
        .defer("resume", "assessment", "review", "events", "answer")
        .order_by("-created", "id")
    )
    active = (
        rows.exclude(stage__in=["Closed", "Hired"])
        .exclude(interest="Not interested")
        .exclude(contact_status="Do not contact")
    )
    queues = [
        ("first", "Awaiting contact", active.filter(contact_status="Not contacted")),
        ("interested", "Interested", active.filter(interest="Interested")),
        (
            "assessment",
            "Exercises to review",
            active.filter(stage="Assessment invited", assessment__done=True),
        ),
        (
            "bookings",
            "Awaiting booking",
            active.filter(stage="Interview scheduled", slot=None),
        ),
    ]
    from . import records

    office = Office.objects.first()
    selected = r.GET.get("queue")
    due = records.overdue(rows, office) if office and r.user.is_superuser else None
    overdue = due.count() if due is not None else 0
    if due is not None and selected == "due":
        rows = due
    for slug, label, subset in queues:
        if slug == selected:
            rows = subset
    totals = [(slug, label, subset.count()) for slug, label, subset in queues]
    q = r.GET.get("q", "")
    if q:
        rows = rows.filter(
            Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
        )
    for k in ["stage", "job_id", "applied", "source", "batch_id"]:
        if r.GET.get(k):
            try:
                rows = rows.filter(**{k: r.GET[k]})
            except (ValueError, f.ValidationError):
                return HttpResponse(status=400)
    if r.method == "POST" and r.user.is_superuser:
        if "erase" in r.POST:
            if due is None or selected != "due":
                return HttpResponse(status=400)
            return records.erase(r, rows)
        if "full" in r.POST:
            return records.download(r, rows)
        res = HttpResponse(
            content_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=pipeline.csv"},
        )
        from .providers import safe_cell

        w = csv.writer(res)
        w.writerow(["Application", "Job", "Source", "Stage", "Date"])
        for a in rows.iterator():
            w.writerow(
                [
                    safe_cell(x)
                    for x in (a.pk, a.job.title, a.source, a.stage, a.applied)
                ]
            )
        log(r, "Exported pipeline")
        return res
    counts = dict(rows.order_by().values_list("stage").annotate(Count("pk")))
    return page(
        r,
        "dashboard",
        rows=Paginator(rows, 50).get_page(r.GET.get("page")),
        sources=SOURCES,
        totals=totals,
        jobs=Job.objects.order_by("title"),
        groups=[
            (s, counts.get(s, 0), rows.filter(stage=s)[:8] if s in counts else [])
            for s in STAGES
        ],
        stages=STAGES,
        steps=setup_steps(office) if r.user.is_superuser else [],
        overdue=overdue,
        limit=office and office.retention_days,
    )


def claims(a):
    """What the candidate has told us, without the blanks."""
    pairs = [
        ("Experience", a.experience),
        ("Skills", a.skills),
        ("Qualification", a.qualification),
        ("Languages", a.languages),
        ("Notice period", a.notice),
        ("Salary expectations", a.expectations),
        ("Interview availability", a.availability),
        (a.job.question or "Application answer", a.answer),
    ]
    return [(k, v) for k, v in pairs if v]


@staff
@transaction.atomic
def profile(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    if r.method == "POST":
        if (
            "erase" in r.POST
            and r.user.is_superuser
            and r.POST.get("confirm") == "ERASE"
        ):
            log(r, "Erased application", a)
            a.delete()
            return redirect("/hr/")
        if r.POST.get("stage") in STAGES:
            from .followup import cancel
            from .operations import release

            if a.stage != r.POST["stage"]:
                cancel(a)
            a.stage = r.POST["stage"]
            if a.stage == "Closed":
                release(r, a)
            a.events.append(
                dict(
                    stage=a.stage,
                    reviewer=r.user.username,
                    time=timezone.now().isoformat(),
                    notes=r.POST.get("notes", "")[:3000],
                )
            )
            a.save()
            log(r, "HR set " + a.stage, a)
            messages.success(r, "Review saved.")
        return redirect(r.path)
    log(r, "Viewed profile", a)
    from .operations import CHECKS

    from .practice import evidence_summary
    from .checkin import checklist
    from .followup import matches, CONTACT, INTEREST

    return page(
        r,
        "profile",
        checklist=checklist(a),
        claims=claims(a),
        evidence=evidence_summary(a.assessment),
        checks=CHECKS,
        a=a,
        matches=matches(a),
        stages=STAGES,
        contact_choices=CONTACT,
        interest_choices=INTEREST,
    )


@staff
def manage(r, section, id=None):
    if section == "audit" and r.user.is_superuser:
        return page(r, "audit", rows=Audit.objects.order_by("-created")[:300])
    if section == "settings" and not r.user.is_superuser:
        return HttpResponse(status=403)
    opts = {
        "jobs": (Job, Opening),
        "settings": (Office, Settings),
        "campaigns": (Campaign, Outreach),
    }
    if section not in opts:
        raise Http404
    model, formclass = opts[section]
    item = (
        get_object_or_404(model, id=id)
        if id
        else Office.objects.first() if model == Office else None
    )
    if item and "duplicate" in r.GET and model == Job:
        item.pk = uuid.uuid4()
        item.state = "Draft"
        item._state.adding = True
    form = formclass(r.POST if r.method == "POST" else None, instance=item)
    if form.is_valid():
        obj = form.save()
        log(r, "Saved " + section, obj)
        messages.success(r, "Changes saved.")
        return redirect("/hr/" + section + "/")
    cards = []
    if model == Campaign:
        for c in Campaign.objects.select_related("job"):
            url = r.build_absolute_uri(
                f"/job/{c.job_id}/?c={c.pk}&utm_source={c.source}&utm_campaign={c.pk}"
            )
            cards.append((c, url, segno.make_qr(url).png_data_uri(scale=4)))
    return page(
        r, "manage", section=section, form=form, items=model.objects.all(), cards=cards
    )
