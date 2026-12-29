from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, new_id, utcnow
from app.errors import ApiError, clean_str
from app.routes.admin_common import audit
from app.routes.auth import admin_required

backups_bp = Blueprint("backups", __name__)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_backup_archive(zip_path: Path) -> tuple[bool, str]:
    if not zip_path.is_file():
        return False, "Backup archive is missing."
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                return False, f"Archive integrity check failed at {bad}."
            names = set(zf.namelist())
            if "manifest.json" not in names:
                return False, "Manifest is missing from the archive."
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            db_entry = manifest.get("database_entry")
            if db_entry and db_entry not in names:
                return False, "Database file is missing from the archive."
        return True, "Archive passed integrity, manifest and database checks."
    except (zipfile.BadZipFile, OSError, ValueError, KeyError) as exc:
        return False, f"Backup verification failed: {exc}"


def create_backup_archive(config: dict, destination: Path, *, includes_media: bool) -> dict:
    db_path = Path(config["DATABASE_PATH"])
    upload_dir = Path(config["UPLOAD_DIR"])
    backup_dir = Path(config["BACKUP_DIR"])
    backup_dir.mkdir(parents=True, exist_ok=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    work_dir = Path(tempfile.mkdtemp(prefix="backup-work-", dir=str(backup_dir)))
    try:
        snapshot_path = work_dir / "database.sqlite"
        source = sqlite3.connect(str(db_path))
        target = sqlite3.connect(str(snapshot_path))
        try:
            source.backup(target)
        finally:
            target.close()
            source.close()
        manifest = {
            "format": "strawhat-pirates-backup-v1",
            "created_at": utcnow(),
            "includes_media": includes_media,
            "database_entry": "database/strawhat.sqlite",
            "database_sha256": sha256_file(snapshot_path),
            "media_entry_prefix": "media/" if includes_media else None,
        }
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.write(snapshot_path, "database/strawhat.sqlite")
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
            if includes_media and upload_dir.exists():
                for file_path in sorted(upload_dir.rglob("*")):
                    if file_path.is_file() and not file_path.is_symlink():
                        rel = file_path.relative_to(upload_dir).as_posix()
                        zf.write(file_path, f"media/{rel}")
        ok, message = verify_backup_archive(destination)
        if not ok:
            raise RuntimeError(message)
        return {"manifest": manifest, "checksum": sha256_file(destination), "size": destination.stat().st_size, "verification": message}
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _backup_path(row: dict) -> Path:
    return Path(current_app.config["BACKUP_DIR"]) / row["filename"]


@backups_bp.get("/admin/backups")
@admin_required
def list_backups():
    rows = fetch_all(get_db(), "SELECT * FROM backups ORDER BY created_at DESC, rowid DESC")
    directory = Path(current_app.config["BACKUP_DIR"])
    return jsonify(
        {
            "backups": [S.serialize_backup(r) for r in rows],
            "backup_directory": str(directory),
            "restore_note": "Backups include a consistent SQLite database snapshot and, when selected, all uploaded media. Restore using the documented CLI procedure while the application is stopped.",
        }
    )


@backups_bp.post("/admin/backups")
@admin_required
def create_backup():
    data = request.get_json(silent=True) or {}
    includes_media = data.get("includes_media", True)
    includes_media = bool(includes_media) if not isinstance(includes_media, str) else includes_media.lower() in ("1", "true", "yes")
    note = clean_str(data.get("note"), 300)
    db = get_db()
    bid = new_id()
    now = utcnow()
    stamp = now.replace("-", "").replace(":", "").replace("T", "-").replace("Z", "")
    filename = f"strawhat-backup-{stamp}-{bid[:6]}.zip"
    backup_dir = Path(current_app.config["BACKUP_DIR"])
    backup_dir.mkdir(parents=True, exist_ok=True)
    destination = backup_dir / filename
    db.execute(
        """INSERT INTO backups (id, filename, size_bytes, checksum_sha256, includes_media, status, note, created_by, created_by_name, created_at)
           VALUES (?, ?, 0, '', ?, 'creating', ?, ?, ?, ?)""",
        (bid, filename, 1 if includes_media else 0, note, g.admin_user["id"], g.admin_user["full_name"], now),
    )
    db.commit()
    try:
        result = create_backup_archive(current_app.config, destination, includes_media=includes_media)
    except Exception as exc:
        db.execute("UPDATE backups SET status='failed', note=? WHERE id=?", ((note + " | " if note else "") + f"Failed: {exc}"[:300], bid))
        audit(db, "backup.create_failed", entity_type="backup", entity_id=bid, summary=f"Backup failed: {exc}")
        db.commit()
        raise ApiError("Backup could not be created or verified. No successful backup was recorded.", 500)
    db.execute(
        "UPDATE backups SET size_bytes=?, checksum_sha256=?, status='verified' WHERE id=?",
        (result["size"], result["checksum"], bid),
    )
    audit(db, "backup.create", entity_type="backup", entity_id=bid, summary=f"Created and verified backup {filename}", metadata={"size_bytes": result["size"], "includes_media": includes_media})
    db.commit()
    row = fetch_one(db, "SELECT * FROM backups WHERE id = ?", (bid,))
    return jsonify({"backup": S.serialize_backup(row), "verification": result["verification"]}), 201


@backups_bp.get("/admin/backups/<backup_id>/download")
@admin_required
def download_backup(backup_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM backups WHERE id = ?", (backup_id,))
    if not row:
        raise ApiError("Backup not found.", 404)
    path = _backup_path(row)
    if not path.is_file():
        raise ApiError("Backup archive file is missing from storage.", 404)
    audit(db, "backup.download", entity_type="backup", entity_id=backup_id, summary=f"Downloaded backup {row['filename']}")
    db.commit()
    return send_file(path, as_attachment=True, download_name=row["filename"], mimetype="application/zip")


@backups_bp.post("/admin/backups/<backup_id>/verify")
@admin_required
def verify_backup(backup_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM backups WHERE id = ?", (backup_id,))
    if not row:
        raise ApiError("Backup not found.", 404)
    path = _backup_path(row)
    checks: list[dict] = []
    exists = path.is_file()
    checks.append({"check": "Archive exists", "passed": exists})
    checksum = ""
    checksum_ok = False
    if exists:
        checksum = sha256_file(path)
        checksum_ok = bool(row["checksum_sha256"]) and checksum == row["checksum_sha256"]
        checks.append({"check": "SHA-256 checksum matches recorded value", "passed": checksum_ok})
        archive_ok, archive_msg = verify_backup_archive(path)
        checks.append({"check": "ZIP integrity, manifest and database entry", "passed": archive_ok, "detail": archive_msg})
    else:
        archive_ok = False
        archive_msg = "Backup archive is missing from storage."
        checks.append({"check": "ZIP integrity, manifest and database entry", "passed": False, "detail": archive_msg})
    all_ok = exists and checksum_ok and archive_ok
    db.execute("UPDATE backups SET status=? WHERE id=?", ("verified" if all_ok else "failed", backup_id))
    audit(db, "backup.verify", entity_type="backup", entity_id=backup_id, summary=f"Re-verified backup {row['filename']}: {'passed' if all_ok else 'failed'}")
    db.commit()
    return jsonify({"ok": all_ok, "checks": checks, "backup": S.serialize_backup(fetch_one(db, "SELECT * FROM backups WHERE id = ?", (backup_id,)))})


@backups_bp.delete("/admin/backups/<backup_id>")
@admin_required
def delete_backup(backup_id: str):
    if request.args.get("confirm") != "true":
        raise ApiError("Confirm backup deletion with ?confirm=true.", 400)
    db = get_db()
    row = fetch_one(db, "SELECT * FROM backups WHERE id = ?", (backup_id,))
    if not row:
        raise ApiError("Backup not found.", 404)
    path = _backup_path(row)
    if path.is_file():
        path.unlink()
    db.execute("DELETE FROM backups WHERE id = ?", (backup_id,))
    audit(db, "backup.delete", entity_type="backup", entity_id=backup_id, summary=f"Deleted backup {row['filename']}")
    db.commit()
    return jsonify({"message": "Backup deleted."})
