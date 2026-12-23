from time import time
from django.http import HttpResponse
from django.core.cache import cache
from .models import Office

# Guessing a password, reference or invitation code is limited more tightly.
SECRETS = ("/login/", "/status/", "/invitation/", "/set-password/", "/hr/password/")


def context(r):
    return {"office": Office.objects.first(), "lang": r.session.get("lang", "en")}


def throttled(r):
    """Count POSTs per address in one-minute windows shared by every app process."""
    secret = r.path.startswith(SECRETS)
    window = int(time()) // 60
    key = f"post:{secret}:{r.META.get('REMOTE_ADDR', '')}:{window}"
    if cache.add(key, 1, 120):
        return False
    try:
        return cache.incr(key) > (10 if secret else 100)
    except ValueError:  # The entry expired between the two calls.
        return False


class Guard:
    def __init__(self, get_response):
        self.next = get_response

    def __call__(self, r):
        if int(r.META.get("CONTENT_LENGTH") or 0) > 3000000:
            return HttpResponse(status=413)
        if r.method == "POST" and throttled(r):
            return HttpResponse("Please retry in one minute.", status=429)
        if r.path != "/healthz/":
            from .expiry import purge_expired

            purge_expired()
        # Imported invitation sessions cannot outlive their link, or switch purposes when HR changes the stage.
        capability = r.session.get("invitation_access")
        if capability and r.session.get("key") == capability["key"]:
            from .models import Application
            from django.utils import timezone

            if (
                timezone.now().timestamp() >= capability["until"]
                or not Application.objects.filter(
                    reference=capability["key"], stage=capability["stage"]
                )
                .exclude(contact_status="Do not contact")
                .exclude(interest="Not interested")
                .exists()
            ):
                r.session.pop("key", None)
                r.session.pop("invitation_access", None)
        out = self.next(r)
        out["Cache-Control"] = "no-store"
        out["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return out
