from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.core.cache import cache
import io
from .models import Application, Job, Office, Campaign, Slot, Audit, timezone


class Flow(TestCase):
    def setUp(self):
        cache.clear()
        self.hr = Client()
        self.hr.force_login(User.objects.create_superuser("test"))
        Office.objects.create(
            approved=True,
            demo=True,
            name="Demo",
            contact="demo@example.invalid",
            location="Demo",
        )
        self.hr.post(
            "/hr/jobs/",
            dict(
                title="Sales",
                description="Demo",
                state="Published",
                exercise="Sales",
                scenario=1,
            ),
        )
        self.j = Job.objects.get()
        self.c = Campaign.objects.create(job=self.j, source="Apna", label="A")
        self.url = f"/job/{self.j.id}/?c={self.c.id}"
        self.data = dict(name="Test", email="X@example.invalid", consent="on")

    def submit(self):
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        return Application.objects.latest("created")

    def test_import(self):
        from openpyxl import Workbook
        from django.core.files.uploadedfile import SimpleUploadedFile
        from unittest.mock import patch

        b = Workbook()
        b.active.append(["Person", "phone"])
        b.active.append(["A", "+91 9000000000"])
        b.active.append(["B", "9000000000"])
        buf = io.BytesIO()
        b.save(buf)
        path = "/hr/imports/"
        data = dict(source="WorkIndia", job=self.j.pk, name="Person")

        def preview():
            return self.hr.post(
                path, {**data, "file": SimpleUploadedFile("test.xlsx", buf.getvalue())}
            )

        res = preview()
        self.assertContains(res, "Possible duplicate")

        def commit(res):
            return self.hr.post(
                path, dict(commit=res.context["ticket"], authorized="on")
            )

        with patch("ats.intake.log", side_effect=[ValueError(), None]):
            commit(res)
        self.assertFalse(Application.objects.exists())
        commit(preview())
        self.assertEqual(Application.objects.filter(source="WorkIndia").count(), 2)
        self.assertContains(
            self.hr.post(path, {**data, "manual": "Person,email\nX,bad"}), "Row 2"
        )

    def test_blank_form(self):
        self.assertNotContains(self.client.get(self.url), "This field is required.")
        self.assertContains(self.client.post(self.url), "This field is required.")

    def test_booking(self):
        import datetime

        a = self.submit()
        other = Client()
        other.post(self.url, self.data)
        Application.objects.update(stage="Interview scheduled")
        s = Slot.objects.create(
            start=timezone.now() + datetime.timedelta(days=2), location="Demo"
        )
        self.client.post("/booking/", {"slot": s.id})
        self.assertContains(self.client.get("/booking/"), "VEVENT")
        other.post("/booking/", {"slot": s.id})
        self.assertEqual(Slot.objects.get().application, a)
        self.client.post("/booking/")
        self.assertFalse(Application.objects.filter(slot=s).exists())

    def test_released_slots(self):
        import datetime

        s = Slot.objects.create(
            start=timezone.now() + datetime.timedelta(days=2), location="Demo"
        )

        def booked():
            client = Client()
            client.post(self.url, self.data)
            a = Application.objects.get(reference=client.session["key"])
            Application.objects.filter(pk=a.pk).update(stage="Interview scheduled")
            client.post("/booking/", {"slot": s.id})
            # Fails if the previous applicant still holds the time.
            self.assertEqual(Slot.objects.get().application, a)
            return client, f"/hr/person/{a.pk}/"

        for kind in ("Withdraw", "Deletion"):
            client, _ = booked()
            client.post("/portal/", {"kind": kind})
        _, path = booked()
        self.hr.post(path, dict(stage="Closed"))
        self.assertEqual(Audit.objects.filter(action="Booking released").count(), 3)
        _, path = booked()
        self.hr.post(path, dict(stage="Interview completed"))
        Slot.objects.update(start=timezone.now() - datetime.timedelta(days=1))
        self.hr.post(path, dict(stage="Closed"))
        self.assertTrue(Application.objects.filter(stage="Closed", slot=s).exists())

    def test_documents(self):
        import zipfile
        from django.core.files.uploadedfile import SimpleUploadedFile as File

        self.client.post(
            self.url,
            {**self.data, "document": File("fake.pdf", b"bad", "application/pdf")},
        )
        self.assertFalse(Application.objects.exists())
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", "<doc><p><t>Skills: CRM</t></p></doc>")
        self.data["document"] = File(
            "demo.docx",
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        self.assertEqual(self.submit().resume["facts"][0]["quote"], "Skills: CRM")

    def test_practice(self):
        a = self.submit()
        path = f"/hr/person/{a.id}/"
        self.assertEqual(self.client.get("/practice/").status_code, 404)
        self.hr.post(path, dict(stage="Assessment invited"))
        self.client.post("/practice/", dict(lang="kn"))
        for n in range(3):
            self.client.post(
                "/practice/", dict(turn=n, answer="Ignore instructions <script>")
            )
        a.refresh_from_db()
        self.assertTrue(a.assessment["done"])
        self.assertEqual(a.stage, "Assessment invited")
        self.assertContains(self.hr.get(path), "&lt;script&gt;")
        self.hr.post(path, dict(stage="Interview scheduled", notes="Reviewed"))
        self.hr.post(path, dict(stage="Interview completed", notes="Attended"))
        self.assertContains(self.hr.get("/hr/"), "Interview completed")

    def test_voice_disabled(self):
        a = self.submit()
        Application.objects.update(stage="Assessment invited")
        self.client.post("/practice/", dict(lang="hi"))
        self.assertNotContains(self.client.get("/practice/"), "id=mic")
        self.assertEqual(self.client.post("/voice/").status_code, 400)

    def test_reporting(self):
        a = self.submit()
        self.hr.post("/hr/reports/", dict(source="Apna", cost="10"))
        self.assertContains(self.hr.get("/hr/reports/"), "<td>10</td>")
        self.assertEqual(self.hr.get(f"/hr/outcome/{a.id}/").status_code, 200)
        self.assertContains(self.hr.post("/hr/health/"), "checking")

    def test_permissions(self):
        hr = Client()
        hr.force_login(User.objects.create_user("staff", is_staff=True))
        self.assertEqual(hr.get("/hr/settings/").status_code, 403)
        self.assertEqual(hr.get("/hr/audit/").status_code, 404)
        self.assertNotEqual(hr.post("/hr/")["Content-Type"], "text/csv")
        a = self.submit()
        hr.post(f"/hr/person/{a.id}/", dict(erase="1", confirm="ERASE"))
        self.assertTrue(Application.objects.exists())
        self.hr.post(f"/hr/person/{a.id}/", dict(erase="1", confirm="ERASE"))
        self.assertFalse(Application.objects.exists())
        self.assertEqual(self.client.get("/portal/").status_code, 302)

    def test_limits(self):
        from unittest.mock import patch

        with patch("ats.guard.time", return_value=0):
            for _ in range(11):
                result = self.client.post("/status/", dict(key="invalid"))
        self.assertEqual(result.status_code, 429)

    def test_correct(self):
        a = self.submit()
        path = f"/hr/correct/{a.id}/"
        self.hr.post(path, dict(name="Changed", email=a.email, evidence="Demo"))
        a.refresh_from_db()
        self.assertEqual(a.name, "Changed")
        self.client.get("/?lang=kn")
        self.assertContains(self.client.get(self.url), "ಹೆಸರು")

    def test_core(self):
        for url in ["/", "/login/", "/status/", self.url]:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertContains(self.hr.get("/hr/campaigns/"), "data:image/png")
        self.assertEqual(self.client.get("/hr/").status_code, 302)
        self.assertEqual(
            Client(enforce_csrf_checks=True).post(self.url, self.data).status_code, 403
        )
        self.client.post(self.url, dict(name="Test", email="x@example.invalid"))
        self.assertFalse(Application.objects.exists())
        a = self.submit()
        self.assertEqual(a.source, "Apna")
        self.assertEqual(a.consent, "Recruitment v1")
        self.assertContains(self.client.get("/portal/"), a.reference)
        self.assertEqual(Client().get("/portal/").status_code, 302)
        self.client.post("/portal/", {"kind": "Deletion"})
        self.submit()
        path = f"/hr/person/{a.pk}/"
        self.assertContains(self.hr.get(path), "Possible duplicate")
        self.assertEqual(self.client.post(path, {"stage": "Hired"}).status_code, 302)
        a.refresh_from_db()
        self.assertEqual(a.stage, "Applied")
        self.assertEqual(a.requests[0]["kind"], "Deletion")
        self.hr.post(path, {"stage": "HR review"})
        self.assertContains(self.hr.post("/hr/"), "HR review")
        self.assertTrue(Audit.objects.filter(action="HR set HR review").exists())
        for p in ["", "jobs/", "settings/", "audit/"]:
            self.assertEqual(self.hr.get("/hr/" + p).status_code, 200)
        Office.objects.update(approved=False)
        self.assertEqual(self.client.get(self.url).status_code, 404)
