# HireLocal AI · Production plan

**Decision proposed on 22 December 2026** · One Indian employer per deployment · [Current architecture](ARCHITECTURE.md) · [Launch checklist](LAUNCH_CHECKLIST.md)

> **Most clients do not need this plan.** The [hosting kit](HOSTING.md) runs several clients on one server for about ₹222 a month each. Use this redundant plan when a client cannot accept an outage of a few hours or the loss of up to one day of work. Since it was written, the kit has added production settings, shared previews and limits, a health page, staff accounts and encrypted nightly copies. MFA, access per job and manager-only reports are still open.

Start with one real estate employer hiring sales and marketing staff. Keep Django and give each employer a private PostgreSQL database in Mumbai. For the first demonstration use synthetic applications. Choose the redundant setup before the employer depends on the service for daily hiring.

**Current state** — The repository contains a local demo. This plan creates no accounts, transfers no applicant data and authorizes no spend. The cost model assumes an India-based team, an operator who can maintain Linux and a separate environment for each employer. Confirm those assumptions with the first customer.

## Who pays and who uses it

The likely buyer is the HR head or owner of a developer or brokerage. The daily user is a recruiter who receives applicants from several sources and needs to know whom to contact, which interviews are due and which sources lead to hires. The other frequent user is a job applicant on a phone.

| Person | Their main task | Access to provide |
|---|---|---|
| Recruiter or HR executive | Review applications, record contact, invite candidates and schedule interviews | Assigned jobs and applicants. Give spreadsheet import permission only to trained staff. |
| HR lead | Manage openings, oversee the hiring pipeline, record outcomes and approve offers | Company recruitment workspace and reports. Keep bulk export and erasure as separate permissions. |
| Applicant | Apply, update missing details, answer a practical exercise, book an interview or make a privacy request | Own application or the specific invited task. Imported applicants can continue without registering again. |
| Interviewer or sales manager | Review an assigned exercise and submit feedback | **Proposed** restricted view. Until implemented, HR records feedback. |
| Owner or business head | Compare sources, hiring costs and retention | **Proposed** aggregate reports only. Until implemented, HR shares reviewed totals. |
| Company administrator | Manage staff, source permissions and retention requests | Named account with MFA and recorded sensitive actions. Reserve infrastructure access for a separate operator. |

Today the [views](../ats/views.py) mainly distinguish active staff, superusers and candidate sessions. [Imports](../ats/intake.py) have a further permission. Job assignments, manager-only reports, MFA and granular administrative roles still need engineering. Avoid granting broad staff access to simulate a restricted role. Multi-client agencies can be considered later, once separate employer access has been tested.

## Monthly hosting budget per employer

Use [Amazon Lightsail pricing](https://aws.amazon.com/lightsail/pricing/) and the [Mumbai region](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-regions-and-availability-zones-in-amazon-lightsail.html). These are full-month list prices in US dollars, before taxes and discounts. The rupee figures use a planning assumption of ₹90 per dollar. Replace it with the billed rate.

| Resource | Synthetic pilot | Redundant production |
|---|---:|---:|
| Linux web servers, 2 GB RAM each, public IPv4 bundle | 1 × $12 | 2 × $12 |
| Managed PostgreSQL, encrypted, 2 GB RAM and 80 GB SSD | $30 standard | $60 with standby |
| Private object storage for independent encrypted backup copies, 100 GB | $3 | $3 |
| Load balancer | — | $18 |
| **Core monthly bill** | **$45 · ₹4,050** | **$105 · ₹9,450** |
| Annual cost at 12 full months | $540 · ₹48,600 | $1,260 · ₹1,13,400 |
| Monthly planning allowance with 20% contingency | $54 · ₹4,860 | $126 · ₹11,340 |

The $15 database tier lacks encryption at rest in the pricing table. The $30 encrypted tier is the minimum in this plan. A single server and database can take the whole pilot offline. The extra $60 per month buys a second web server, a load balancer and a [database standby in another availability zone](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-high-availability-databases.html). Both zones remain in one region.

**How the bill grows.** One live employer and one always-on synthetic test stack cost $150 per month (₹13,500). Five isolated production deployments cost $525 (₹47,250) before staging. Additional HR logins have no separate charge in this model. Demand may require larger instances. Keep test infrastructure temporary when practical, check for retained snapshots and set billing alerts at 80% and 100% of the agreed budget.

**Additional costs to quote before launch.** Domain, monitoring and log storage, identity service, recovery drills, temporary environments, snapshots, traffic or storage overages, taxes, foreign exchange fees, maintenance and engineering time. Price job boards, messaging, calls and AI separately only if enabled. Mumbai has a lower included instance transfer allowance than the headline bundles. Confirm quantities, regional availability and final checkout prices before purchase. The contingency is a reserve, not a spending cap.

## Where data goes

| Data | Proposed destination | Retention and capacity |
|---|---|---|
| Applications, job openings, interviews, HR notes, résumé text, assessments, audit history and sessions | Private managed PostgreSQL, encrypted at rest, with verified TLS connections | 80 GB primary capacity. The standby holds a replica. Track actual growth and start a resize review at 70% usage. |
| CSV, XLSX, PDF and DOCX originals | Bounded temporary processing only | Preserve the current approach of discarding originals. Extracted résumé text is still personal data. Keep untrusted file uploads off until isolated scanning and parsing pass tests. |
| Import previews and rate limits | Replace per-process state with a short-lived shared store or transactional database records | Preserve the five-minute, single-use preview tied to staff and session. Exclude preview content from logs and durable exports. Cost model assumes PostgreSQL-backed shared state. |
| Recovery copies | Managed point-in-time recovery plus a private, separate backup bucket in Mumbai | Start with 100 GB for encrypted backup files. Measure each dump and every retained version. Review capacity at 70 GB. |
| Operational logs | Restricted log destination, separate from recruitment records | Record request identifiers, timings and error types. Omit names, contact details, uploads, invitation codes, free text and query strings. |

**Sizing example.** At 5,000 applications per month and an assumed 100 KB of stored data each, raw growth is about 0.5 GB per month before expiry, indexes, sessions and operational overhead. Measure database size before and after a synthetic batch. Seven 10 GB backup files already use 70 GB. Increase the backup tier or change the backup strategy before the next rotation exceeds capacity. The database and backup allocations serve different purposes.

**Recovery.** [Lightsail point-in-time recovery](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-creating-a-database-from-point-in-time-backup.html) offers five-minute restore increments over the previous seven days. [Deleting the database removes those automatic backups](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-faq-databases.html). Schedule independent nightly encrypted PostgreSQL exports to a [private bucket](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bucket-security-best-practices.html) under separate backup administration. Keep decryption keys out of the app and bucket. Limit retention to seven daily copies or a shorter approved window. If provider backup retention conflicts with a source agreement, keep that source disabled until resolved.

Target at most 15 minutes of data loss and four hours to restore for ordinary database incidents. If only the nightly copy survives, allow for up to 24 hours of data loss and measure recovery separately. Prove both paths before launch. This plan leaves a region-wide outage uncovered. Price an approved second location before promising regional disaster recovery.

## How to put it into service

1. **Prepare a clean environment.** Keep the [SQLite demo](../hire/settings.py) isolated. Provision a new hostname, secrets, private database and bucket per employer. Run migrations on an empty database. Never copy the demo database or seed demo accounts in production. Confirm the database version available in Mumbai. The [Lightsail engine guide](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-choosing-a-database.html) lists PostgreSQL 16 while [local Compose](../docker-compose.yml) specifies 17. Test the exact target version against [Django requirements](https://docs.djangoproject.com/en/5.2/ref/databases/) before committing.
2. **Harden the web application.** Use HTTPS, a trusted reverse proxy, Django and Waitress. Keep the app port private. Require explicit hosts, production secrets and PostgreSQL settings. Reject unsafe startup defaults. Add staff MFA, role checks, protected logs and shared throttling. Use separate credentials for application queries, migrations and backup work.
3. **Test with synthetic records.** Check duplicate imports, simultaneous bookings, invitation expiry, phone layouts, cross-company isolation, backup restores and server failure. Make the candidate text path usable throughout. Keep live job-board sync, automatic messages, voice models and automated hiring decisions off.
4. **Launch with one employer.** Use a limited set of jobs after sign-off. Review recruiter workload, interview bookings, failures, privacy requests and costs during the first week. Add a second employer only after verifying isolation, service recovery and the cost per employer.

The [launch checklist](LAUNCH_CHECKLIST.md) assigns each step to a role and defines the evidence needed to go live. The existing [deployment notes](DEPLOYMENT.md) describe today's local setup.
