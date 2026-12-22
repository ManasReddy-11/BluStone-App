"""Take a consistent SQLite snapshot before a local migration."""

from pathlib import Path
import os, sqlite3, datetime

root = Path(__file__).resolve().parents[1]
if os.getenv("PGHOST"):
    raise SystemExit("Use a verified PostgreSQL backup before migrating.")
db = root / "local.sqlite3"
if db.exists():
    folder = root / ".private" / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (
        "before-migration-"
        + datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        + ".sqlite3"
    )
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as src, sqlite3.connect(
        target
    ) as dst:
        src.backup(dst)
        if (
            dst.execute("pragma integrity_check").fetchone() != ("ok",)
            or dst.execute("pragma foreign_key_check").fetchall()
        ):
            raise SystemExit("Backup verification failed")
    print("Verified", target)
