# Candidate import guide

## Demonstrate locally

1. Start demo.cmd in the project directory if needed. Open http://127.0.0.1:8000/ and sign in as demo with the local password file. Use synthetic records exclusively.
2. Open Integrations. Select Apna Jobs or WorkIndia. Both display Not connected because local file intake never connects a third-party account. Administrators may set a default job, invitation text and retention settings.
3. Choose one existing job. Drop the matching example from [tests/synthetic](../tests/synthetic/) onto the upload area. Use [Apna CSV](../tests/synthetic/apna-synthetic.csv) or [WorkIndia XLSX](../tests/synthetic/workindia-synthetic.xlsx). The examples illustrate invented headers, not actual source schemas. Regenerate fresh dated examples with `.\.venv\Scripts\python.exe scripts\synthetic_exports.py` after expiry. Try sample works without files.
4. Preview the matched header row, new applications, expiry dates and possible matches. For unusual labels, open Adjust column mapping, enter the exact heading and reselect files. Successful imports save overrides for the source. Clear overrides to restore automatic matching. Download Errors CSV to see file and row numbers. Fix all errors before submitting.
5. Attest and confirm within five minutes in the same browser session. Preview keeps normalized values in the process cache. Refresh, sessions, restarts and other workers can invalidate it. The application never saves the original export to a permanent upload directory. Protect and dispose of source files and backups separately.
6. Open Import history → View applications. Contact, review and invite from the existing profile. The candidate does not need to register. Verify the recipient and never put an invitation in a group chat.

## File rules

Up to five files, 500 data rows total, 80 columns per file. Keep the whole HTTP request below 3,000,000 bytes. UTF-8 CSV (optional BOM), BOM-marked UTF-16 and comma, semicolon or tab delimiters. Single-sheet XLSX, at most 520 physical lines, 8 MB expanded and no formula cells. Legacy binary XLS, XLSM and archives with macros are unsupported. Use a trusted offline tool with macros and links disabled to create a values-only copy. Do not simply rename files.

The first 20 rows are checked for headers. Supply name, one valid email or phone, and original application date (YYYY-MM-DD or DD/MM/YYYY). Only synthetic WorkIndia examples allow missing dates, defaulting to the current day. Select one source and one job per upload. Split mixed reports first. Mapped job titles must match. Other fields include locality, experience, qualification, skills, languages, salary expectations, notice, availability, explicit interest and external job and candidate IDs. Unknown fields are ignored. Remove sensitive columns before upload. Do not map unrelated data into a recruitment field. Data remains unverified.

## Duplicates and rollback

Phone prefixes +91, 91, 0091 and a leading domestic 0 normalize to the same ten digits. Email normalization removes surrounding whitespace and folds case. External IDs are source-specific. Review Same candidate or Different people on the profile. Neither decision merges records. Exact file rows and repeated normalized rows are skipped per source and job. Distinct dates, roles, boards or changed details can produce separate records. A shared phone is only a warning. Repeated identical lines inside a single file remain separate occurrences. Existing notes are never replaced. After erasure, reimport keys are gone too. Reconcile withdrawal and deletion lists before processing future exports.

An invalid row blocks the entire batch. An administrator can type ROLLBACK in history to remove untouched newly inserted applications. The operation excludes prior records and refuses the entire rollback when there has been activity, including edits or match reviews. Error reports and audit logs exclude raw applicant values. Application erasure and correction remain available individually.

## Before real exports

Use a separate secured non-demo deployment, never the seeded database. Verify [Apna](APNA_INTEGRATION.md) and [WorkIndia](WORKINDIA_INTEGRATION.md) terms, including ATS storage rights, credit use, dating, channel consent, retention and deletion. Staff need Django's ats.add_importbatch permission. Administrators approve workplace details and configure the specific source with reviewed duration and agreement reference. Only the authorized deployment operator may set ALLOW_AUTHORIZED_EXPORTS=1. This flag is off by default. The synthetic checkbox is an operator assertion, not an automatic personal-data detector.

Schedule `manage.py purge_imports` at the daily Kolkata boundary with monitoring before any real use. This command deletes due imports. Requests also purge overdue rows and the default manager excludes expired data. With no traffic and no scheduled worker, deletion on disk waits until the next run. Configure backup, cache, exported copies and restore procedures to honor the same limits. The separate retention command lists records for review. No scheduler was installed. A 90-day outcome cannot be measured from a 60-day Apna record. Never extend source retention for reporting. Independently lawful employee records and privacy-reviewed aggregate reporting require separate design.