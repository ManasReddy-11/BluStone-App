# Data model

One deployment per organization. Office is a singleton by convention. Jobs belong to that deployment. Django auth and database sessions are local to it.

```mermaid
erDiagram
    Job ||--o{ Campaign : promotes
    Job ||--o{ Application : receives
    Campaign o|--o{ Application : attributes
    Slot o|--o| Application : reserves
    Source ||..o{ Application : "source name"
    ImportBatch o|--o{ Application : inserts
    Application ||--o{ MatchReview : left
    Application ||--o{ MatchReview : right
    User ||..o{ Audit : "actor name"
```

Solid edges are database constraints. Dashed edges denote name matches. Source configuration can be absent. See [the migrations](../ats/migrations/) for the exact columns, indexes and defaults. 0003_office_privacy.py adds the company's own privacy text. On PostgreSQL the table shared_state holds import previews and request counters for a few minutes. UUIDs identify application, campaign, job, slot and audit rows. A separate unique private reference grants candidate access. Email and normalized phone are indexed and intentionally nonunique. A slot has a unique start and at most one reservation. Deleting an application releases its slot. Closing it, or a candidate request for withdrawal or deletion, releases an upcoming slot and keeps a past one.

Application stores one applicant snapshot per submission, with source, external identifier, optional import/sync timestamps, consent version, optional pool consent and job. JSON holds résumé facts with original lines, assessment prompts and replies, manual checks, outcomes, notes and privacy requests. Duplicate estimates affect aggregate reporting only. Review updates use transactions. No separate master person or automatic merges. Audit keeps opaque target IDs independently from erased records.