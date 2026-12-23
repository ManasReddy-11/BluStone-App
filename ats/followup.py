"""Human decisions and one-time candidate invitations. No messaging transport."""

from datetime import timedelta
from django.utils.crypto import salted_hmac
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect
from django.http import HttpResponse
from django.db import transaction
from django.views.decorators.http import require_POST
from .views import staff, log, page
from .forms import duplicates
from .models import Application, MatchReview, Source, token
from .intake import DEFAULT_MESSAGE
from .operations import release
from django.conf import settings

CONTACT = ["Not contacted", "Attempted", "Contacted", "Do not contact"]
INTEREST = ["Unknown", "Interested", "Not interested", "Follow up later"]
STAGES = ["Assessment invited", "Interview scheduled"]


def matches(a):
    results = []
    for other in duplicates(a).select_related("job"):
        l, r = sorted((a.id, other.id))
        review = MatchReview.objects.filter(left_id=l, right_id=r).first()
        results.append((other, review))
    return results


@staff
@require_POST
@transaction.atomic
def review_match(r, id, other):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    b = get_object_or_404(duplicates(a), pk=other)
    if r.POST.get("decision") not in ("same", "different"):
        return HttpResponse(status=400)
    left, right = sorted((id, b.id))
    confirmed = r.POST["decision"] == "same"
    review, _ = MatchReview.objects.update_or_create(
        left_id=left,
        right_id=right,
        defaults={"confirmed": confirmed, "reviewer": r.user.username},
    )
    log(r, "Confirmed match" if confirmed else "Marked distinct", review)
    return redirect(f"/hr/person/{id}/")


def cancel(a):
    a.invitation_hash = None
    a.invitation_until = None
    a.invitation_stage = ""


@staff
@require_POST
@transaction.atomic
def contact(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    if r.POST.get("contact") not in CONTACT or r.POST.get("interest") not in INTEREST:
        return HttpResponse(status=400)
    channel = r.POST.get("channel", "Manual")
    if channel not in (
        "Manual",
        "Email",
        "Phone",
        "WhatsApp",
        "Job board",
        "In person",
    ):
        return HttpResponse(status=400)
    previous = a.availability
    a.availability = r.POST.get("availability", previous).strip()[:150]
    a.contact_status = r.POST["contact"]
    a.interest = r.POST["interest"]
    if a.contact_status == "Do not contact" or a.interest == "Not interested":
        cancel(a)
        release(r, a)
    if a.contact_status == "Contacted":
        a.review["contacted"] = True
    a.review.setdefault("contacts", []).append(
        dict(
            channel=channel,
            by=r.user.username,
            at=timezone.localtime().strftime("%d %b %Y %H:%M IST"),
            contact=a.contact_status,
            interest=a.interest,
            availability=a.availability,
            previous=previous,
            notes=r.POST.get("contact_notes", "").strip()[:1000],
        )
    )
    a.save()
    log(r, "Updated contact and interest", a)
    return redirect(f"/hr/person/{id}/")


def invite_hash(raw):
    return salted_hmac("hirelocal.invite", raw, algorithm="sha256").hexdigest()


@staff
@require_POST
@transaction.atomic
def invite(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    if "revoke" in r.POST:
        cancel(a)
        a.save()
        log(r, "Revoked unused invitation", a)
        return redirect(f"/hr/person/{id}/")
    from .checkin import start

    preliminary = r.POST.get("purpose") == "checkin"
    if (
        (not preliminary and a.stage not in STAGES)
        or not r.POST.get("permission")
        or a.contact_status == "Do not contact"
        or a.interest == "Not interested"
        or any(x.get("kind") in ("Withdraw", "Deletion") for x in a.requests)
    ):
        return HttpResponse(
            "Check invitation stage, authorization, interest and privacy requests.",
            status=403,
        )
    if preliminary and not start(a, r.POST.getlist("fields")):
        return HttpResponse("Choose at least one available question.", status=400)
    raw = token()
    a.invitation_hash = invite_hash(raw)
    a.invitation_stage = "Check-in" if preliminary else a.stage
    a.invitation_until = timezone.now() + timedelta(hours=48)
    if a.expires_on:
        from datetime import datetime, time

        a.invitation_until = min(
            a.invitation_until,
            timezone.make_aware(datetime.combine(a.expires_on, time.min)),
        )
    a.save()
    log(r, "Issued one-time " + a.invitation_stage + " link", a)
    url = r.build_absolute_uri("/invitation/") + "#" + raw
    cfg = Source.objects.filter(pk=a.source).first()
    template = cfg.template if cfg and cfg.template else DEFAULT_MESSAGE
    return page(
        r,
        "invite",
        a=a,
        url=url,
        local=not settings.HOSTS,
        draft=template.replace("{link}", url).replace("{job}", a.job.title),
    )


@transaction.atomic
def redeem(r):
    if r.method == "GET":
        return page(r, "redeem")
    raw = r.POST.get("code", "")
    a = (
        Application.objects.select_for_update()
        .filter(invitation_hash=invite_hash(raw), invitation_until__gt=timezone.now())
        .first()
    )
    from .checkin import blocked, open_session

    preliminary = a and a.invitation_stage == "Check-in"
    if not a or blocked(a) or (not preliminary and a.stage != a.invitation_stage):
        return HttpResponse(
            "This invitation is invalid or expired. Contact HR for a new link.",
            status=400,
        )
    r.session.cycle_key()
    if preliminary:
        open_session(r, a)
        cancel(a)
        a.save()
        log(r, "Opened preliminary conversation", a)
        return redirect("/checkin/")
    if a.imported:
        r.session["invitation_access"] = {
            "key": a.reference,
            "until": a.invitation_until.timestamp(),
            "stage": a.stage,
        }
    cancel(a)
    a.save()
    r.session["key"] = a.reference
    log(r, "Redeemed invitation", a)
    return redirect("/practice/" if a.stage == "Assessment invited" else "/portal/")
