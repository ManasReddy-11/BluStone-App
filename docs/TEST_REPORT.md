# Initial test report

Historical baseline. See [current integration and operations results](INTEGRATION_TEST_REPORT.md).

Executed on Windows 11, 2026-12-22, with Python 3.13.11 and Django 5.2.20. Synthetic data only.

- manage.py test passed 18 tests. Includes approval, consent, anonymous and staff boundaries, CSRF, invalid references, privacy requests, authorized corrections and erasure, limits, campaign, duplicate warning, spreadsheet rollback, CSV, PDF and DOCX, malformed files, reference consent, slot conflict and cancellation, assessment, reporting, audit, fallback and evidence regression.
- manage.py test tests.browser passed one Playwright test in headless Edge. Recorded 4.801 s in the final run. Real login, create and publish, campaign and PNG signature, candidate at 390 px, HR at 1280 px, invitation, transcript, booking, feedback, offer and reports. Inspected screenshots manually. No physical phone or QR scanner tested.
- Resolved null Origin login by using same-origin referrer policy. Fixed spend input default, test server static URL, hidden form selectors and Unicode corruption.
- makemigrations --check --dry-run found no drift. check --deploy for local HTTP reported SSL, HSTS and cookie warnings. With HTTPS=1 only subdomain and preload warnings remained. No TLS endpoint tested.
- 100 sequential home GETs via Django test client against demo data returned 200 in 0.432 s total. In-process smoke measurement only. Local Waitress HEAD returned 200 for / and 302 for /hr/. SQLite online backup to memory reported integrity ok, 30 applications and no foreign key violations.
- No cloud, live board, paid service, trained model, microphone, real applicant, concurrency load, independent accessibility audit, multi-deployment isolation test, PostgreSQL or Docker validation. See AI_MODEL_EVALUATION.md.