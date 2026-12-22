# Integration and operations test report

22 December 2026 · Windows 11, Python 3.13.11, Django 5.2.20, SQLite, Edge via Playwright. Synthetic data only.

## Baseline and preservation

The initial five-commit working tree was clean. Existing Django templates, authentication, single-organization application schema, workflow, one-file preview cache, fixed role-play, optional local speech and synthetic rehearsal were inspected. Initial 18 tests and one Edge workflow passed. Two SQLite snapshots were verified before migration, including one immediately before 0002_source_imports. Backups are private and excluded from Git. Compared every original column in applications, staff accounts, workplace, slots, campaigns, jobs, sources and audit with the latest snapshot. All original values remained, including 30 applications, six jobs, three slots and six campaigns. SQLite integrity returned ok, with zero foreign-key errors.

## Executed checks

|Command or check|Outcome|
|---|---|
|manage.py test|39 passed|
|manage.py test tests.browser|2 passed in the final browser run|
|manage.py check|No issues|
|manage.py makemigrations --check --dry-run|No changes detected|
|python -m tests.intent_bench|36 of 36 intent labels matched after tuning on this set|
|python -m tests.intent_validation|24 of 28 fresh intent labels matched. Four abstentions, including qualifications, language, a drafting request and prior contact|
|Local Waitress HEAD /|200 after migration and restart|

The 36-question regression set initially had one unrelated question classified as profile. Stop-word tuning corrected it. The 28-question second set was separate. These are small synthetic English intent tests, not candidate evaluations or measures of answer quality, speech recognition or hiring effectiveness.

Coverage includes mapping, alternate headers, multiple CSV files and Excel date cells, invalid files, formulas, row failures and error CSV, duplicate reviews across sources, same-file repeat, separate roles, unchanged HR notes, rollback after failure, blocked rollback after edits, consent, rate limits, session permissions, administrator restrictions, policy expiry and purge, correction and deletion, reference consent, contact and interest, outdated replies, check-in scope, invitation rotation and expiry, source metrics, read-only copilot, evidence, booking conflict and prior campaigns.

Edge exercised a direct application through offer and reports, then Apna and WorkIndia file previews and commits, a shared applicant across sources, imported profile invitation, a no-registration assessment entry, a copilot skills search and an English check-in omitting a known notice period. A test initially selected the wrong same-name record. It now selects the Apna record explicitly. Desktop and mobile screenshots were inspected locally. Browser fixtures are isolated and do not populate the demo database.

## Unverified

No authorized account, actual vendor export, recurring sync, billable call, WhatsApp API, live microphone, LLM inference, speech benchmark, physical handset, scheduled purge job, PostgreSQL concurrency, processor contract, legal or security certification. Real headers may require mapping changes. Subscription entitlements and potential extra costs must be confirmed. Browser-based exercise testing is not telephony testing.