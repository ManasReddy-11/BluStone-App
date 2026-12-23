# API REFERENCE

Same-origin HTML routes. Mutations use session cookies, POST and Django CSRF tokens. No external API, CORS contract, sync endpoint or webhook.

|Route|Access and operation|
|---|---|
|/ and /login/|HR entry and sign-in. Staff go to /hr/.|
|/careers/ and /job/{uuid}/?c={campaign}|Public approved roles. POST multipart name, email or phone, consent, optional document and candidate fields. Redirect to portal.|
|/status/ and /portal/|POST key to exchange a private reference for session access. Submit kind and detail for a request.|
|/practice/|Invited session. POST lang, then zero-based turn and answer.|
|/voice/|Invited local mode only. POST audio and consent=yes. Returns text JSON.|
|/booking/|GET ICS, POST slot UUID or blank for cancellation when scheduled.|
|/login/ and /logout/|Session sign-in and POST sign-out|
|/healthz/|Answers ok when the database answers. No other information.|
|/hr/|Staff filters q, stage, source, applied, job_id, batch_id, queue and page. Administrator POST exports the filtered list as CSV without names, or every detail with full=1. With queue=due, erase=1 and confirm=ERASE plus the number of listed applications deletes them.|
|/hr/jobs/ and /hr/campaigns/|Staff create, append UUID and slash to edit.|
|/hr/person/{id}/|Staff records stage and notes. Administrator erasure requires confirm=ERASE and erase field.|
|/hr/verify/{id}/ and /hr/outcome/{id}/|Staff evidence, interview and retention records|
|/hr/integrations/|Staff source cards. Append Apna/ or WorkIndia/ followed by history/ or administrator settings/.|
|/hr/copilot/|Staff POST question and optional candidate UUID. No write actions.|
|/hr/person/{id}/contact/, invite/, match/{other}/|Staff POST history, one-time invitation or match review.|
|/invitation/ and /checkin/|POST invitation code then use session for voluntary check-in, assessment or portal.|
|/hr/imports/{id}/errors/ and rollback/|Authorized error CSV and administrator POST with confirm=ROLLBACK.|
|/hr/imports/|Staff with add_importbatch permission preview file or manual CSV against job and source. POST commit ticket and authorized confirmation within five minutes.|
|/hr/interviews/ and /hr/reports/|Staff slots and aggregate metrics. Append a slot UUID and POST cancel or remove. Administrator saves cost.|
|/hr/team/|Administrator adds staff and gets a one-time password link. Append the account number and POST action=link, role, disable or enable.|
|/hr/password/ and /set-password/{uid}/{token}/|Signed-in staff change their password. A one-time link sets the first one.|
|/hr/settings/, /hr/correct/{id}/, /hr/audit/, /hr/health/|Administrator workplace gate, corrections, history and local rehearsal|

Missing private sessions redirect or return 404. Invalid forms redisplay errors. More than 100 POST requests a minute from one address receive 429. For sign-in, private references, invitation codes and passwords the limit is 10. Body ceiling 3,000,000 bytes by Content-Length.