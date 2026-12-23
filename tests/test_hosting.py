"""Hosting, staff accounts and larger workspaces. Synthetic data only."""

import csv, os, re, subprocess, sys
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch
from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from ats.models import Application, Audit, ImportBatch, Job, Office, Slot
from ats.templatetags.clock import when
from ats.templatetags.money import rupees

PASSWORD = "a long synthetic password"


def run(command, *args, **options):
    out = StringIO()
    call_command(command, *args, stdout=out, **options)
    return out.getvalue().strip()


class Settings(SimpleTestCase):
    """A half-configured server must refuse to start."""

    good = dict(
        HIRELOCAL_PRODUCTION="1",
        HIRELOCAL_HOSTS="hr.example.invalid",
        SECRET_KEY="k" * 50,
        PGHOST="db",
        PGDATABASE="app",
        PGUSER="app",
        PGPASSWORD="x",
    )

    def load(self, **changes):
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("PG", "HIRELOCAL", "SECRET_KEY", "HTTPS"))
        }
        env.update({k: v for k, v in {**self.good, **changes}.items() if v is not None})
        code = (
            "import hire.settings as s;"
            "print(s.ALLOWED_HOSTS, s.SESSION_COOKIE_SECURE, s.SECURE_SSL_REDIRECT,"
            " s.SESSION_COOKIE_NAME, s.PUBLIC_URL)"
        )
        return subprocess.run(
            [sys.executable, "-c", code],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
        )

    def test_complete(self):
        out = self.load().stdout
        self.assertIn("'hr.example.invalid'", out)
        self.assertIn("True True __Host-session https://hr.example.invalid", out)

    def test_incomplete(self):
        for change, problem in [
            (dict(SECRET_KEY="short"), "SECRET_KEY"),
            (dict(PGHOST=None), "PGHOST"),
            (dict(PGPASSWORD=None), "PGPASSWORD"),
            (dict(HIRELOCAL_HOSTS=None), "HIRELOCAL_HOSTS"),
            (dict(HIRELOCAL_HOSTS="*"), "HIRELOCAL_HOSTS"),
            (dict(HIRELOCAL_HOSTS=".example.invalid"), "HIRELOCAL_HOSTS"),
        ]:
            with self.subTest(change):
                result = self.load(**change)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Production needs", result.stderr)
                self.assertIn(problem, result.stderr.strip().splitlines()[-1])


class Workspace(TestCase):
    def setUp(self):
        cache.clear()
        self.office = Office.objects.create(
            name="Synthetic Homes", contact="hr@example.invalid", approved=True
        )
        self.admin = User.objects.create_superuser("owner@example.invalid")
        self.client.force_login(self.admin)

    def link(self, response):
        path = re.search(r"https?://[^/]+(/set-password/\S+?/)<", response.text)
        return path.group(1)

    def choose(self, path, password=PASSWORD):
        person = Client()
        form = person.get(path, follow=True)
        url = form.request["PATH_INFO"]
        return person.post(url, dict(new_password1=password, new_password2=password))


class Team(Workspace):
    def add(self, email="Asha@Example.invalid", role="hr"):
        response = self.client.post(
            "/hr/team/", dict(name="Asha", email=email, role=role)
        )
        return User.objects.get(username=email.lower()), self.link(response)

    def test_new_person_chooses_password(self):
        person, path = self.add()
        self.assertFalse(person.has_usable_password())
        self.assertEqual(self.choose(path, "short").status_code, 200)
        self.assertRedirects(
            self.choose(path), "/login/", fetch_redirect_response=False
        )
        visitor = Client()
        signed_in = visitor.post(
            "/login/", dict(username=" ASHA@example.invalid ", password=PASSWORD)
        )
        self.assertRedirects(signed_in, "/hr/", fetch_redirect_response=False)
        self.assertEqual(visitor.get("/hr/").status_code, 200)
        # The link works once, and HR staff cannot open administrator pages.
        self.assertContains(Client().get(path, follow=True), "already used")
        for url in ("/hr/team/", f"/hr/team/{self.admin.pk}/", "/hr/settings/"):
            self.assertIn(visitor.get(url).status_code, (302, 403))
        actions = set(Audit.objects.values_list("action", flat=True))
        self.assertLessEqual({"Added team member", "Set password from link"}, actions)
        self.assertFalse(Audit.objects.filter(action__contains="set-password/"))

    def test_roles(self):
        person, _ = self.add()
        url = f"/hr/team/{person.pk}/"

        def can():
            user = User.objects.get(pk=person.pk)
            return user.has_perm("ats.add_importbatch"), user.is_superuser

        self.assertEqual(can(), (False, False))
        for role, expected in [
            ("import", (True, False)),
            ("admin", (True, True)),
            ("hr", (False, False)),
        ]:
            self.client.post(url, dict(action="role", role=role))
            self.assertEqual(can(), expected)
            self.assertContains(self.client.get("/hr/team/"), f'value="{role}" select')
        self.assertEqual(
            self.client.post(url, dict(action="role", role="owner")).status_code, 400
        )
        self.assertContains(
            self.client.post(
                "/hr/team/", dict(name="Two", email="ASHA@example.invalid", role="hr")
            ),
            "already has an account",
        )

    def test_disabling_ends_access(self):
        person, path = self.add()
        self.choose(path)
        session = Client()
        session.post("/login/", dict(username=person.username, password=PASSWORD))
        self.assertEqual(session.get("/hr/").status_code, 200)
        self.client.post(f"/hr/team/{person.pk}/", dict(action="disable"))
        self.assertEqual(session.get("/hr/").status_code, 302)
        self.assertEqual(
            self.client.post(f"/hr/team/{person.pk}/", dict(action="link")).status_code,
            400,
        )
        self.client.post(f"/hr/team/{person.pk}/", dict(action="enable"))
        renewed = self.client.post(f"/hr/team/{person.pk}/", dict(action="link"))
        self.assertEqual(self.choose(self.link(renewed)).status_code, 302)

    def test_last_administrator_stays(self):
        url = f"/hr/team/{self.admin.pk}/"
        for data in (dict(action="disable"), dict(action="role", role="hr")):
            self.assertContains(
                self.client.post(url, data, follow=True), "another administrator"
            )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active and self.admin.is_superuser)
        # A candidate or other non-staff account never appears here.
        outsider = User.objects.create_user("outsider")
        self.assertEqual(
            self.client.post(
                f"/hr/team/{outsider.pk}/", dict(action="link")
            ).status_code,
            404,
        )

    def test_change_password(self):
        self.admin.set_password(PASSWORD)
        self.admin.save()
        self.client.force_login(self.admin)
        new = PASSWORD + " two"
        data = dict(old_password=PASSWORD, new_password1=new, new_password2=new)
        with override_settings(DEMO=True):
            self.assertEqual(self.client.post("/hr/password/", data).status_code, 403)
        self.assertRedirects(
            self.client.post("/hr/password/", data),
            "/hr/",
            fetch_redirect_response=False,
        )
        self.assertTrue(User.objects.get(pk=self.admin.pk).check_password(new))
        self.assertEqual(Client().get("/hr/password/").status_code, 302)


class Requests(Workspace):
    def test_health(self):
        with self.assertNumQueries(1):
            response = Client().get("/healthz/")
        self.assertEqual((response.status_code, response.text), (200, "ok"))

    def test_limits_reset_each_minute(self):
        def attempt(minute, ip="192.0.2.1", path="/login/"):
            with patch("ats.guard.time", return_value=minute * 60):
                return Client(REMOTE_ADDR=ip).post(path).status_code

        self.assertEqual([attempt(1) for _ in range(11)].count(429), 1)
        # Another visitor, another kind of page and the next minute are unaffected.
        self.assertEqual(attempt(1, ip="192.0.2.2"), 200)
        self.assertNotEqual(attempt(1, path="/portal/"), 429)
        self.assertEqual(attempt(2), 200)
        # Every sign-in style path shares one allowance.
        for _ in range(9):
            attempt(3, path="/set-password/x/y/")
        self.assertEqual([attempt(3), attempt(3)], [200, 429])

    def test_link_preview(self):
        job = Job.objects.create(
            title="Sales <Lead>", description="Meet buyers.", state="Published"
        )
        page = Client().get(f"/job/{job.pk}/")
        self.assertContains(page, "<title>Sales &lt;Lead&gt; · Synthetic Homes</title>")
        self.assertContains(page, 'og:title" content="Sales &lt;Lead&gt; · Synthetic')

    def test_notice_names_the_company(self):
        def notice():
            return Client().get("/careers/").text.split("id=privacy")[1]

        self.assertIn("Synthetic Homes uses your contact details", notice())
        self.assertNotIn("More from", notice())
        details = {
            "name": "Synthetic Homes",
            "contact": "hr@example.invalid",
            "location": "Pune",
            "retention_days": 90,
            "privacy": "Ask <b>us</b>. https://example.invalid/privacy",
        }
        self.client.post("/hr/settings/", {**details, "approved": "on"})
        self.assertIn("More from Synthetic Homes", notice())
        self.assertIn("&lt;b&gt;us", notice())
        self.assertIn('href="https://example.invalid/privacy"', notice())
        self.client.post("/hr/settings/", details)
        self.assertNotIn("example.invalid", notice())
        self.assertNotContains(Client().get("/careers/"), "BENGALURU")

    def test_invitation_mentions_this_computer_only_when_local(self):
        a = Application.objects.create(
            name="Example", job=Job.objects.create(title="Sales"), source="Direct"
        )
        url = f"/hr/person/{a.pk}/invite/"
        data = dict(purpose="checkin", permission="on", fields=["notice"])
        self.assertContains(self.client.post(url, data), "this computer only")
        with override_settings(HOSTS=["hr.example.invalid"]):
            self.assertNotContains(self.client.post(url, data), "this computer only")


class Interviews(Workspace):
    def setUp(self):
        super().setUp()
        self.job = Job.objects.create(title="Sales", state="Published")
        self.slot = Slot.objects.create(
            start=timezone.now() + timedelta(days=2), location="Office"
        )
        self.a = Application.objects.create(
            name="Example",
            job=self.job,
            source="Direct",
            stage="Interview scheduled",
            slot=self.slot,
        )

    def booked(self):
        self.a.refresh_from_db()
        return self.a.slot_id == self.slot.pk

    def test_cancel_then_remove(self):
        url = f"/hr/interviews/{self.slot.pk}/"
        self.assertContains(self.client.get("/hr/interviews/"), "Cancel booking")
        self.client.post(url, dict(remove=""))
        self.assertTrue(self.booked())
        self.client.post(url, dict(cancel=""))
        self.assertFalse(self.booked())
        self.assertContains(self.client.get("/hr/interviews/"), "Open for booking")
        self.client.post(url, dict(remove=""))
        self.assertFalse(Slot.objects.exists())
        self.assertEqual(self.client.post(url, dict(remove="")).status_code, 404)

    def test_past_interviews_are_history(self):
        Slot.objects.update(start=timezone.now() - timedelta(hours=1))
        url = f"/hr/interviews/{self.slot.pk}/"
        self.assertEqual(self.client.post(url, dict(cancel="")).status_code, 404)
        self.assertTrue(self.booked())
        self.assertContains(self.client.get("/hr/interviews/"), "Past interviews")

    def test_declining_frees_the_time(self):
        url = f"/hr/person/{self.a.pk}/contact/"
        for data in (
            dict(contact="Contacted", interest="Not interested"),
            dict(contact="Do not contact", interest="Interested"),
        ):
            Application.objects.update(slot=self.slot)
            self.client.post(url, data)
            self.assertFalse(self.booked())

    def test_candidate_decline_frees_the_time(self):
        res = self.client.post(
            f"/hr/person/{self.a.pk}/invite/",
            dict(purpose="checkin", permission="on", fields=["interest"]),
        )
        person = Client()
        person.post("/invitation/", dict(code=res.context["url"].split("#")[1]))
        person.post("/checkin/", dict(lang="en", agree="on"))
        person.post("/checkin/", dict(field="interest", answer="Not interested"))
        self.assertFalse(self.booked())


class Lists(Workspace):
    def test_long_lists_are_paged(self):
        job = Job.objects.create(title="Sales", state="Published")
        Application.objects.bulk_create(
            Application(name=f"Person {n:03}", job=job, source="Direct")
            for n in range(120)
        )
        page = self.client.get("/hr/?source=Direct")
        self.assertEqual(len(page.context["rows"]), 50)
        self.assertContains(page, "Page 1 of 3")
        self.assertContains(page, "?source=Direct&amp;page=2")
        self.assertContains(page, "Applied · 120")
        last = self.client.get("/hr/?source=Direct&page=3")
        self.assertEqual(len(last.context["rows"]), 20)
        seen = {
            a.pk
            for n in (1, 2, 3)
            for a in self.client.get(f"/hr/?page={n}").context["rows"]
        }
        self.assertEqual(len(seen), 120)
        export = self.client.post("/hr/?source=Direct&page=2")
        self.assertEqual(len(export.text.strip().splitlines()), 121)
        with CaptureQueriesContext(connection) as queries:
            self.client.get("/hr/")
        self.assertLess(len(queries), 25)

    def test_full_copy(self):
        """A company can take everything recorded about its applicants with it."""
        slot = Slot.objects.create(start=timezone.now(), location="Site office")
        a = Application.objects.create(
            job=Job.objects.create(title="Sales", question="Two-wheeler?"),
            source="Apna",
            slot=slot,
            name="=Asha",
            email="asha@example.invalid",
            phone="9000000001",
            answer="Yes, with licence",
            resume=dict(text="ಅನುಭವ" + "x" * 40000),
            events=[
                dict(stage="Offer", time="2026-12-22T12:31:35+00:00", notes="Good")
            ],
            requests=[dict(kind="Access", time="2026-12-22T12:31:35+00:00")],
            assessment=dict(turns=[dict(prompt="Budget?", quote="May I\nask first")]),
            review=dict(
                contacts=[dict(at="22 Dec 2026 18:01 IST", notes="2026-12-22")],
                employment=dict(attended=True, joining="2026-09-01", day90=False),
            ),
        )
        content = self.client.post("/hr/?q=asha", dict(full=1)).getvalue().decode()
        self.assertTrue(content.startswith("\ufeffApplication,Name,"))
        (row,) = csv.DictReader(StringIO(content.removeprefix("\ufeff"), newline=""))
        for column, value in {
            "Application": str(a.pk),
            "Name": "'=Asha",
            "Phone": "9000000001",
            "Question": "Two-wheeler?",
            "Answer": "Yes, with licence",
            "Interview": str(slot),
            "Contact history": "22 Dec 2026 18:01 IST · 2026-12-22",
            "Exercise": "Budget? · May I\nask first",
            "Decisions": "22 Dec 2026, 18:01 · Offer · Good",
            "Outcome": "Candidate attended · yes\nJoining · 2026-09-01",
            "Privacy requests": "22 Dec 2026, 18:01 · Access",
        }.items():
            self.assertEqual(row[column], value)
        self.assertEqual(
            row["Résumé text"] + row["Résumé text, continued"], a.resume["text"]
        )
        self.assertLess(max(map(len, row.values())), 32767)
        self.assertEqual(
            Audit.objects.latest("created").action, "Downloaded full copy · 1"
        )
        empty = self.client.post("/hr/?q=nobody", dict(full=1)).getvalue().decode()
        self.assertEqual(len(empty.strip().splitlines()), 1)

    def test_overdue_applications(self):
        job = Job.objects.create(title="Sales")
        old = timezone.localdate() - timedelta(days=90)
        for name, applied, stage in [
            ("Old one", old, "Closed"),
            ("Old two", old - timedelta(days=9), "Applied"),
            ("Joined", old, "Hired"),
            ("Recent", old + timedelta(days=1), "Closed"),
        ]:
            Application.objects.create(
                name=name, job=job, source="Direct", applied=applied, stage=stage
            )

        def names():
            return set(Application.objects.values_list("name", flat=True))

        everyone = names()
        self.assertContains(
            self.client.get("/hr/"), "2 applications passed your 90-day limit"
        )
        page = self.client.get("/hr/?queue=due")
        self.assertEqual({a.name for a in page.context["rows"]}, {"Old one", "Old two"})
        self.assertContains(page, "Type ERASE 2")
        # A wrong number, a missing list and other staff change nothing.
        for url, confirm in [
            ("/hr/?queue=due", "ERASE"),
            ("/hr/?queue=due", "ERASE 3"),
            ("/hr/?queue=due&stage=Offer", "ERASE 0"),
            ("/hr/", "ERASE 4"),
        ]:
            self.client.post(url, dict(erase=1, confirm=confirm))
            self.assertEqual(names(), everyone)
        staff = Client()
        staff.force_login(User.objects.create_user("staff", is_staff=True))
        self.assertNotContains(staff.get("/hr/?queue=due"), "90-day limit")
        for data in (dict(erase=1, confirm="ERASE 2"), dict(full=1)):
            answer = staff.post("/hr/?queue=due", data)
            self.assertNotIn("text/csv", answer["Content-Type"])
        self.assertEqual(names(), everyone)
        gone = str(Application.objects.get(name="Old one").pk)
        self.client.post(
            "/hr/?queue=due&stage=Closed", dict(erase=1, confirm="ERASE 1")
        )
        self.assertEqual(names(), everyone - {"Old one"})
        entry = Audit.objects.get(action="Erased application")
        self.assertEqual(entry.target, gone)

    def test_setup_steps(self):
        Office.objects.update(approved=False)
        page = self.client.get("/hr/")
        self.assertContains(page, "Set up your workspace")
        self.assertNotContains(page, "<span class=tag>Done</span>")
        Office.objects.update(approved=True)
        job = Job.objects.create(title="Sales", state="Published")
        self.assertContains(
            self.client.get("/hr/"), "<span class=tag>Done</span>", count=2
        )
        Application.objects.create(name="Example", job=job, source="Direct")
        self.assertNotContains(self.client.get("/hr/"), "Set up your workspace")

    def test_dates_read_naturally(self):
        self.assertEqual(when("2026-12-22T12:31:35.730151+00:00"), "22 Dec 2026, 18:01")
        for value in ("", None, "22 Dec 2026 18:01 IST", "2026-99-99T00:00"):
            self.assertEqual(when(value), value or "")

    def test_amounts_are_grouped_the_indian_way(self):
        for amount, shown in [
            ("10", "10"),
            ("999.5", "999.50"),
            ("9000.00", "9,000"),
            ("125000", "1,25,000"),
            ("12345678.25", "1,23,45,678.25"),
        ]:
            self.assertEqual(rupees(Decimal(amount)), shown)
        for value in (12, 3.5, "—", None):
            self.assertIs(rupees(value), value)


class Commands(TestCase):
    def setUp(self):
        cache.clear()

    def test_setup_client(self):
        url = run("setup_client", company="Synthetic Homes", email="HR@example.invalid")
        self.assertRegex(url, r"^http://127\.0\.0\.1:8000/set-password/")
        self.assertFalse(Office.objects.get().approved)
        self.assertTrue(User.objects.get(username="hr@example.invalid").is_superuser)
        self.assertEqual(Client().get(url[21:], follow=True).status_code, 200)
        self.assertIn("/set-password/", run("password_link", "HR@example.invalid"))
        with self.assertRaises(CommandError):
            run("setup_client", company="Again", email="again@example.invalid")
        with self.assertRaises(CommandError):
            run("password_link", "nobody@example.invalid")

    def test_setup_client_checks_email(self):
        with self.assertRaises(CommandError):
            run("setup_client", company="Synthetic Homes", email="not an email")
        self.assertFalse(User.objects.exists())

    @patch.dict(os.environ, HIRELOCAL_DEMO_PASSWORD=PASSWORD)
    def test_demo(self):
        with override_settings(PRODUCTION=True), self.assertRaises(CommandError):
            run("demo")
        run("demo")
        self.assertEqual(Application.objects.count(), 30)
        self.assertFalse(
            Slot.objects.filter(start__gt=timezone.now(), start__minute__gt=0).exists()
        )
        client = Client()
        self.assertTrue(client.login(username="demo", password=PASSWORD))
        for path in ("", "integrations/", "reports/", "interviews/", "campaigns/"):
            self.assertEqual(client.get("/hr/" + path).status_code, 200)
        for a in Application.objects.all():
            page = client.get(f"/hr/person/{a.pk}/")
            self.assertEqual(page.status_code, 200)
            self.assertNotContains(page, "+00:00")
            for event in a.events:
                self.assertLess(event["time"], timezone.now().isoformat())
        Job.objects.create(title="Visitor's change")
        with self.assertRaises(CommandError):
            run("demo", reset=True)
        with override_settings(DEMO=True):
            run("demo", reset=True)
        self.assertFalse(Job.objects.filter(title="Visitor's change").exists())
        self.assertEqual(client.get("/hr/").status_code, 302)

    def test_reset_never_touches_a_company(self):
        Office.objects.create(name="Real company", contact="hr@example.invalid")
        with override_settings(DEMO=True, PRODUCTION=True):
            with self.assertRaises(CommandError):
                run("demo", reset=True)
        self.assertEqual(Office.objects.get().name, "Real company")

    def test_housekeeping(self):
        job = Job.objects.create(title="Sales")
        for days in (-1, 5):
            Application.all_records.create(
                name="Example",
                job=job,
                source="Apna",
                batch=ImportBatch.objects.create(source="Apna", status="Imported"),
                expires_on=timezone.localdate() + timedelta(days=days),
            )
        self.assertIn("erased: 1", run("housekeeping"))
        self.assertEqual(Application.all_records.count(), 1)

    def test_restored_copy_forgets_erased_people(self):
        job = Job.objects.create(title="Sales")
        kept, gone = (
            Application.objects.create(name=name, job=job, source="Direct")
            for name in ("Kept", "Gone")
        )
        with patch("sys.stdin", StringIO(f"{gone.pk}\n")):
            self.assertIn("Erased again: 1", run("housekeeping", erased=True))
        self.assertEqual(list(Application.all_records.all()), [kept])
        with patch("sys.stdin", StringIO("\n")):
            self.assertIn("Erased again: 0", run("housekeeping", erased=True))
        self.assertEqual(Application.all_records.count(), 1)
