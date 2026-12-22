# THREAT MODEL

Candidate → session boundary → application row. HR → staff gate → forms and audit. Export → parser → five-minute process cache → database transaction. Résumé → local text → escaped HTML. Microphone → optional local decoder → editable text. No document content enters prompts.

|Risk|Current control|Before live use|
|---|---|---|
|Reference disclosure|High entropy, POST exchange, no-store, two-hour sessions|Verified recovery, rotate or hash references, redact proxy logs|
|Account takeover|Password hashing, per-process throttling, CSRF, role checks|MFA, shared throttles, offboarding, alerts|
|Tenant confusion|Loopback allowlist, dedicated deployment per organization|Prove network, host, backup and database separation across two deployments|
|Document abuse|Extension, MIME for resumes, bounded sizes, archive checks, escaped output|Sandbox PDF, audio and workbook parsing with hard CPU and memory budgets, malware scan and dependency review|
|Unauthorized sourcing|Mock sources, preview, manual attestation, no outbound automation|Verify contractual rights, audit export provenance and lawful basis|
|Excess retention|Review command, withdrawal queue and admin erasure|Close requests, enforce legal holds, purge backups, protect audit integrity|
|Misleading reports|Manual outcomes and missing-cost indicator|Reconcile duplicates and subscription periods before budgeting|