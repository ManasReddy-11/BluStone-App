import datetime as dt, os, secrets
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from ats.models import (
    Application,
    Audit,
    Campaign,
    ImportBatch,
    Job,
    Office,
    Slot,
    Source,
    STAGES,
    timezone,
)
from ats.practice import ScenarioEngine, lines
from ats.resume import extract

# Every person and figure here is invented. Emails use a domain that cannot exist.
JOBS = lines("""
Real Estate Sales Executive|Guide buyers through property enquiries and coordinate site visits.|₹22,000 to ₹30,000 a month|Sales
Field Sales Executive|Meet prospective buyers and document their requirements.|₹20,000 to ₹28,000 a month|Sales
Inside Sales Executive|Handle inbound enquiries and agree on next steps.|₹18,000 to ₹25,000 a month|Sales
Telecaller|Respond to callback requests and respect contact preferences.|₹15,000 to ₹20,000 a month|Sales
Digital Marketing Executive|Plan digital campaigns and measure enquiries across channels.|₹25,000 to ₹35,000 a month|Marketing
Marketing Executive|Coordinate local outreach and explain campaign performance.|₹20,000 to ₹28,000 a month|Marketing
""")
# Job, source, days since applying, stage, contact status, interest, then the candidate's own words.
PEOPLE = lines("""
Asha K|0|Apna|1|Applied|Not contacted|Unknown|2 years in property sales|CRM, site visits|Kannada, English||
Ravi M|0|Apna|1|Applied|Not contacted|Unknown|Fresher|Customer calls|Kannada, Hindi|Immediate|
Meena S|3|WorkIndia|1|Applied|Not contacted|Unknown|1 year as a telecaller|Outbound calls, Excel|Hindi, English||
Imran A|1|WorkIndia|2|Applied|Not contacted|Unknown|3 years in field sales|Field visits, CRM|Hindi, English|30 days|
Divya R|4|Direct|2|Applied|Not contacted|Unknown|2 years in digital marketing|Meta Ads, Canva|English, Kannada|30 days|
Meena S|2|Apna|3|Applied|Not contacted|Unknown|1 year as a telecaller|Outbound calls, Excel|Hindi, English||
Kavya N|3|WorkIndia|3|Applied|Attempted|Unknown|6 months in customer support|Inbound calls|Kannada, Tamil|Immediate|
Suresh B|0|Apna|4|Applied|Contacted|Interested|4 years in property sales|CRM, negotiation|Kannada, Telugu|15 days|Weekdays after 4 pm
Pooja H|0|Apna|5|HR review|Contacted|Interested|3 years in property sales|Lead follow-up, CRM|Hindi, English|15 days|Any weekday morning
Arjun T|1|WorkIndia|6|HR review|Contacted|Interested|2 years in field sales|Field visits|Kannada, English|Immediate|Friday afternoon
Nisha V|5|Direct|6|HR review|Contacted|Follow up later|1 year in events|Event planning, Canva|English, Malayalam|30 days|
Kiran D|2|Apna|7|HR review|Contacted|Interested|2 years in inside sales|CRM, Excel|Kannada, English|15 days|
Farah Z|4|Referral|8|HR review|Contacted|Interested|4 years in digital marketing|Google Ads, reporting|English, Hindi|30 days|Saturday morning
Deepak J|0|Apna|9|Assessment invited|Contacted|Interested|2 years in property sales|Site visits, CRM|Hindi, English|15 days|
Sneha C|3|WorkIndia|9|Assessment invited|Contacted|Interested|2 years as a telecaller|Outbound calls, CRM|Kannada, English|Immediate|
Manoj G|1|Apna|10|Assessment invited|Contacted|Interested|1 year in field sales|Field visits|Kannada, Hindi|15 days|
Lakshmi P|0|Apna|12|Assessment completed|Contacted|Interested|5 years in property sales|CRM, negotiation|Kannada, English|30 days|Weekdays before noon
Vinod R|2|Referral|12|Assessment completed|Contacted|Interested|2 years in inside sales|CRM, reporting|Kannada, English|15 days|
Anita F|5|Direct|13|Assessment completed|Contacted|Interested|3 years in marketing|Campaign planning|English, Konkani|30 days|
Rahul N|0|Apna|14|Interview scheduled|Contacted|Interested|3 years in property sales|CRM, site visits|Kannada, English|15 days|Any weekday
Shreya M|0|WorkIndia|15|Interview scheduled|Contacted|Interested|2 years in property sales|Lead follow-up|Hindi, English|Immediate|Mornings
Naveen K|1|Referral|15|Interview scheduled|Contacted|Interested|4 years in field sales|Field visits, CRM|Kannada, Telugu|30 days|Afternoons
Grace L|4|Direct|16|Interview scheduled|Contacted|Interested|3 years in digital marketing|Meta Ads, reporting|English, Tamil|30 days|
Harish S|0|Apna|20|Interview completed|Contacted|Interested|4 years in property sales|CRM, negotiation|Kannada, English|15 days|
Bhavna T|3|WorkIndia|21|Interview completed|Contacted|Interested|3 years as a telecaller|Outbound calls, CRM|Hindi, English|Immediate|
Sameer Q|0|Referral|24|Offer|Contacted|Interested|6 years in property sales|CRM, team handling|Hindi, English|30 days|
Tanvi S|2|Referral|115|Hired|Contacted|Interested|2 years in inside sales|CRM, Excel|Kannada, English|15 days|
Preethi A|0|Apna|118|Hired|Contacted|Interested|3 years in property sales|CRM, site visits|Kannada, English|15 days|
Mohan L|1|WorkIndia|122|Hired|Contacted|Interested|2 years in field sales|Field visits|Kannada, Hindi|Immediate|
Ajay V|3|WorkIndia|18|Closed|Contacted|Not interested|1 year in retail|Customer calls|Hindi, English||
""")
CLOSE = "I will send what you asked for and call only at the time you choose. Thank you for talking to me."
REPLIES = [
    [
        "May I ask your budget, when you plan to move and who will live there? I would also check if you need parking.",
        "Please try the route at your usual office time before you decide. I can share the exact location.",
        CLOSE,
    ],
    [
        "That is fair. Which part feels high compared with other homes you have seen? I can show the full price break-up.",
        "Please check registration, stamp duty, maintenance and parking. I would confirm each figure in writing.",
        CLOSE,
    ],
    [
        "I would compare approvals, possession dates and total cost side by side. What matters most to your family?",
        "Ask both builders for the approved plan. I will not claim anything that is not in the documents.",
        CLOSE,
    ],
    [
        "No, I cannot promise a loan. Only the bank can approve it after checking your documents.",
        "The bank's loan officer can confirm both in writing. I can share the documents they usually ask for.",
        CLOSE,
    ],
    [
        "Hello, you asked for the floor plan of the 2BHK near Yelahanka. It is attached. Would Saturday or Sunday suit you for a visit?"
    ],
    [
        "I would run a three-field enquiry form for one week and a six-field form the next, then compare enquiries and site visits."
    ],
]
NOTES = {
    "HR review": "Experience matches the role.",
    "Assessment completed": "Asked about needs first. Made no promises on price or loans.",
    "Interview completed": "Clear examples of follow-up. Discuss joining date.",
    "Offer": "Offer shared by HR.",
    "Hired": "Joined the team.",
    "Closed": "Took another job.",
}
CALLS = {
    "Interested": "Agreed to continue.",
    "Follow up later": "Asked us to call next month.",
    "Not interested": "Has taken another job.",
}


def at(days, hour, minute=0):
    """An India time that many days from today."""
    return timezone.localtime().replace(
        hour=hour, minute=minute, second=0, microsecond=0
    ) + dt.timedelta(days=days)


def working_day(n):
    """Days until the nth coming day that is not a Sunday."""
    days = 0
    while n:
        days += 1
        n -= at(days, 12).weekday() != 6
    return days


class Command(BaseCommand):
    help = "Fill an empty database with a synthetic company for demonstrations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Replace an existing demo. Works only with HIRELOCAL_DEMO=1.",
        )

    @transaction.atomic
    def handle(self, *, reset, **options):
        if settings.PRODUCTION and not settings.DEMO:
            raise CommandError("This is a company workspace. Demo data is refused.")
        if Office.objects.exists() or User.objects.exists() or Job.objects.exists():
            if not (reset and settings.DEMO and Office.objects.filter(demo=True)):
                raise CommandError("Demo requires empty database.")
            Application.all_records.all().delete()
            for model in (ImportBatch, Campaign, Slot, Source, Job, Audit, Office):
                model.objects.all().delete()
            User.objects.all().delete()
            Session.objects.all().delete()
            cache.clear()
        Office.objects.create(
            name="HireLocal · Demo",
            demo=True,
            location="Yelahanka, Bengaluru",
            about="Explore sales and marketing opportunities.",
            approved=True,
            contact="demo@example.invalid",
        )
        password = os.getenv("HIRELOCAL_DEMO_PASSWORD")
        if not password:
            password = secrets.token_urlsafe(18)
            Path(".private").mkdir(exist_ok=True)
            Path(".private/demo.txt").write_text(password)
        User.objects.create_superuser("demo", password=password)
        self.jobs = [
            Job.objects.create(
                title=title,
                description=text,
                salary=salary,
                hours="10 am to 7 pm, one weekday off",
                employment="Full time",
                requirements="Clear communication and accurate follow-up.",
                exercise=exercise,
                scenario=i + 1,
                state="Published",
                question="How would you handle a customer enquiry?",
                interview="Describe an example of working with customer feedback.",
            )
            for i, (title, text, salary, exercise) in enumerate(JOBS)
        ]
        self.keep_days = {"Apna": 60, "WorkIndia": 30}
        for source, cost in [("Apna", 9000), ("WorkIndia", 6000)]:
            Source.objects.create(
                name=source, cost=cost, retention_days=self.keep_days[source]
            )
        self.upcoming = iter([(1, 11), (1, 15), (2, 12)])
        for n, person in enumerate(PEOPLE):
            self.add(n, *person)
        for n, hour in [(2, 16), (3, 11), (3, 15), (4, 12), (5, 11)]:
            Slot.objects.create(start=at(working_day(n), hour), location="Video call")
        self.stdout.write(
            "Synthetic demo created. Sign in as demo with "
            + (
                "the password you set."
                if os.getenv("HIRELOCAL_DEMO_PASSWORD")
                else "the password in .private/demo.txt"
            )
        )

    def add(self, n, name, job, source, days, stage, contact, interest, *words):
        job, days = self.jobs[int(job)], int(days)
        experience, skills, languages, notice, availability = words
        applied = timezone.localdate() - dt.timedelta(days=days)
        a = Application(
            name=name,
            job=job,
            source=source,
            stage=stage,
            applied=applied,
            email=name.lower().replace(" ", ".") + "@example.invalid",
            consent="Synthetic v1",
            contact_status=contact,
            interest=interest,
            experience=experience,
            skills=skills,
            languages=languages,
            notice=notice,
            availability=availability,
        )
        begun = days
        if source in self.keep_days and days < 60:
            # Board applicants arrive with the next weekly file for their job.
            begun = max(d for d in (19, 12, 5, 1) if d <= days)
            a.batch, _ = ImportBatch.objects.get_or_create(
                source=source,
                job=job,
                committed=at(-begun, 10),
                defaults=dict(
                    actor="demo",
                    status="Imported",
                    policy_days=self.keep_days[source],
                ),
            )
            a.imported = a.batch.committed
            a.expires_on = applied + dt.timedelta(days=a.batch.policy_days)
            ImportBatch.objects.filter(pk=a.batch_id).update(
                added=F("added") + 1, created=a.imported
            )
        else:
            if source != "Direct":
                a.campaign, _ = Campaign.objects.get_or_create(
                    job=job,
                    source=source,
                    defaults=dict(
                        label=f"{source} · {job.title}",
                        spend=0 if source == "Referral" else 4500,
                        bonus=5000 if source == "Referral" else 0,
                    ),
                )
            a.resume = extract(
                f"Name: {name}\nExperience: {experience}\nSkills: {skills}\nLanguages: {languages}"
            )
        steps = STAGES[1 : STAGES.index(stage) + 1]
        if stage == "Closed":
            steps = ["HR review", "Closed"]
        span = min(begun, 18)
        days_ago = {
            s: begun - span * (i + 1) // (len(steps) + 1) for i, s in enumerate(steps)
        }
        a.events = [
            dict(
                stage=s,
                reviewer="demo",
                time=at(-ago, 16, 20).astimezone(dt.timezone.utc).isoformat(),
                notes=NOTES.get(s, ""),
            )
            for s, ago in days_ago.items()
        ]
        if contact != "Not contacted":
            a.review["contacted"] = contact == "Contacted"
            a.review["contacts"] = [
                dict(
                    channel="Phone",
                    by="demo",
                    at=at(-begun, 15, 40).strftime("%d %b %Y %H:%M IST"),
                    contact=contact,
                    interest=interest,
                    availability=availability,
                    notes=CALLS.get(interest, "No answer yet."),
                )
            ]
        if "Assessment completed" in days_ago or name in ("Deepak J", "Sneha C"):
            engine = ScenarioEngine()
            a.assessment = engine.start(job, "en")
            for i, reply in enumerate(REPLIES[job.scenario - 1]):
                engine.advance(a.assessment, reply)
                a.assessment["turns"][i]["time"] = at(
                    -days_ago["Assessment invited"], 18, 5 + 3 * i
                ).isoformat()
        if "Interview completed" in days_ago:
            a.slot = Slot.objects.create(
                start=at(-days_ago["Interview completed"], 10 + n % 5),
                location="Yelahanka site office",
            )
            a.review["employment"] = dict(interviewed=True, attended=True)
        elif stage == "Interview scheduled" and name != "Grace L":
            day, hour = next(self.upcoming)
            a.slot = Slot.objects.create(
                start=at(working_day(day), hour), location="Yelahanka site office"
            )
        if stage == "Hired":
            a.review["employment"].update(
                accepted=True,
                joining=str(timezone.localdate() - dt.timedelta(days=95)),
                day30=True,
                day60=True,
                day90=True,
                status="Employed",
            )
        a.save()
        Application.objects.filter(pk=a.pk).update(created=at(-begun, 9, 59 - n))
