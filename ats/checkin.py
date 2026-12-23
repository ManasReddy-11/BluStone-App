"""The voluntary conversation cannot access the portal or see the imported record."""

from datetime import datetime
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from .models import Application, token
from .views import page, log
from .practice import LANG, lines
from .normalization import digest
from .operations import release
from .speech import SpeechToTextProvider

PROMPTS = dict(
    zip(
        ["interest", "availability", "notice"],
        lines("""
Are you interested in discussing this role?|क्या आप इस भूमिका पर बात करना चाहते हैं?|ಈ ಕೆಲಸದ ಬಗ್ಗೆ ಮಾತನಾಡಲು ಆಸಕ್ತಿ ಇದೆಯೇ?
When are you available for an interview in IST?|साक्षात्कार के लिए आप कब उपलब्ध हैं? भारतीय समय बताएं।|ಸಂದರ್ಶನಕ್ಕೆ ಯಾವಾಗ ಲಭ್ಯವಿದ್ದೀರಿ? ಭಾರತೀಯ ಸಮಯ ತಿಳಿಸಿ.
How much notice would you need before joining?|कार्य शुरू करने से पहले आपको कितने समय की आवश्यकता है?|ಕೆಲಸಕ್ಕೆ ಸೇರುವ ಮೊದಲು ಎಷ್ಟು ಸಮಯ ಬೇಕು?
"""),
    )
)
CHOICES = lines("""
Interested|हाँ|ಆಸಕ್ತಿ ಇದೆ
Not interested|नहीं|ಆಸಕ್ತಿ ಇಲ್ಲ
Follow up later|बाद में|ನಂತರ
""")
LABELS = {
    "interest": "Candidate interest",
    "availability": "Interview availability",
    "notice": "Notice period",
}


def blocked(a):
    return (
        a.contact_status == "Do not contact"
        or a.interest == "Not interested"
        or any(x.get("kind") in ("Deletion", "Withdraw") for x in a.requests)
    )


def checklist(a):
    if a.stage in ("Hired", "Closed") or blocked(a):
        return []
    return [
        (k, label, getattr(a, k) in ("", "Unknown"))
        for k, label in LABELS.items()
        if k != "availability" or not a.slot_id
    ]


def start(a, keys):
    allowed = {k for k, _, _ in checklist(a)}
    if not keys or not set(keys) <= allowed:
        return False
    a.review["checkin"] = {
        "pending": {k: digest(getattr(a, k)) for k in PROMPTS if k in keys},
        "stage": a.stage,
    }
    return True


def open_session(r, a):
    raw = token()
    a.review["checkin"].update(access=digest(raw), until=a.invitation_until.isoformat())
    r.session["checkin"] = [str(a.pk), raw]


def current(r):
    pair = r.session.get("checkin")
    if not pair:
        raise Http404
    a = Application.objects.select_for_update().filter(pk=pair[0]).first()
    if not a or blocked(a):
        raise Http404
    state = a.review.get("checkin", {})
    if (
        state.get("access") != digest(pair[1])
        or state.get("stage") != a.stage
        or datetime.fromisoformat(state["until"]) <= timezone.now()
    ):
        raise Http404
    key = next(
        (
            k
            for k in PROMPTS
            if k in state["pending"]
            and state["pending"][k] == digest(getattr(a, k))
            and (k != "availability" or not a.slot_id)
        ),
        None,
    )
    return a, state, key


def finish(r, a, state):
    state.pop("access", None)
    a.save()
    r.session.pop("checkin", None)
    return page(r, "checkin", done=True)


@transaction.atomic
def checkin(r):
    a, state, k = current(r)
    lang = state.get("lang")
    if "stop" in r.POST or not k:
        return finish(r, a, state)
    if not lang:
        if r.POST.get("lang") in LANG and r.POST.get("agree"):
            state["lang"] = r.POST["lang"]
            a.save()
            log(r, "Voluntary check-in consent v1", a)
            return redirect(r.path)
        return page(r, "checkin", job=a.job)
    i = LANG.index(lang)
    prompt = PROMPTS[k][i]
    if r.method == "POST" and r.POST.get("field") == k:
        value = r.POST.get("answer", "").strip()
        skipped = "skip" in r.POST
        valid = (
            value in {x[0] for x in CHOICES}
            if k == "interest"
            else bool(value)
            and len(value) <= Application._meta.get_field(k).max_length
            and "\x00" not in value
        )
        if skipped or valid:
            del state["pending"][k]
            if not skipped:
                old = getattr(a, k)
                setattr(a, k, value)
                a.review.setdefault("answers", []).append(
                    dict(
                        label=LABELS[k],
                        prompt=prompt,
                        answer=value,
                        previous=old,
                        at=timezone.now().isoformat(),
                        lang=lang,
                    )
                )
                a.review["contacted"] = True
                a.contact_status = "Contacted"
                a.review.setdefault("contacts", []).append(
                    dict(
                        channel="Candidate check-in",
                        contact=a.contact_status,
                        interest=a.interest,
                        availability=a.availability,
                        notes=LABELS[k],
                        by="Candidate",
                        at=timezone.localtime().strftime("%d %b %Y %H:%M IST"),
                    )
                )
                log(r, "Candidate updated " + k, a)
            if k == "interest" and not skipped and value != "Interested":
                if value == "Not interested":
                    release(r, a)
                return finish(r, a, state)
            a.save()
            return redirect(r.path)
    return page(
        r,
        "checkin",
        lang_code=lang,
        prompt=prompt,
        field=k,
        options=[(x[0], x[i]) for x in CHOICES],
        limit=Application._meta.get_field(k).max_length,
        speech=SpeechToTextProvider().available(),
    )
