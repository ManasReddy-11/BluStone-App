import datetime as dt, psutil
from decimal import Decimal, InvalidOperation
from django import forms as f
from .practice import LLMProvider, cache, os, time
from .models import MatchReview, Audit, SOURCES, Application, Campaign, Source, timezone
from .views import (
    page,
    log,
    staff,
    admin,
    transaction,
    redirect,
    get_object_or_404,
    messages,
)
from .speech import SpeechToTextProvider


class Employment(f.Form):
    interviewed = f.BooleanField(required=False, label="Interview held")
    attended = f.BooleanField(required=False, label="Candidate attended")
    accepted = f.BooleanField(required=False, label="Offer accepted")
    joining = f.DateField(required=False, widget=f.DateInput(attrs={"type": "date"}))
    probation = f.BooleanField(required=False, label="Probation completed")
    status = f.ChoiceField(choices=[(s, s) for s in ["Unknown", "Employed", "Left"]])
    day30 = f.BooleanField(required=False, label="Confirmed at 30 days")
    day60 = f.BooleanField(required=False, label="Confirmed at 60 days")
    day90 = f.BooleanField(required=False, label="Confirmed at 90 days")
    referral = f.BooleanField(required=False, label="Referral verified")
    approve = f.BooleanField(
        required=False, label="Manually approve eligible referral bonus"
    )

    def clean(self):
        d = super().clean()
        days = (timezone.localdate() - d["joining"]).days if d.get("joining") else -1
        if (
            d.get("joining")
            and days < 0
            or any(d.get("day" + str(n)) and days < n for n in [30, 60, 90])
        ):
            raise f.ValidationError("Check joining date and retention milestones.")
        if d.get("joining"):
            d["joining"] = d["joining"].isoformat()
        return d


@staff
@transaction.atomic
def outcome(r, id):
    a = get_object_or_404(Application.objects.select_for_update(), pk=id)
    form = Employment(
        r.POST if r.method == "POST" else None, initial=a.review.get("employment", {})
    )
    if form.is_valid():
        d = form.cleaned_data
        c = a.campaign
        if d["approve"] and not (
            c
            and c.source == "Referral"
            and d["referral"]
            and d["status"] == "Employed"
            and d["joining"]
            and (timezone.localdate() - dt.date.fromisoformat(d["joining"])).days
            >= c.days
        ):
            form.add_error(
                "approve", "Check verified referral, employment and required days."
            )
        else:
            a.review["employment"] = d
            a.save()
            log(r, "Recorded outcome · bonus approval " + str(d["approve"]), a)
            return redirect(f"/hr/person/{id}/")
    return page(r, "outcome", form=form, a=a)


def identity_groups(rows):
    """Estimate distinct people for reporting only. Never merge applications."""
    from .normalization import identifiers
    from collections import defaultdict

    members = {a.pk: {a.pk} for a in rows}
    owner = {k: k for k in members}
    excluded = defaultdict(set)
    confirmed = []
    for a, b, same in MatchReview.objects.values_list(
        "left_id", "right_id", "confirmed"
    ):
        if a not in owner or b not in owner:
            continue
        if same:
            confirmed.append((a, b))
        else:
            excluded[a].add(b)
            excluded[b].add(a)

    def unite(a, b):
        x, y = owner[a], owner[b]
        if x == y:
            return
        if len(members[x]) < len(members[y]):
            x, y = y, x
        if any(excluded.get(k, set()) & members[x] for k in members[y]):
            return
        for k in members[y]:
            owner[k] = x
        members[x].update(members.pop(y))

    for a, b in confirmed:
        unite(a, b)
    index = {}
    for a in sorted(rows, key=lambda x: x.pk):
        for k in identifiers(a):
            unite(index.setdefault(k, a.pk), a.pk)
    return members.values()


def metrics(rows, cost):
    groups = identity_groups(rows)
    flags = [a.review.get("employment", {}) for a in rows]

    def count(k):
        return sum(bool(d.get(k)) for d in flags)

    stages = [{e["stage"] for e in a.events} | {a.stage} for a in rows]
    waits = [
        (dt.date.fromisoformat(e["time"][:10]) - a.applied).days
        for a in rows
        for e in a.events
        if e["stage"] == "Hired"
    ]
    hires = sum("Hired" in s for s in stages)

    def unit(n):
        return round(cost / n, 2) if n and cost is not None else "—"

    return [
        len(rows),
        len(groups),
        sum(bool(a.events) for a in rows),
        sum(bool(a.assessment.get("done")) for a in rows),
        count("interviewed"),
        count("attended"),
        sum("Offer" in s for s in stages),
        count("accepted"),
        hires,
        count("joining"),
        count("day30"),
        count("day60"),
        count("day90"),
        unit(len(rows)),
        unit(count("interviewed")),
        unit(hires),
        unit(count("day90")),
        round(sum(waits) / len(waits), 1) if waits else "—",
        sum(
            a.contact_status == "Contacted" or a.review.get("contacted", False)
            for a in rows
        ),
        sum(a.interest == "Interested" for a in rows),
    ]


@staff
def report(r):
    if r.method == "POST" and r.user.is_superuser and r.POST.get("source") in SOURCES:
        try:
            cost = Decimal(r.POST["cost"])
            if not cost.is_finite() or not 0 <= cost < 10**10:
                raise ValueError()
            s, _ = Source.objects.get_or_create(name=r.POST["source"])
            s.cost = cost.quantize(Decimal(".01"))
            s.save()
            log(r, "Recorded subscription cost", s)
        except (ValueError, InvalidOperation, KeyError):
            messages.error(r, "Check amount.")
        return redirect(r.path)
    allrows = list(Application.objects.defer("resume", "answer"))
    results = []
    costs = dict(Source.objects.values_list("name", "cost"))
    for s in SOURCES:
        rows = [a for a in allrows if a.source == s]
        if rows or s in ("Apna", "WorkIndia", "Direct"):
            results.append((s, costs.get(s), metrics(rows, costs.get(s))))
    for c in Campaign.objects.all():
        results.append(
            (
                "Campaign · " + c.label,
                c.spend,
                metrics([a for a in allrows if a.campaign_id == c.pk], c.spend),
            )
        )
    sources_by_id = {a.id: a.source for a in allrows}
    groups = identity_groups(allrows)
    cross = sum(
        {"Apna", "WorkIndia"} <= {sources_by_id[k] for k in group} for group in groups
    )
    from .copilot import source_summary

    return page(
        r,
        "reports",
        comparison=source_summary(allrows),
        unique_total=len(groups),
        cross=cross,
        sources=SOURCES,
        results=results,
        headers="Applications|Unique*|Reviewed|Exercises|Interviews|Attended|Offers|Accepted|Hires|Joined|30 d|60 d|90 d|₹ / application|₹ / interview|₹ / hire|₹ / 90 d|Days to hire|Contacted|Interested".split(
            "|"
        ),
    )


@admin
def health(r):
    rehearsal = None
    if r.method == "POST":
        cache.delete("last_model_ok")
        t = time.monotonic()
        rehearsal = LLMProvider().rehearsal()
        log(
            r,
            ("Local rehearsal" if cache.get("last_model_ok") else "Static fallback")
            + f" · {round((time.monotonic()-t)*1000)} ms",
        )
    return page(
        r,
        "health",
        ram=psutil.virtual_memory().percent,
        cpu=psutil.cpu_percent(0.1),
        stt=SpeechToTextProvider().available(),
        rehearsal=rehearsal,
        usage=Audit.objects.filter(action__startswith="Local rehearsal").count(),
        fails=Audit.objects.filter(action__startswith="Static fallback").count(),
        model=os.getenv("LLM_MODEL") if os.getenv("AI_MODE") == "local" else None,
    )
