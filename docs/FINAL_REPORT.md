# FINAL REPORT

## Local pilot demonstration · 22 December 2026

The local synthetic demo runs with no paid API or AI key. Django 5.2.20, Python 3.13.11 and SQLite serve candidates and HR on one loopback process. Windows Ryzen 7 5700G, 27.9 GiB visible RAM and an 8 GiB RTX 3060 Ti were available. No GPU needed for the tested path. Minimum hardware unmeasured. See requirements.txt for exact installed pins and RESEARCH.md for scope.

HR operations is the landing experience. The [import guide](CANDIDATE_IMPORT_GUIDE.md) covers CSV and XLSX preview, matching, authorized confirmation, history and rollback. Private check-in, assessment and interview invitations reuse an existing record. The [voice review](VOICE_AND_COMMUNICATIONS.md) separates local browser interaction from future telephony. Staff copilot uses offline intent matching, grounded summaries and draft templates.

Secondary features include approved listings, forms, private references, HR stages, filters, checklist, imported applications, campaign links, QR and poster downloads, label-based résumé evidence, fictional exercises, interview slots and ICS, referral and retention records, reports, audit and privacy requests. Apna and WorkIndia are primary offline sources. No credentials, external messages, automatic hiring decisions or paid inference.

[Current tests](INTEGRATION_TEST_REPORT.md) cover 39 automated tests and two Edge workflows. [Evaluation](AI_MODEL_EVALUATION.md) covers scripted fixtures only. Production, live integrations, speech accuracy and multilingual fluency remain unverified. Read [open risks](KNOWN_LIMITATIONS.md) and [security](THREAT_MODEL.md) before changing the data boundary.

Run demo.cmd and follow [the walkthrough](DEMO_SCRIPT.md). Use [deployment instructions](DEPLOYMENT.md) for separate environment setup and recovery. No public release. Existing subscriptions, local electricity, maintenance and storage remain real costs. External AI, hosting and automated messaging expense is zero in the tested local configuration. See [scenarios](COST_ANALYSIS.md).