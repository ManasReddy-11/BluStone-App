# DEPLOYMENT

To host clients, use [the hosting kit](HOSTING.md). It does everything below by itself. This page is for a local or hand-made setup.

## Local setup
Follow README. demo.cmd is for an empty synthetic instance. For a clean non-demo environment install the lock with Python 3.13 pip, run manage.py migrate then manage.py createsuperuser. Do not copy the demo database. Provide a distinct SECRET_KEY through process environment. .env.example is documentation only. Default secret file is local development material.

For PostgreSQL set PGPASSWORD privately and run docker compose up -d database. Set PGHOST=127.0.0.1, PGUSER=hirelocal and PGDATABASE=hirelocal in the same application environment before migration. The tests pass on PostgreSQL 17. Use dedicated least-privilege application roles in production. One deployment and database per company. Start with python -m waitress --listen=127.0.0.1:8000 hire.wsgi:application.

## Upgrade and retention

Before applying migrations stop the local service and run python scripts/backup_local.py for SQLite. Keep verified private snapshots protected and subject to applicable deletion windows. The local Windows launcher checks for pending migrations before upgrading an existing database. PostgreSQL requires a separately verified backup. Never use demo.cmd to seed live environments.

Schedule manage.py purge_imports for the start of each day in Asia/Kolkata before any production use. It deletes expired imports and cascades to match reviews. Verify no stale restored copy becomes active. The ordinary request guard also purges overdue imports. Review all conditions in [the import guide](CANDIDATE_IMPORT_GUIDE.md) before considering activation.

## Operations
Administrators see applications past the limit above their list. Run manage.py retention for the same list with people who were hired included. Stop writes and use SQLite online backup or pg_dump -Fc. Encrypt backups with restricted access and documented expiry. Restore SQLite into a new directory or pg_restore into a fresh isolated database. Validate migration status, row counts, permissions, application references and booking uniqueness. Reconcile erasures before switching. Never overwrite a live database to rehearse a restore.

## Release gates
No public rollout authorized. Review allowed hosts, TLS termination, trusted proxy scheme, request limits, HTTPS=1 cookies and redirect, HSTS scope, secret rotation, logs, monitoring, file sandbox, incident response, accessibility, retention and processor agreements. Validate rollback and load. Run manage.py check --deploy. Do not enable HSTS preload or include subdomains without domain-wide approval.