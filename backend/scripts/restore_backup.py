#!/usr/bin/env python3
"""Restore a Strawhat Pirates CMS backup archive (database + media).

Usage (run from the backend directory, with the application stopped):

    .venv/bin/python scripts/restore_backup.py /path/to/strawhat-backup-*.zip \
        --database storage/strawhat.db --uploads storage/uploads --yes

The script verifies archive integrity, checks the database SHA-256 against the
manifest, runs SQLite integrity checks on the extracted database, saves the
current database aside as a timestamped `.pre-restore-*.bak` file, then swaps
the database and (when present) extracts the media files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REQUIRED_TABLES = {
    "admin_users",
    "admin_sessions",
    "site_settings",
    "team_content",
    "media_assets",
    "services",
    "service_categories",
    "projects",
    "project_categories",
    "combo_packages",
    "social_platforms",
    "contact_inquiries",
    "content_revisions",
    "activity_logs",
    "backups",
    "schema_migrations",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fail(message: str, code: int = 1) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(code)


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore a Strawhat Pirates backup archive")
    parser.add_argument("archive", help="Path to the backup .zip file")
    parser.add_argument("--database", default="storage/strawhat.db", help="Target SQLite database path")
    parser.add_argument("--uploads", default="storage/uploads", help="Target uploads directory")
    parser.add_argument("--skip-media", action="store_true", help="Restore only the database, leave uploads untouched")
    parser.add_argument("--yes", action="store_true", help="Confirm the restore without an interactive prompt")
    args = parser.parse_args()

    archive = Path(args.archive).expanduser().resolve()
    database = Path(args.database).expanduser().resolve()
    uploads = Path(args.uploads).expanduser().resolve()

    if not archive.is_file():
        fail(f"Backup archive not found: {archive}")

    if not args.yes:
        print("This will replace the live database" + ("" if args.skip_media else " and merge uploaded media files") + ".")
        print(f"  Archive : {archive}")
        print(f"  Database: {database}")
        if not args.skip_media:
            print(f"  Uploads : {uploads}")
        print("Stop the backend server before continuing.")
        answer = input("Type RESTORE to continue: ").strip()
        if answer != "RESTORE":
            print("Restore cancelled.")
            return 2

    with tempfile.TemporaryDirectory(prefix="strawhat-restore-") as tmp_name:
        tmp = Path(tmp_name)
        try:
            with zipfile.ZipFile(archive, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    fail(f"Archive failed integrity check at entry: {bad}")
                names = set(zf.namelist())
                if "manifest.json" not in names:
                    fail("manifest.json is missing from the archive")
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                db_entry = manifest.get("database_entry")
                if not db_entry or db_entry not in names:
                    fail("Database entry is missing from the archive")
                db_bytes = zf.read(db_entry)
                expected = manifest.get("database_sha256")
                actual = sha256_bytes(db_bytes)
                if expected and actual != expected:
                    fail("Database checksum does not match the manifest. The backup may be corrupted.")
                candidate_db = tmp / "strawhat.sqlite"
                candidate_db.write_bytes(db_bytes)

                # Validate SQLite structure and expected tables before touching the live database.
                conn = sqlite3.connect(str(candidate_db))
                try:
                    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
                    if integrity != "ok":
                        fail(f"Restored database failed integrity check: {integrity}")
                    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    missing = REQUIRED_TABLES - tables
                    if missing:
                        fail("Restored database is missing expected tables: " + ", ".join(sorted(missing)))
                    migrations = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
                finally:
                    conn.close()

                database.parent.mkdir(parents=True, exist_ok=True)
                backup_copy = None
                if database.exists():
                    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                    backup_copy = database.with_name(f"{database.name}.pre-restore-{stamp}.bak")
                    shutil.copy2(database, backup_copy)
                    print(f"Previous database saved as: {backup_copy}")
                for suffix in ("-wal", "-shm"):
                    sidecar = Path(str(database) + suffix)
                    if sidecar.exists():
                        sidecar.unlink()
                shutil.copy2(candidate_db, database)

                media_count = 0
                media_prefix = manifest.get("media_entry_prefix") or "media/"
                if not args.skip_media:
                    uploads.mkdir(parents=True, exist_ok=True)
                    for entry in names:
                        if not entry.startswith(media_prefix) or entry.endswith("/"):
                            continue
                        rel = entry[len(media_prefix):]
                        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
                            fail(f"Unsafe path inside archive: {entry}")
                        target = (uploads / rel).resolve()
                        if not target.is_relative_to(uploads):
                            fail(f"Unsafe path inside archive: {entry}")
                        target.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(entry) as src, open(target, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        media_count += 1

                print("Restore completed successfully.")
                print(f"  Creates at         : {manifest.get('created_at', 'unknown')}")
                print(f"  Schema migrations  : {migrations}")
                print(f"  Media files written: {media_count}" if not args.skip_media else "  Media files       : skipped")
                print("  Start the backend and sign in to verify content, then create a fresh backup.")
        except zipfile.BadZipFile as exc:
            fail(f"Not a valid zip archive: {exc}")
        except (OSError, sqlite3.Error, ValueError, KeyError) as exc:
            fail(f"Restore failed: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
