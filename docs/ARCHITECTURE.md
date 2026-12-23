# Recruitment operations architecture

HireLocal AI is an AI-powered recruitment operations and HR assistant for real estate sales and marketing. The operational starting point is an existing application. Authenticated HR opens the candidate workspace. The public site is secondary at /careers/. Job links, application references, public consent and status checking remain for direct applicants. Imported applicants bypass account creation, registration, the full application and résumé submission.

## Boundaries

- Django templates and a single database per company. Authentication and CSRF remain central. Active staff handle recruitment. An additional add_importbatch permission controls preview and import. Administrators manage terms, erasure, export, rollback and costs.
- Authorized exports → local bounded readers → mapped and normalized job-related values → five-minute session-bound preview → atomic application insert. No recurring sync. A candidate may have multiple separate applications. Matches are reviewable relationships, never merged records.
- Application owns stage, contact log, verification, HR notes, candidate claims, assessment snapshots and outcomes. Source and external IDs survive the workflow. ImportBatch holds operational totals and sanitized errors. Source stores configuration and cost. Expired imported records are excluded by default and purged by request guard or management command.
- HR issues a purpose-specific, single-use link. The secret travels in a URL fragment and is exchanged by POST for access to the existing record. Browser check-in asks for gaps only. Assessment prompts are fixed by scenario and language. Submitted text is evidence, never instructions. Optional on-device synthesis and local transcription require appropriate runtime support.
- Staff copilot routes bounded natural-language requests to explicit ORM queries and deterministic summaries. No raw SQL generation, implicit candidate ranking, external prompts, automatic calls, messages or decisions. Anonymous users have no access to internal facts or analytics.
- Email, WhatsApp and telephony delivery stay outside the service. Only a human may deliver an approved message after verifying authorization. Localhost invitation URLs are for the same machine.

## Hosting

One small server runs several companies. Each has its own app, database, network, secrets and copies behind a shared proxy. [Hosting](HOSTING.md#how-it-fits-together) shows the parts. Import previews and request limits are kept in the table shared_state of the company's database, so several app processes agree on them. SQLite keeps them in memory and is for one process.

## Rollout

No cloud AI path. Synthetic data only. A new model must pass documented quality checks before selection. Contract, privacy, domain, worker, hosting, recovery and security gates remain separate from code availability.