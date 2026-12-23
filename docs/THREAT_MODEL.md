# THREAT MODEL

Candidate → session boundary → application row. HR → staff gate → forms and audit. Export → parser → five-minute preview → database transaction. When hosted, the preview is a row in the company's own database and is deleted every night. Résumé → local text → escaped HTML. Microphone → optional local decoder → editable text. No document content enters prompts.

|Risk|Current control|Before live use|
|---|---|---|
|Reference disclosure|High entropy, POST exchange, no-store, two-hour sessions|Verified recovery, rotate or hash references, redact proxy logs|
|Account takeover|Password hashing, one-time password links, limits shared by all app processes, CSRF, role checks, immediate sign-out of disabled accounts|MFA, alerts on unusual sign-ins|
|Tenant confusion|Separate app, database, network, secrets and copies per company. Exact host names only. Tested across two companies on a simulated server|Repeat the test on the real server, independent review|
|Operator access|Settings and keys readable by the server administrator only|Name in the agreement who may open client data. Keep a record of each access|
|Document abuse|Extension, MIME for resumes, bounded sizes, archive checks, escaped output|Sandbox PDF, audio and workbook parsing with hard CPU and memory budgets, malware scan and dependency review|
|Unauthorized sourcing|Mock sources, preview, manual attestation, no outbound automation|Verify contractual rights, audit export provenance and lawful basis|
|Bulk download|Administrators only, recorded in the audit history|Decide who is an administrator, agree on storage of the file|
|Excess retention|List of applications past the limit, withdrawal queue, admin erasure, copies deleted after seven days|Close requests, enforce legal holds, purge backups, protect audit integrity|
|Misleading reports|Manual outcomes and missing-cost indicator|Reconcile duplicates and subscription periods before budgeting|