from django.test import TestCase, Client
from django.utils import timezone
from django.core.cache import cache
from django.contrib.auth.models import User
from datetime import timedelta
from ats.models import Application, Job, Office, Audit
from ats.intents import classify
from tests.intent_bench import evaluate


class Operations(TestCase):
    def setUp(self):
        cache.clear()
        self.client.force_login(User.objects.create_user("hr", is_staff=True))
        Office.objects.create(name="Synthetic", approved=True, demo=True)
        self.a = Application.objects.create(
            name="Example",
            job=Job.objects.create(title="Sales", state="Published"),
            source="Apna",
            notice="Two weeks",
            skills="CRM",
            languages="Hindi",
            imported=timezone.now(),
            expires_on=timezone.localdate() + timedelta(days=5),
        )
        self.p = f"/hr/person/{self.a.id}/"
        self.c = Client()

    def issue(self, keys):
        res = self.client.post(
            self.p + "invite/", dict(purpose="checkin", permission="yes", fields=keys)
        )
        return res.context["url"].split("#")[1]

    def open(self, keys):
        code = self.issue(keys)
        self.assertEqual(self.c.post("/invitation/", dict(code=code)).url, "/checkin/")
        self.assertEqual(self.c.get("/portal/").status_code, 302)
        self.c.post("/checkin/", dict(lang="en", agree="on"))

    def test_entry_and_scope(self):
        self.assertContains(self.c.get("/"), "HR sign in")
        self.assertEqual(self.client.get("/").url, "/hr/")
        self.assertContains(self.c.get("/careers/"), "View role")
        self.assertEqual(self.c.get("/checkin/").status_code, 404)
        self.assertEqual(
            self.c.post("/status/", dict(key=self.a.reference)).status_code, 200
        )
        self.assertNotContains(self.c.get("/invitation/"), "Two weeks")

    def test_gaps_only(self):
        checklist = self.client.get(self.p).context["checklist"]
        fields = [k for k, label, checked in checklist if checked]
        self.assertEqual(fields, ["interest", "availability"])
        self.open(fields)
        self.assertContains(self.c.get("/checkin/"), "interested in discussing")
        self.c.post("/checkin/", dict(field="interest", answer="Interested"))
        self.assertContains(self.c.get("/checkin/"), "available for an interview")
        self.c.post("/checkin/", dict(field="availability", answer="Weekend"))
        self.assertContains(self.c.get("/checkin/"), "Thank you")
        self.a.refresh_from_db()
        self.assertEqual(
            (self.a.notice, self.a.availability, self.a.interest),
            ("Two weeks", "Weekend", "Interested"),
        )
        self.assertEqual(len(self.a.review["contacts"]), 2)
        self.assertEqual(self.a.stage, "Applied")
        self.assertEqual(self.c.get("/checkin/").status_code, 404)

    def test_decline_ends_questions(self):
        self.open(["interest", "availability"])
        self.assertContains(
            self.c.post("/checkin/", dict(field="interest", answer="Not interested")),
            "Thank you",
        )
        self.a.refresh_from_db()
        self.assertEqual(self.a.stage, "Applied")
        self.assertEqual(
            self.client.post(
                self.p + "invite/",
                dict(purpose="checkin", fields=["notice"], permission="on"),
            ).status_code,
            403,
        )

    def test_changed_values_and_skips(self):
        self.open(["availability", "notice"])
        self.client.post(
            self.p + "contact/",
            dict(
                contact="Contacted",
                interest="Interested",
                availability="Monday",
                channel="Email",
                contact_notes="Requested time",
            ),
        )
        self.c.post("/checkin/", dict(field="availability", answer="Tuesday"))
        self.assertContains(self.c.get("/checkin/"), "notice")
        self.c.post("/checkin/", dict(field="notice", skip="1"))
        self.a.refresh_from_db()
        self.assertEqual((self.a.availability, self.a.notice), ("Monday", "Two weeks"))
        self.assertContains(self.client.get(self.p), "Requested time")

    def test_token_expiry_and_revocation(self):
        code = self.issue(["interest"])
        self.client.post(self.p + "invite/", dict(revoke=1))
        self.assertEqual(self.c.post("/invitation/", dict(code=code)).status_code, 400)
        code = self.issue(["availability"])
        Application.objects.update(
            invitation_until=timezone.now() - timedelta(seconds=1)
        )
        self.assertEqual(self.c.post("/invitation/", dict(code=code)).status_code, 400)

    def test_intent_regression(self):
        self.assertEqual(evaluate(), (36, []))

    def test_copilot(self):
        url = "/hr/copilot/"
        self.assertEqual(self.c.get(url).status_code, 302)
        self.c.force_login(User.objects.create_user("candidate"))
        self.assertEqual(
            self.c.post(
                url, dict(candidate=self.a.pk, question="Summarize this profile")
            ).status_code,
            302,
        )
        for q, text in [
            ("Summarize this profile", "Two weeks"),
            ("Show contact and interview status", "Not contacted"),
            ("Compare recruitment sources", "Recruitment totals"),
            ("Find candidates with CRM skills", "Matches"),
            ("Draft an interview invite", "Draft for review"),
            ("Rank applicants", "cannot make hiring decisions"),
        ]:
            res = self.client.post(url, dict(candidate=self.a.pk, question=q))
            self.assertContains(res, text)
            self.assertNotContains(res, self.a.reference)
        self.assertFalse(Audit.objects.filter(action__contains="Two weeks").exists())
        self.a.refresh_from_db()
        self.assertEqual(self.a.stage, "Applied")
        Application.objects.update(expires_on=timezone.localdate())
        self.assertEqual(
            self.client.post(
                url, dict(candidate=self.a.pk, question="Show candidate facts")
            ).status_code,
            404,
        )

    def test_comparison(self):
        self.client.post(
            self.p + "contact/", dict(contact="Contacted", interest="Interested")
        )
        summary = self.client.get("/hr/reports/").context["comparison"]
        self.assertEqual(
            (summary[0]["contacted"], summary[0]["interested"], summary[0]["cph"]),
            (1, 1, "—"),
        )
