# First employer launch checklist

[Production plan and budget](PRODUCTION_PLAN.md) · [Known limitations](KNOWN_LIMITATIONS.md) · [Import policy](CANDIDATE_IMPORT_GUIDE.md)

For a client on the [hosting kit](HOSTING.md), start with the shorter [go-live check](CLIENT_ONBOARDING.md#go-live-check). This list goes deeper, for larger clients and the [redundant plan](PRODUCTION_PLAN.md).

**What the kit already does.** Production settings that refuse to start half configured, one address and separate secrets per company, limits and previews shared by all app processes, a health page, a repeatable build with tests on both databases, one-time password links, daily deletion of expired imports, encrypted copies in two places, alerts for a missed night, and restore with outstanding erasures. [What was tested](HOSTING.md#what-was-tested) has the evidence from a simulated server. Owners still have to confirm each item on the real one.

**Release status.** All items below are open. Use a synthetic environment for rehearsal. Record the owner, date, release revision and a link to evidence for each completed check. Keep secrets and applicant information out of the evidence.

## 1. Confirm scope · HR lead and operator

- [ ] Name the employer, decision maker, daily recruiters, data contact and incident owner. Confirm peak concurrent use, application volume, downtime tolerance and budget. Approve the region, recovery objectives and provider estimate before provisioning.
- [ ] Document which fields the company needs, who can read them, permitted sources, notices, consent where appropriate, deletion deadlines and handling of corrections and withdrawals. Have qualified reviewers check processor terms, backup retention and applicable privacy requirements. Keep unapproved sources disabled.
- [ ] Select one initial workflow. Use manual text and staff decisions throughout. Preserve a working application path without file uploads or microphone access.

## 2. Prepare the application · Django engineer and operator

- [ ] Create a separate production settings profile following the [Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/). Reject startup on missing secrets, unapproved hosts, SQLite fallback or missing secure database settings. Disable debug and the demo command in production. Test each failure case.
- [ ] Set one hostname and distinct secrets per employer and environment. Require HTTPS and secure cookies. Strip untrusted forwarding headers at the edge, allow only the intended proxy path and confirm redirects, CSRF and the client IP used for throttling. Expose a minimal health endpoint without candidate queries or diagnostics.
- [ ] Use a private database endpoint and [certificate and hostname verification](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-connecting-to-postgres-database-using-ssl.html). Confirm that the runtime role cannot change the schema or read another company's data. Test that invalid certificates fail.
- [ ] Require individual staff accounts and MFA. Limit access by company and assigned job. Separate importing, exporting, administration and deletion rights. Add negative tests for unauthorized access and verify that offboarding revokes active sessions. Rotate or hash long-lived applicant references and verify recovery.
- [ ] Replace process-local preview and request limits in [intake](../ats/intake.py) and [guard](../ats/guard.py). Test preview on server A and confirmation on B, two simultaneous submissions, expiry after five minutes and cumulative throttling across nodes. Ensure only one import commits.
- [ ] Apply upload restrictions at the proxy and app. Before accepting real files, test scan failures and isolated parsing with CPU, memory and time limits using [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Disable affected endpoints if safeguards are unavailable. Exclude files and personal information from error reports.
- [ ] Automate a reproducible build from reviewed dependencies. Keep production credentials outside source control. Deploy the same version to staging and both production servers. Run migrations once with a dedicated role. Keep a tested previous build available.

## 3. Verify data protection · Data owner and operator

- [ ] Provision an empty database and apply migrations. Reconcile record counts, permissions, indexes, unique interview slots and application history with synthetic fixtures. For later authorized imports, preview each file, reconcile added and skipped rows and document rollback eligibility.
- [ ] Schedule `manage.py purge_imports` once daily at 00:00 Asia/Kolkata with catch-up on failure. Check that expired imports disappear even without traffic. Schedule `manage.py retention` for HR review. That command only lists records. Assign an owner for direct applications, separate files, logs, backups and privacy requests.
- [ ] Check whether each source permits the intended retention and reporting. The application caps Apna imports at 60 days. Do not extend that window to calculate 90-day retention. Use separately authorized records or leave the metric unavailable.
- [ ] Encrypt nightly database exports before transfer. Use separate backup credentials, keep decryption keys recoverable by authorized operators and verify checksums. Alert on missing backups, excess stored versions, missed purges and failed access controls. Test bucket privacy without applicant data.
- [ ] Rehearse both managed point-in-time restore and independent backup recovery into **new, isolated databases**. Record recovery time and the latest recovered transaction. Apply outstanding erasures and expiry before enabling access. Invalidate restored sessions, references and invitations as appropriate. Check record counts, foreign keys, authorization and booking conflicts. Repeat monthly and after major schema changes.

## 4. Prove readiness · QA and release owner

Run these checks in an isolated test environment with the target PostgreSQL major version and synthetic data. Run the deployment check separately with production-equivalent settings and test secrets. Record results against the release revision.

```text
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py test tests.browser
python manage.py check --deploy
```

- [ ] Complete a direct application and an imported application through check-in, assessment, interview and reporting. Test phone and desktop layouts, keyboard navigation and language comprehension. Verify that an expired invitation and a reused invitation fail.
- [ ] Use two synthetic companies. Check data, sessions, invitation links, search, exports, reports, logs, recovery copies and staff credentials across both. Require zero cross-company access.
- [ ] Rehearse two simultaneous attempts to book the same time. Require exactly one reservation. Exercise a 500-row import within the request limit and check duplicate handling. Run twice the agreed peak traffic for 30 minutes. Initial acceptance targets are fewer than 1% server errors and 95% of ordinary page requests below two seconds.
- [ ] Remove a web server during the test and exercise database failover. Check sessions, import confirmation, interview bookings and service recovery. Confirm that alarms reach the designated operator. Record measured recovery results before promising service levels.
- [ ] Monitor availability, server errors, slow requests, database connections, CPU, free space, certificate expiry, backup age, scheduled jobs and costs. Test alerts at 70% and 85% storage use. Check that log samples contain no applicant data.

## 5. Cut over and roll back · HR lead and release owner

- [ ] Review open risks, test results, costs, access list, recovery evidence and incident contacts. Obtain recorded approval for the exact employer and enabled features. Block real data if any applicable critical check remains open.
- [ ] Before release, freeze writes where necessary, verify a recovery point, deploy compatible migrations, direct traffic to the new build and test sign-in, applicant access, booking and reporting with controlled test records. Let a small HR group in first.
- [ ] **Stop the rollout** on cross-company exposure, incorrect access, lost writes, duplicate reservations or sustained server failures. Restrict access, preserve redacted incident evidence and notify the incident owner. Revert traffic to the last compatible build. If data recovery is required, isolate writes, restore separately and reconcile changes and erasures before switching. Avoid overwriting the only live copy.
- [ ] After 24 hours and seven days, review failures, costs, capacity, HR workload and applicant feedback. Decide whether to expand or keep the initial group.
