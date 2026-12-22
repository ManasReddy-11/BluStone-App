from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from ats.practice import ScenarioEngine
from ats.models import Office, Job, Campaign, STAGES, Application, Slot, timezone
from django.db import transaction
from ats.resume import extract
from pathlib import Path
import datetime as dt, secrets


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **kw):
        if Office.objects.exists() or User.objects.exists() or Job.objects.exists():
            raise CommandError("Demo requires empty database.")
        Office.objects.create(
            name="HireLocal · Demo",
            demo=True,
            location="Yelahanka, Bengaluru",
            about="Explore sales and marketing opportunities.",
            approved=True,
            contact="demo@example.invalid",
        )
        Path(".private").mkdir(exist_ok=True)
        password = secrets.token_urlsafe(18)
        Path(".private/demo.txt").write_text(password)
        User.objects.create_superuser("demo", password=password)
        jobs = []
        for i, (title, desc) in enumerate(
            [
                (
                    "Real Estate Sales Executive",
                    "Guide buyers through property enquiries and coordinate site visits.",
                ),
                (
                    "Field Sales Executive",
                    "Meet prospective buyers and document their requirements.",
                ),
                (
                    "Inside Sales Executive",
                    "Handle inbound enquiries and agree on next steps.",
                ),
                (
                    "Telecaller",
                    "Respond to callback requests and respect contact preferences.",
                ),
                (
                    "Digital Marketing Executive",
                    "Plan digital campaigns and measure enquiries across channels.",
                ),
                (
                    "Marketing Executive",
                    "Coordinate local outreach and explain campaign performance.",
                ),
            ]
        ):
            jobs.append(
                Job.objects.create(
                    title=title,
                    description=desc,
                    requirements="Clear communication and accurate follow-up.",
                    exercise="Sales" if i < 4 else "Marketing",
                    scenario=i + 1,
                    state="Published",
                    question="How would you handle a customer enquiry?",
                    interview="Describe an example of working with customer feedback.",
                )
            )
        campaigns = [
            Campaign.objects.create(
                job=j,
                source=["Apna", "WorkIndia", "Referral"][i % 3],
                label="Demo " + j.title,
            )
            for i, j in enumerate(jobs)
        ]
        for i in range(30):
            c = campaigns[i % 6]
            stage = STAGES[i % 9]
            now = timezone.now()
            a = Application(
                job=c.job,
                campaign=c,
                source=c.source,
                stage=stage,
                name=f"Demo Applicant {i+1:02}",
                email=f"demo{i}@example.invalid",
                consent="Synthetic v1",
                experience=f"{i%5} years",
                skills="CRM",
                applied=timezone.localdate() - dt.timedelta(days=120 + i),
            )
            a.resume = extract(
                f"Name: {a.name}\nSkills: CRM\nExperience: {a.experience}"
            )
            if i % 9 >= 3:
                engine = ScenarioEngine()
                a.assessment = engine.start(a.job, "en")
                for prompt in a.assessment["prompts"]:
                    engine.advance(
                        a.assessment,
                        "I would confirm the details before sharing. What would you like checked?",
                    )
            if stage == "Interview scheduled":
                a.slot = Slot.objects.create(
                    start=(now + dt.timedelta(days=i + 1)).replace(
                        minute=0, second=0, microsecond=0
                    ),
                    location="Demo video call",
                )
            if i % 9 in [5, 6, 7]:
                d = dict(interviewed=True, attended=True)
                if stage == "Hired":
                    d.update(
                        accepted=True,
                        joining=str(timezone.localdate() - dt.timedelta(days=100)),
                        day30=True,
                        day60=True,
                        day90=True,
                        status="Employed",
                    )
                a.review = {"employment": d}
            a.events = [
                dict(
                    stage=s,
                    reviewer="demo",
                    time=now.isoformat(),
                    notes="Synthetic example",
                )
                for s in STAGES[1 : i % 9 + 1]
                if i % 9 != 8 or s == "Closed"
            ]
            a.save()
        self.stdout.write(
            "Synthetic demo created. User demo, password in .private/demo.txt"
        )
