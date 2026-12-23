import uuid, secrets
from django.db import models as m
from django.utils import timezone

STAGES = "Applied|HR review|Assessment invited|Assessment completed|Interview scheduled|Interview completed|Offer|Hired|Closed".split(
    "|"
)
SOURCES = "Apna WorkIndia Indeed LinkedIn Instagram Facebook WhatsApp Referral College Walk-in Direct".split()


def token():
    return secrets.token_urlsafe(20)


class Base(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = m.DateTimeField(auto_now_add=True)
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Office(m.Model):
    name = m.CharField(max_length=100)
    contact = m.EmailField()
    location = m.CharField(max_length=250)
    map_link = m.URLField(blank=True)
    whatsapp = m.CharField(max_length=15, blank=True)
    about = m.TextField(blank=True)
    approved = m.BooleanField(default=False)
    retention_days = m.PositiveIntegerField(default=90)
    privacy = m.TextField(blank=True, max_length=4000)
    demo = m.BooleanField(default=False, editable=False)


class Job(Base):
    title = m.CharField(max_length=120)
    description = m.TextField()
    requirements = m.TextField(blank=True)
    salary = m.CharField(max_length=100, blank=True)
    incentives = m.CharField(max_length=150, blank=True)
    hours = m.CharField(
        max_length=150, blank=True, verbose_name="Hours and weekly holidays"
    )
    employment = m.CharField(max_length=100, blank=True)
    training = m.CharField(max_length=150, blank=True)
    question = m.CharField(max_length=250, blank=True)
    interview = m.TextField(blank=True)
    exercise = m.CharField(
        max_length=20,
        choices=[("Sales", "Sales"), ("Marketing", "Marketing")],
        default="Sales",
    )
    scenario = m.PositiveSmallIntegerField(default=1)
    state = m.CharField(
        max_length=15,
        choices=[(x, x) for x in ["Draft", "Published", "Closed"]],
        default="Draft",
        db_index=True,
    )

    def __str__(self):
        return self.title


class Campaign(Base):
    job = m.ForeignKey(Job, on_delete=m.PROTECT)
    source = m.CharField(max_length=40, choices=[(x, x) for x in SOURCES])
    label = m.CharField(max_length=100, verbose_name="Campaign or partner")
    spend = m.DecimalField(max_digits=10, decimal_places=2, default=0)
    bonus = m.PositiveIntegerField(default=0)
    days = m.PositiveIntegerField(default=90)
    copy = m.TextField(blank=True)

    def __str__(self):
        return self.label


class Source(m.Model):
    name = m.CharField(max_length=40, primary_key=True)
    cost = m.DecimalField(max_digits=12, decimal_places=2, null=True)
    mapping = m.JSONField(default=dict)
    retention_days = m.PositiveIntegerField(null=True, blank=True)
    terms_reference = m.CharField(max_length=180, blank=True)
    reviewed_at = m.DateTimeField(null=True)
    reviewed_by = m.CharField(max_length=150, blank=True)
    default_job = m.ForeignKey(Job, null=True, on_delete=m.SET_NULL)
    template = m.TextField(blank=True)


class ImportBatch(Base):
    source = m.CharField(max_length=40, db_index=True)
    job = m.ForeignKey(Job, null=True, on_delete=m.PROTECT)
    actor = m.CharField(max_length=150)
    status = m.CharField(max_length=20, db_index=True)
    file_count = m.PositiveIntegerField(default=1)
    added = m.PositiveIntegerField(default=0)
    skipped = m.PositiveIntegerField(default=0)
    warnings = m.PositiveIntegerField(default=0)
    errors = m.JSONField(default=list)
    policy_days = m.PositiveIntegerField(null=True)
    synthetic = m.BooleanField(default=True)
    policy_reviewed = m.DateTimeField(null=True)
    committed = m.DateTimeField(null=True)
    rolled_back_by = m.CharField(max_length=150, blank=True)


class VisibleApplications(m.Manager):
    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .filter(
                m.Q(expires_on__isnull=True) | m.Q(expires_on__gt=timezone.localdate())
            )
        )


class Slot(Base):
    start = m.DateTimeField(unique=True)
    location = m.CharField(max_length=250, verbose_name="Mode and location")

    def __str__(self):
        return (
            timezone.localtime(self.start).strftime("%d %b %Y %H:%M IST")
            + " · "
            + self.location
        )


class Application(Base):
    objects = VisibleApplications()
    all_records = m.Manager()
    batch = m.ForeignKey(ImportBatch, null=True, on_delete=m.PROTECT)
    expires_on = m.DateField(null=True, db_index=True)
    import_key = m.CharField(max_length=64, null=True, unique=True)
    file_key = m.CharField(max_length=64, null=True, unique=True)
    external_job_id = m.CharField(max_length=100, blank=True)
    qualification = m.CharField(max_length=250, blank=True)
    contact_status = m.CharField(max_length=24, default="Not contacted")
    interest = m.CharField(max_length=24, default="Unknown")
    invitation_hash = m.CharField(max_length=64, null=True, unique=True)
    invitation_until = m.DateTimeField(null=True)
    invitation_stage = m.CharField(max_length=40, blank=True)

    reference = m.CharField(max_length=50, unique=True, default=token, editable=False)
    job = m.ForeignKey(Job, on_delete=m.PROTECT)
    campaign = m.ForeignKey(Campaign, on_delete=m.PROTECT, null=True)
    source = m.CharField(max_length=40, db_index=True)
    external_id = m.CharField(max_length=100, blank=True)
    imported = m.DateTimeField(null=True)
    synced = m.DateTimeField(null=True)
    applied = m.DateField(default=timezone.localdate, db_index=True)
    name = m.CharField(max_length=120)
    email = m.EmailField(blank=True, db_index=True)
    phone = m.CharField(max_length=20, blank=True, db_index=True)
    experience = m.CharField(max_length=500, blank=True)
    skills = m.CharField(max_length=500, blank=True)
    locality = m.CharField(max_length=100, blank=True)
    commute = m.CharField(
        max_length=20, choices=[(x, x) for x in ["Yes", "Discuss", "No"]], blank=True
    )
    languages = m.CharField(max_length=120, blank=True)
    notice = m.CharField(max_length=100, blank=True)
    expectations = m.CharField(max_length=120, blank=True)
    availability = m.CharField(max_length=150, blank=True)
    answer = m.TextField(blank=True)
    consent = m.CharField(max_length=100)
    pool = m.BooleanField(default=False)
    stage = m.CharField(
        max_length=40,
        choices=[(x, x) for x in STAGES],
        default=STAGES[0],
        db_index=True,
    )
    slot = m.OneToOneField(Slot, on_delete=m.SET_NULL, null=True, blank=True)
    resume = m.JSONField(default=dict)
    assessment = m.JSONField(default=dict)
    review = m.JSONField(default=dict)
    events = m.JSONField(default=list)
    requests = m.JSONField(default=list)


class MatchReview(Base):
    left = m.ForeignKey(Application, on_delete=m.CASCADE, related_name="left_reviews")
    right = m.ForeignKey(Application, on_delete=m.CASCADE, related_name="right_reviews")
    confirmed = m.BooleanField()
    reviewer = m.CharField(max_length=150)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["left", "right"], name="one_match_review")
        ]


class Audit(Base):
    actor = m.CharField(max_length=150)
    action = m.CharField(max_length=200)
    target = m.CharField(max_length=80, blank=True)
