from django.test import TestCase, Client
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from ats.models import Office, Application, Job, Campaign
from ats.resume import ResumeExtractor
from ats.practice import ScenarioEngine
from django.core.exceptions import ValidationError
from ats.intake import CSVImportProvider, parse_rows
from django.contrib.auth.models import User
import io
from pypdf import PdfWriter
from pypdf.generic import NameObject, DictionaryObject, DecodedStreamObject


class Extra(TestCase):
    def setUp(self):
        cache.clear()
        Office.objects.create(name="Synthetic", approved=True)
        self.j = Job.objects.create(title="Demo", state="Published")

    def test_public_boundary(self):
        self.assertEqual(
            self.client.get("/", HTTP_HOST="another.invalid").status_code, 400
        )
        Office.objects.update(approved=False)
        self.assertNotContains(self.client.get("/"), "Demo")
        self.assertEqual(self.client.get(f"/job/{self.j.id}/").status_code, 404)

    def test_marketing(self):
        e = ScenarioEngine()
        for n in range(1, 8):
            for lang in ("hi", "kn", "en"):
                state = e.start(Job(exercise="Marketing", scenario=n), lang)
                self.assertTrue(e.advance(state, "Synthetic")["done"])

    def test_csv(self):
        from django.utils import timezone

        rows = CSVImportProvider().rows(
            f"Name,email,applied\nDemo,demo@example.invalid,{timezone.localdate()}".encode()
        )
        result, errors = parse_rows(rows, {"name": "Name"}, self.j, "Apna")
        self.assertFalse(errors)
        self.assertEqual(result[0][0].name, "Demo")

    def test_pdf(self):
        writer = PdfWriter()
        page = writer.add_blank_page(300, 300)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 10 200 Td (Skills: CRM) Tj ET")
        page[NameObject("/Contents")] = writer._add_object(stream)
        data = io.BytesIO()
        writer.write(data)
        upload = SimpleUploadedFile("demo.pdf", data.getvalue(), "application/pdf")
        self.assertEqual(ResumeExtractor().read(upload)["facts"][0]["value"], "CRM")
        with self.assertRaises(ValidationError):
            ResumeExtractor().read(
                SimpleUploadedFile("broken.pdf", b"%PDF-junk", "application/pdf")
            )

    def test_checklist(self):
        self.client.force_login(User.objects.create_user("hr", is_staff=True))
        a = Application.objects.create(job=self.j, name="Sample")
        path = f"/hr/verify/{a.id}/"
        data = dict(
            item="Reference with consent", result="Verified", evidence="Demo evidence"
        )
        self.assertEqual(self.client.post(path, data).status_code, 400)
        self.client.post(path, {**data, "permission": "on"})
        a.refresh_from_db()
        self.assertEqual(a.review["checks"][0]["reviewer"], "hr")
