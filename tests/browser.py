from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import LiveServerTestCase
from django.contrib.auth.models import User
from ats.models import *
from playwright.sync_api import sync_playwright
from pathlib import Path
import datetime as dt


class Browser(LiveServerTestCase):
    def test_path(self):
        import logging

        logging.getLogger("django.security.csrf").addHandler(logging.StreamHandler())
        Path(".private").mkdir(exist_ok=True)
        Office.objects.create(
            approved=True,
            name="HireLocal · Demo",
            demo=True,
            location="Yelahanka, Bengaluru",
            contact="demo@example.invalid",
        )
        pwd = token()
        User.objects.create_superuser("demo", password=pwd)
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge", headless=True)
            h = b.new_page(viewport={"width": 1280, "height": 850})
            m = b.new_page(viewport={"width": 390, "height": 844})
            for page in [h, m]:
                page.set_default_timeout(4500)

            def submit(page, text):
                page.get_by_role("button", name=text, exact=True).click()

            def fill(page, k, v):
                page.locator('[name="' + k + '"]:visible').first.fill(v)

            h.goto(self.live_server_url + "/login/")
            fill(h, "username", "demo")
            fill(h, "password", pwd)
            submit(h, "Sign in")

            h.get_by_text("Jobs", exact=True).click()
            fill(h, "title", "Real Estate Sales Executive")
            fill(
                h,
                "description",
                "Guide buyers through property enquiries and coordinate site visits.",
            )
            h.select_option("#id_state", "Published")
            submit(h, "Save changes")
            h.get_by_text("Campaigns", exact=True).click()
            h.select_option("#id_job", index=1)
            h.select_option("#id_source", "Apna")
            fill(h, "label", "Demo social")
            submit(h, "Save changes")
            link = h.locator('article a[href*="utm_source"]').first.get_attribute(
                "href"
            )
            with h.expect_download() as download:
                submit(h, "Download poster PNG")
            assert download.value.path().read_bytes().startswith(b"\x89PNG")
            m.goto(self.live_server_url + "/careers/")
            m.screenshot(path=".private/mobile.png")
            m.goto(link)
            fill(m, "name", "Demo Applicant")
            fill(m, "email", "example@example.invalid")
            m.check("#id_consent")
            submit(m, "Submit application")
            assert m.locator("code").inner_text()
            h.goto(self.live_server_url + "/hr/")
            h.screenshot(path=".private/hr.png")
            h.get_by_role("link", name="Demo Applicant").click()

            def stage(value):
                h.select_option("[name=stage]", value)
                fill(h, "notes", "Reviewed evidence")
                submit(h, "Record decision")

            stage("HR review")
            stage("Assessment invited")
            m.reload()
            m.get_by_text("Open practical exercise").click()
            submit(m, "English")
            for i in range(3):
                fill(m, "answer", "Synthetic reply " + str(i))
                submit(m, "Submit · भेजें · ಕಳುಹಿಸಿ")
            h.reload()
            assert h.get_by_text("Synthetic reply 2").first.is_visible()
            stage("Assessment completed")
            profile = h.url
            h.goto(self.live_server_url + "/hr/interviews/")
            fill(
                h,
                "start",
                (timezone.localtime() + dt.timedelta(days=3)).strftime(
                    "%Y-%m-%dT12:00"
                ),
            )
            fill(h, "location", "Demo video")
            submit(h, "Create slot")
            h.goto(profile)
            stage("Interview scheduled")
            m.goto(self.live_server_url + "/portal/")
            submit(m, "Book or reschedule")
            assert m.get_by_text("Download calendar").is_visible()
            h.reload()
            stage("Interview completed")
            h.get_by_text("Interview, referral & retention outcomes →").click()
            h.check("#id_interviewed")
            h.check("#id_attended")
            submit(h, "Save outcome")
            stage("Offer")
            h.goto(self.live_server_url + "/hr/reports/")
            assert (
                h.locator("table")
                .last.locator("tr")
                .nth(1)
                .locator("td")
                .all_inner_texts()[2:9]
                == ["1"] * 7
            )
            b.close()

    def test_integrations(self):
        import tempfile
        from scripts.synthetic_exports import generate
        from django.core.cache import cache

        cache.clear()
        Path(".private").mkdir(exist_ok=True)
        Office.objects.create(
            approved=True,
            name="HireLocal · Demo",
            demo=True,
            location="Yelahanka",
            contact="demo@example.invalid",
        )
        job = Job.objects.create(title="Real Estate Sales Executive", state="Published")
        pwd = token()
        User.objects.create_superuser("reviewer", password=pwd)
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
            generate(Path(tmp))
            b = p.chromium.launch(channel="msedge", headless=True)
            h = b.new_page(viewport={"width": 1366, "height": 900})
            h.set_default_timeout(5000)
            h.goto(self.live_server_url + "/login/")
            h.fill("#id_username", "reviewer")
            h.fill("#id_password", pwd)
            h.get_by_role("button", name="Sign in").click()
            h.get_by_role("link", name="Integrations", exact=True).click()
            for i, file in enumerate(
                ["apna-synthetic.csv", "workindia-synthetic.xlsx"]
            ):
                h.locator(".source-card").nth(i).get_by_text(
                    "Upload file", exact=False
                ).click()
                h.select_option("[name=job]", str(job.id))
                h.locator("#files").set_input_files(str(Path(tmp) / file))
                assert file in h.locator("#chosen").inner_text()
                if i == 0:
                    h.screenshot(path=".private/upload.png")
                h.get_by_role("button", name="Preview import").click()
                if i:
                    assert h.get_by_text("Possible duplicate", exact=True).is_visible()
                    h.screenshot(path=".private/preview.png")
                h.check("[name=authorized]")
                h.get_by_role("button", name="Import 2 applications").click()
                assert h.locator(".source-card").count() == 2
            h.screenshot(path=".private/integrations.png")
            h.set_viewport_size({"width": 390, "height": 844})
            assert h.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            h.screenshot(path=".private/integrations-mobile.png")
            h.set_viewport_size({"width": 1280, "height": 880})
            h.get_by_text("Import history").first.click()
            h.get_by_text("View applications").click()
            h.get_by_role("link", name="Synthetic North").click()
            h.select_option("[name=stage]", "Assessment invited")
            h.get_by_text("Record decision").click()
            h.get_by_role(
                "checkbox", name="Authorized to contact this candidate", exact=False
            ).check()
            h.get_by_text("Generate private invitation").click()
            url = next(
                x
                for x in h.locator("textarea").input_value().split()
                if x.startswith("http")
            )
            candidate = b.new_page()
            candidate.goto(url)
            candidate.get_by_text("Continue", exact=True).click()
            assert candidate.get_by_text("English", exact=True).is_visible()
            h.goto(self.live_server_url + "/hr/copilot/")
            h.get_by_role("button", name="Find candidates with CRM skills").click()
            assert h.get_by_role("link", name="Synthetic North").count() == 2
            h.screenshot(path=".private/copilot.png")
            h.locator("article.result p").filter(has_text="· Apna ·").get_by_role(
                "link", name="Synthetic North"
            ).click()
            h.get_by_text("Ask for missing details").click()
            assert not h.locator("[name=fields][value=notice]").is_checked()
            h.get_by_label("I verified contact permission").check()
            h.get_by_text("Create check-in link").click()
            link = next(
                x
                for x in h.locator("textarea").input_value().split()
                if x.startswith("http")
            )
            app = b.new_page(viewport={"width": 390, "height": 844})
            app.goto(link)
            app.get_by_text("Continue", exact=True).click()
            app.check("[name=agree]")
            app.get_by_text("English", exact=True).click()
            app.get_by_text("Interested", exact=True).click()
            app.fill("#answer", "Friday afternoon")
            app.get_by_text("Submit", exact=False).first.click()
            assert app.get_by_text("Thank you", exact=False).is_visible()
            app.goto(self.live_server_url)
            app.screenshot(path=".private/signin-mobile.png")
            b.close()
