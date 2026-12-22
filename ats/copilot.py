"""Staff-only retrieval. Intent routing has no write or transport capability."""

import re
from django.http import Http404

from django.core.exceptions import ValidationError
from django.db.models import Q
from .intents import classify
from .models import Application, Source
from .practice import evidence_summary
from .reports import metrics
from .views import staff, page, log

EXAMPLES = [
    "Compare recruitment sources",
    "Find candidates with CRM skills",
    "Show interested candidates",
    "Show candidates who speak Kannada",
    "Summarize this profile",
    "Show contact and interview status",
    "Draft an interview invite",
]
BOARDS = ("Apna", "WorkIndia", "Direct")


def board_names(q):
    return [
        s
        for s in BOARDS
        if re.search(
            r"\b" + s.lower() + r"\b", q.lower().replace("work india", "workindia")
        )
    ]


def search(rows, query):
    q = query.casefold().strip().rstrip("?.")
    boards = board_names(q)
    applied = []
    if boards:
        applied.append("Source · " + ", ".join(boards))
        rows = rows.filter(source__in=boards)
    if "not interested" in q or "interested" in q:
        value = "Not interested" if "not interested" in q else "Interested"
        applied.append(value)
        rows = rows.filter(interest=value)
    if "contacted" in q:
        value = "Not contacted" if "not contacted" in q else "Contacted"
        applied.append(value)
        rows = rows.filter(contact_status=value)
    if "interview" in q and "scheduled" in q:
        rows = rows.filter(stage="Interview scheduled")
        applied.append("Interview scheduled")
    # Extract literal job-related terms. No generated expressions, names of model fields or sorting from users.
    term = re.search(
        r"\b(named|speak|speaking|know|with experience in|with skills in|with|for|skilled in)\s+(.+)",
        q,
    )
    if term:
        prefix, value = term.groups()
        value = re.split(r"\s+from (?:apna|workindia|work india|direct)\b", value)[0]
        value = re.sub(r"\s+(skills|roles?|jobs?|experience)$", "", value).strip('" ')
        if not value:
            return [], []
        if prefix == "named":
            rows = rows.filter(name__icontains=value)
            applied.append("Name · " + value)
        elif prefix in ("speak", "speaking"):
            rows = rows.filter(languages__icontains=value)
            applied.append("Languages · " + value)
        elif prefix == "for":
            rows = rows.filter(job__title__icontains=value)
            applied.append("Role · " + value)
        else:
            rows = rows.filter(
                Q(skills__icontains=value)
                | Q(experience__icontains=value)
                | Q(languages__icontains=value)
            )
            applied.append("Skills, experience or languages contain “" + value + "”")
    if not applied:
        return [], []
    return rows.order_by("name", "id")[:25], applied


def source_summary(rows, q=""):
    costs = dict(Source.objects.values_list("name", "cost"))
    results = []
    for board in board_names(q) or BOARDS:
        apps = [a for a in rows if a.source == board]
        m = metrics(apps, costs.get(board))
        results.append(
            dict(
                source=board,
                received=m[0],
                unique=m[1],
                contacted=m[18],
                interested=m[19],
                attended=m[5],
                offers=m[6],
                joined=m[9],
                retained=m[12],
                hired=m[8],
                cph=m[15],
                cpr=m[16],
            )
        )
    return results


def draft(a, q):
    from .checkin import blocked

    if blocked(a):
        return "Contact is restricted. Review interest and privacy requests with HR."
    if "assessment" in q or "exercise" in q:
        body = "You can complete the practical exercise in your browser without registering. Use the private invitation below. [Insert HR-approved link]"
    elif "interview" in q or "confirmation" in q:
        body = (
            f"Your interview is scheduled for {a.slot}."
            if a.slot
            else (
                "Please choose an interview time using your private invitation. [Insert HR-approved booking link]"
                if a.stage == "Interview scheduled"
                else "Thank you for your application. HR will follow up with interview details once confirmed."
            )
        )
    elif a.interest == "Unknown":
        body = "Are you interested in discussing this role? You can reply directly or decline further contact."
    elif not a.availability and not a.slot_id:
        body = "If convenient, please share an interview time in IST."
    else:
        body = "Thank you for your update. HR will contact you about next steps."
    return f"Hello {a.name}, this is about your {a.job.title} application. {body}"


@staff
def copilot(r):
    query = r.POST.get("question", "").strip()[:240]
    intent = classify(query) if query else ""
    selected = r.POST.get("candidate") or r.GET.get("candidate")
    rows = Application.objects.select_related("job", "slot")
    a = None
    if selected:
        try:
            a = rows.get(pk=selected)
        except (ValidationError, Application.DoesNotExist):
            raise Http404
    if intent == "profile" and re.search(
        r"\b(who|which candidates|which applicants)\b", query, re.I
    ):
        intent = "unknown"
    ctx = dict(
        question=query,
        intent=intent,
        a=a,
        examples=EXAMPLES,
        choices=rows.only("name", "source", "job__title", "slot__start").order_by(
            "name", "id"
        ),
    )
    if intent == "analytics":
        ctx["summary"] = source_summary(list(rows), query)
    elif intent == "search":
        ctx["matches"], ctx["filters"] = search(rows, query)
    elif intent in ("status", "profile", "draft") and a:
        if intent == "draft":
            ctx["draft"] = draft(a, query.casefold())
        if intent == "profile":
            ctx["facts"] = [
                (k, v)
                for k, v in [
                    ("Experience", a.experience),
                    ("Skills", a.skills),
                    ("Qualification", a.qualification),
                    ("Languages", a.languages),
                    ("Notice", a.notice),
                    ("Salary expectations", a.expectations),
                    ("Interview availability", a.availability),
                    ("Application answer", a.answer),
                ]
                if v
            ]
            ctx["evidence"] = evidence_summary(a.assessment)
    if query:
        log(
            r,
            "Copilot · " + intent,
            a if intent in ("profile", "status", "draft") else None,
        )
    return page(r, "copilot", **ctx)
