import datetime as dt, io, os, tempfile
from pathlib import Path
from unittest.mock import patch
from django.test import TestCase, Client
from django.contrib.auth.models import User, Permission
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile as File
from django.utils import timezone
from openpyxl import Workbook
from ats.models import Office, Application, Job, ImportBatch, MatchReview, Source, Audit
from ats.providers import BOARDS, ConnectionUnavailable, CSVProvider
from ats.expiry import purge_expired
from scripts.synthetic_exports import generate


class IntakeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.office = Office.objects.create(name="Example", demo=True, approved=True)
        self.job = Job.objects.create(title="Sales")
        self.hr = User.objects.create_superuser("admin")
        self.client.force_login(self.hr)
        self.path = "/hr/imports/"
        self.today = timezone.localdate()
        self.csv = f"Candidate name,Mobile no,Email id,Date applied,Candidate ID\nDemo,+91 9876543210,A@example.invalid,{self.today},A"

    def preview(self, files=None, source="Apna", job=None, **extra):
        return self.client.post(
            self.path,
            {
                "job": (job or self.job).pk,
                "source": source,
                "file": files or [File("demo.csv", self.csv.encode())],
                **extra,
            },
        )

    def save(self, p):
        self.assertIn("ticket", p.context)
        return self.client.post(
            self.path, dict(commit=p.context["ticket"], authorized="on")
        )

    def test_fixtures_and_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            generate(Path(tmp))
            for source, name in [
                ("Apna", "apna-synthetic.csv"),
                ("WorkIndia", "workindia-synthetic.xlsx"),
            ]:
                res = self.preview(
                    [File(name, (Path(tmp) / name).read_bytes())], source
                )
                self.assertContains(res, "Header on row 2")
                if source == "WorkIndia":
                    self.assertContains(res, "Possible duplicate")
                self.save(res)
        self.assertEqual(Application.objects.count(), 4)
        self.assertEqual(self.client.get("/hr/reports/").context["cross"], 1)
        a = Application.objects.get(external_id="DEMO-A1")
        self.assertEqual(
            (a.qualification, a.languages, a.external_job_id),
            ("Demo diploma", "English, Kannada", "JOB-A"),
        )
        self.assertNotIn("Ignored", str(a.__dict__))
        self.assertContains(self.client.get("/hr/integrations/"), "Not connected")
        self.assertContains(
            self.client.get("/hr/integrations/Apna/history/"), "Imported"
        )

    def test_repeat_preserves_notes_and_jobs(self):
        self.save(self.preview())
        a = Application.objects.get()
        self.client.post(f"/hr/person/{a.pk}/", dict(stage="HR review", notes="Keep"))
        for _ in range(2):
            p = self.preview()
            self.assertContains(p, "Already imported")
            self.save(p)
        self.assertEqual(Application.objects.get().events[0]["notes"], "Keep")
        self.save(self.preview(job=Job.objects.create(title="Marketing")))
        self.assertEqual(Application.objects.count(), 2)
        self.assertEqual(ImportBatch.objects.filter(status="Repeated").count(), 2)

    def test_phone_and_match_resolution(self):
        self.save(self.preview())
        a = Application.objects.get()
        self.csv = (
            self.csv.replace("+91 9876543210", "09876543210")
            .replace("A@example.invalid", "")
            .replace(",A\n", ",B\n")
        )
        p = self.preview(source="WorkIndia")
        self.assertContains(p, "Possible duplicate")
        self.save(p)
        b = Application.objects.exclude(id=a.id).get()
        self.assertEqual(a.phone, b.phone)
        path = f"/hr/person/{a.pk}/match/{b.pk}/"
        for decision, count in [("different", 2), ("same", 1)]:
            self.client.post(path, dict(decision=decision))
            self.assertEqual(
                self.client.get("/hr/reports/").context["unique_total"], count
            )
        self.assertEqual(MatchReview.objects.count(), 1)
        self.assertEqual(Application.objects.count(), 2)

    def test_external_id_scoped(self):
        self.save(self.preview())
        self.csv = self.csv.replace("9876543210", "0000000000").replace(
            "A@example.invalid", "b@example.invalid"
        )
        self.assertNotContains(self.preview(source="WorkIndia"), "Possible duplicate")
        self.assertContains(self.preview(), "Possible duplicate")

    def test_multiple_csv_mapping_and_batch_rollback(self):
        def data(n):
            return File(
                "x.csv",
                f"export\nPerson Text;Email;Applied On\nTest;app{n}@example.invalid;{self.today:%d/%m/%Y}".encode(),
            )

        self.save(self.preview([data(1), data(2)], name="Person Text"))
        self.assertEqual(Application.objects.count(), 2)
        self.assertEqual(Source.objects.get().mapping, {"name": "Person Text"})
        batch = ImportBatch.objects.get()
        path = f"/hr/imports/{batch.pk}/rollback/"
        self.assertEqual(
            self.client.post(path, dict(confirm="ROLLBACK")).status_code, 302
        )
        self.assertFalse(Application.objects.exists())
        self.assertEqual(
            self.client.post(path, dict(confirm="ROLLBACK")).status_code, 400
        )
        self.save(self.preview([data(1)], name="Person Text"))
        a = Application.objects.get()
        self.client.post(
            f"/hr/person/{a.id}/", dict(stage="Applied", notes="Preserve me")
        )
        result = self.client.post(
            f"/hr/imports/{a.batch_id}/rollback/", dict(confirm="ROLLBACK")
        )
        self.assertEqual(result.status_code, 409)
        self.assertEqual(Application.objects.get().events[0]["notes"], "Preserve me")

    def test_invalid_and_errors_csv(self):
        for name, data in [
            ("bad.xls", b"binary"),
            ("bad.xlsx", b"PK"),
            ("bad.csv", b"name,age\nA,20"),
            ("bad.csv", b"name,email\nA,bad"),
            ("bad.csv", b"name,email,applied\n=2+2,raw@example.invalid,2026-01-01"),
            ("bad.csv", b"name,email,email\na,b,c"),
        ]:
            p = self.preview([File("ok.csv", self.csv.encode()), File(name, data)])
            self.assertNotIn("ticket", p.context)
            self.assertEqual(p.context["batch"].status, "Failed")
            errors = self.client.get(f"/hr/imports/{p.context['batch'].id}/errors/")
            self.assertNotContains(errors, "raw@example.invalid")
            self.assertNotContains(errors, "=2+2")
            self.assertContains(errors, "File number")
        self.assertFalse(Application.objects.exists())

    def test_xlsx_formula_and_limits(self):
        for bad in ("=1+2", "x" * 4100):
            w = Workbook()
            w.active.append(["name", "phone"])
            w.active.append([bad, "9999999999"])
            f = io.BytesIO()
            w.save(f)
            self.assertNotIn(
                "ticket",
                self.preview(
                    [File("d.xlsx", f.getvalue())], source="WorkIndia"
                ).context,
            )
        self.assertNotIn(
            "ticket",
            self.preview([File("x.csv", self.csv.encode()) for _ in range(6)]).context,
        )

    def test_export_protection(self):
        self.job.title = "  =2+2"
        self.job.save()
        self.save(self.preview())
        self.assertContains(self.client.post("/hr/"), "'  =2+2")

    def test_policy_and_expiration(self):
        for delta in [-61, -60, 1, None]:
            value = self.today + dt.timedelta(days=delta) if delta is not None else ""
            self.assertNotIn(
                "ticket",
                self.preview(
                    [
                        File(
                            "x.csv",
                            self.csv.replace(str(self.today), str(value)).encode(),
                        )
                    ]
                ).context,
            )
        self.csv = self.csv.replace(
            str(self.today), str(self.today - dt.timedelta(days=59))
        )
        self.save(self.preview())
        a = Application.objects.get()
        self.assertEqual(a.expires_on, self.today + dt.timedelta(days=1))
        Application.objects.create(name="Direct", job=self.job, source="Apna")
        with patch(
            "django.utils.timezone.localdate",
            return_value=self.today + dt.timedelta(days=1),
        ):
            self.assertFalse(Application.objects.filter(id=a.id).exists())
            self.assertEqual(purge_expired(), 1)
            self.assertEqual(Application.all_records.get().name, "Direct")
            self.assertTrue(Audit.objects.filter(actor="Retention").exists())

    def test_live_gate_and_shorter_policy(self):
        self.office.demo = False
        self.office.save()
        settings = "/hr/integrations/Apna/settings/"
        with patch.dict(os.environ, ALLOW_AUTHORIZED_EXPORTS="1"):
            self.assertContains(self.preview(), "Import locked")
            self.assertContains(
                self.client.post(settings, dict(retention_days=61)), "at most 60"
            )
            self.client.post(
                settings,
                dict(
                    retention_days=20,
                    reviewed="on",
                    terms_reference="Synthetic approval",
                ),
            )
            self.save(self.preview())
            self.assertEqual(
                Application.objects.get().expires_on, self.today + dt.timedelta(days=20)
            )
            self.client.post(
                settings,
                dict(
                    retention_days=10,
                    reviewed="on",
                    terms_reference="Synthetic approval",
                ),
            )
            self.assertEqual(
                Application.objects.get().expires_on, self.today + dt.timedelta(days=10)
            )
            self.assertContains(self.preview(source="WorkIndia"), "Import locked")

    def test_session_permission_and_ticket_replay(self):
        p = self.preview()
        other = Client()
        self.assertEqual(other.get(self.path).status_code, 302)
        staff = User.objects.create_user("employee", is_staff=True)
        other.force_login(staff)
        self.assertEqual(other.get(self.path).status_code, 403)
        staff.user_permissions.add(Permission.objects.get(codename="add_importbatch"))
        self.assertEqual(other.get(self.path).status_code, 200)
        self.assertEqual(
            other.post(
                self.path, dict(commit=p.context["ticket"], authorized="on")
            ).status_code,
            409,
        )
        self.save(p)
        self.assertEqual(self.save(p).status_code, 409)
        batch = ImportBatch.objects.get()
        other.post(f"/hr/imports/{batch.pk}/rollback/", dict(confirm="ROLLBACK"))
        self.assertEqual(Application.objects.count(), 1)

    def test_invitation(self):
        self.save(self.preview())
        a = Application.objects.get()
        path = f"/hr/person/{a.pk}/"
        self.client.post(path, dict(stage="Assessment invited"))
        res = self.client.post(path + "invite/", dict(permission="on"))
        code = res.context["url"].split("#")[1]
        candidate = Client()
        self.assertEqual(
            candidate.post("/invitation/", {"code": code}).url, "/practice/"
        )
        self.assertEqual(candidate.get("/practice/").status_code, 200)
        self.assertEqual(Client().post("/invitation/", {"code": code}).status_code, 400)
        self.client.post(
            path + "contact/", dict(contact="Do not contact", interest="Unknown")
        )
        self.assertEqual(
            self.client.post(path + "invite/", dict(permission="on")).status_code, 403
        )

    def test_providers(self):
        for b in BOARDS.values():
            self.assertFalse(b.test_connection())
            with self.assertRaises(ConnectionUnavailable):
                b.sync()
        p = CSVProvider(b"a,b\n" * 110)
        self.assertEqual(len(p.sync(p.sync().checkpoint).records), 10)
