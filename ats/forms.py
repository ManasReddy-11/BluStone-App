import re
from django import forms as f
from .models import Application, Office, Job, Campaign


def normalize_phone(value):
    p = re.sub(r"[\s().-]", "", value.strip())
    if p.startswith("+"):
        p = p[1:]
    if p and not re.fullmatch("[0-9]{8,15}", p):
        raise f.ValidationError("Check phone number.")
    if len(p) == 11 and p.startswith("0"):
        return p[1:]
    if len(p) == 12 and p.startswith("91"):
        return p[2:]
    if len(p) == 14 and p.startswith("0091"):
        return p[4:]
    return p


class Apply(f.ModelForm):
    document = f.FileField(required=False, label="Optional résumé · PDF or DOCX, 2 MB")

    def clean_document(self):
        from .resume import ResumeExtractor

        return ResumeExtractor().read(self.cleaned_data["document"])

    consent = f.BooleanField(
        label="I agree to processing for this recruitment under notice v1."
    )

    class Meta:
        model = Application
        fields = "name email phone experience skills locality commute languages notice expectations availability answer pool consent".split()
        labels = {
            "pool": "Optional · Keep me in the talent pool",
            "expectations": "Salary expectations",
            "commute": "Can you commute to this office?",
            "notice": "Notice period",
        }

    def __init__(self, *args, job=None, **kw):
        super().__init__(*args, **kw)
        if job and job.question:
            self.fields["answer"].label = job.question
        else:
            self.fields.pop("answer")

    def clean_email(self):
        return self.cleaned_data["email"].lower()

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])

    def clean(self):
        d = super().clean()
        if not d.get("email") and not d.get("phone"):
            raise f.ValidationError("Enter an email or phone.")
        return d


class Opening(f.ModelForm):
    scenario = f.TypedChoiceField(
        choices=[(i, str(i)) for i in range(1, 8)], coerce=int
    )

    class Meta:
        model = Job
        fields = "__all__"

    def clean_state(self):
        s = self.cleaned_data["state"]
        if s == "Published" and not Office.objects.filter(approved=True).exists():
            raise f.ValidationError("Approve workplace details first.")
        return s


class Settings(f.ModelForm):
    whatsapp = f.RegexField(
        r"^[1-9][0-9]{7,14}$",
        required=False,
        label="WhatsApp number with country code · optional",
    )

    class Meta:
        model = Office
        fields = "name contact location map_link whatsapp about retention_days privacy approved".split()
        labels = {
            "name": "Company name",
            "contact": "HR email shown to applicants",
            "location": "Office location",
            "map_link": "Map link · optional",
            "about": "One line about the company · optional",
            "approved": "These details are correct. Show our jobs to applicants",
            "retention_days": "Days until an application is due for a deletion review",
            "privacy": "Your own privacy text or a link to it, shown with the notice · optional",
        }

    def clean_map_link(self):
        u = self.cleaned_data["map_link"]
        if u and not u.startswith("https://"):
            raise f.ValidationError("Use HTTPS.")
        return u


class Outreach(f.ModelForm):
    def clean(self):
        data = super().clean()
        if not self.instance._state.adding and self.instance.application_set.exists():
            if any(key in self.changed_data for key in ("source", "job")):
                raise f.ValidationError(
                    "Create a new campaign to change attribution after receiving applications."
                )
        return data

    spend = f.DecimalField(initial=0, min_value=0, decimal_places=2)

    class Meta:
        model = Campaign
        fields = "__all__"


def duplicates(a):
    from django.db.models import Q

    q = Q(pk__isnull=True)
    for k in ("email", "phone"):
        if getattr(a, k):
            if k == "email":
                q |= Q(email__iexact=a.email)
            else:
                p = normalize_phone(a.phone)
                q |= Q(phone__in=[p, "0" + p, "91" + p] if len(p) == 10 else [p])
    if a.external_id:
        q |= Q(source=a.source, external_id=a.external_id)
    return Application.objects.filter(q).exclude(pk=a.pk)
