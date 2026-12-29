from __future__ import annotations

import io
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from conftest import ADMIN_1, PASSWORD, first_project_category_id, login, make_image_bytes, sample_project_payload, upload_image


# ---------------------------------------------------------------- Media


def test_media_upload_processing_update_replace_delete(client, admin_headers, app):
    response = upload_image(client, admin_headers, title="Hero shot")
    assert response.status_code == 201, response.get_data(as_text=True)
    media = response.get_json()["media"]
    assert media["media_type"] == "image"
    assert media["mime_type"] == "image/webp"
    assert media["width"] == 640 and media["height"] == 480
    assert media["tags"] == ["qa", "sample"]
    assert media["size_bytes"] > 0
    stored = Path(app.config["UPLOAD_DIR"]) / media["filename"]
    thumb = Path(app.config["UPLOAD_DIR"]) / "thumbs" / Path(media["thumbnail_url"]).name
    assert stored.is_file() and thumb.is_file()
    assert client.get(media["thumbnail_url"]).status_code == 200

    details = client.get(f"/api/v1/admin/media/{media['id']}", headers=admin_headers).get_json()["media"]
    assert details["usage"] == []

    updated = client.patch(f"/api/v1/admin/media/{media['id']}", headers=admin_headers, json={"title": "Renamed shot", "alt_text": "New alt", "tags": ["one", "two"]})
    assert updated.status_code == 200
    assert updated.get_json()["media"]["title"] == "Renamed shot"
    assert updated.get_json()["media"]["tags"] == ["one", "two"]

    replaced_bytes = make_image_bytes(color=(10, 200, 140), size=(320, 200), fmt="JPEG")
    replaced = client.post(
        f"/api/v1/admin/media/{media['id']}/replace",
        headers=admin_headers,
        data={"file": (io.BytesIO(replaced_bytes), "new.jpg")},
        content_type="multipart/form-data",
    )
    assert replaced.status_code == 200, replaced.get_data(as_text=True)
    new_media = replaced.get_json()["media"]
    assert new_media["id"] == media["id"]
    assert new_media["width"] == 320 and new_media["height"] == 200
    assert new_media["filename"] != media["filename"]
    assert not stored.is_file()
    assert (Path(app.config["UPLOAD_DIR"]) / new_media["filename"]).is_file()

    removed = client.delete(f"/api/v1/admin/media/{media['id']}", headers=admin_headers)
    assert removed.status_code == 200
    assert not (Path(app.config["UPLOAD_DIR"]) / new_media["filename"]).is_file()
    assert client.get(f"/api/v1/admin/media/{media['id']}", headers=admin_headers).status_code == 404


def test_media_upload_validation(client, admin_headers, app):
    missing = client.post("/api/v1/admin/media", headers=admin_headers, data={}, content_type="multipart/form-data")
    assert missing.status_code == 422

    text_file = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"hello world"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert text_file.status_code == 422

    fake_png = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"not really a png file"), "fake.png")},
        content_type="multipart/form-data",
    )
    assert fake_png.status_code == 422

    html_disguised = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"<html><script>alert(1)</script></html>"), "xss.html")},
        content_type="multipart/form-data",
    )
    assert html_disguised.status_code == 422

    # Size limit enforcement.
    app.config["MAX_IMAGE_MB"] = 0
    too_big = upload_image(client, admin_headers)
    assert too_big.status_code == 422
    assert "MB limit" in too_big.get_json()["detail"]
    app.config["MAX_IMAGE_MB"] = 12

    # Fake MP4 magic bytes rejected, valid header accepted.
    bad_mp4 = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"0" * 64), "clip.mp4")},
        content_type="multipart/form-data",
    )
    assert bad_mp4.status_code == 422
    good_mp4 = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={"file": (io.BytesIO(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128), "clip.mp4"), "title": "Clip"},
        content_type="multipart/form-data",
    )
    assert good_mp4.status_code == 201, good_mp4.get_data(as_text=True)
    video = good_mp4.get_json()["media"]
    assert video["media_type"] == "video" and video["mime_type"] == "video/mp4"
    # Deleting an unused video removes its file.
    assert client.delete(f"/api/v1/admin/media/{video['id']}", headers=admin_headers).status_code == 200

    # Video with a manually supplied poster image.
    poster = make_image_bytes((20, 20, 20), (400, 300), "PNG")
    with_poster = client.post(
        "/api/v1/admin/media",
        headers=admin_headers,
        data={
            "file": (io.BytesIO(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 128), "clip2.mp4"),
            "title": "Clip with poster",
            "thumbnail": (io.BytesIO(poster), "poster.png"),
        },
        content_type="multipart/form-data",
    )
    assert with_poster.status_code == 201, with_poster.get_data(as_text=True)
    video2 = with_poster.get_json()["media"]
    assert video2["thumbnail_url"].startswith("/uploads/thumbs/")
    assert client.get(video2["thumbnail_url"]).status_code == 200


def test_media_list_filters_and_pagination(client, admin_headers):
    for i in range(3):
        upload_image(client, admin_headers, title=f"Gallery {i}")
    listing = client.get("/api/v1/admin/media?media_type=image&limit=2", headers=admin_headers).get_json()
    assert listing["total"] == 3
    assert len(listing["media"]) == 2
    assert listing["pages"] == 2
    search = client.get("/api/v1/admin/media?q=Gallery%201", headers=admin_headers).get_json()
    assert search["total"] == 1


# ---------------------------------------------------------------- Inquiries


def _submit_inquiry(client, name="Asha Verma", email="asha@example.com", description=None):
    return client.post(
        "/api/v1/public/contact",
        json={
            "name": name,
            "email": email,
            "company": "Example Co",
            "service_interest": "ai-automation",
            "project_description": description or "We want to automate a repetitive internal reporting workflow across two tools.",
            "preferred_contact_method": "Email",
            "source_page": "/about-services",
        },
    )


def test_inquiry_management(client, admin_headers):
    first = _submit_inquiry(client).get_json()
    _submit_inquiry(client, name="Second Person", email="second@example.com")
    listing = client.get("/api/v1/admin/inquiries", headers=admin_headers).get_json()
    assert listing["total"] == 2
    assert listing["counts"]["new"] == 2

    detail = client.get(f"/api/v1/admin/inquiries/{first['id']}", headers=admin_headers).get_json()["inquiry"]
    assert detail["name"] == "Asha Verma"
    assert detail["service_interest"] == "ai-automation"

    updated = client.patch(
        f"/api/v1/admin/inquiries/{first['id']}",
        headers=admin_headers,
        json={"status": "reviewing", "admin_notes": "Scheduled a discovery call."},
    )
    assert updated.status_code == 200
    assert updated.get_json()["inquiry"]["status"] == "reviewing"
    assert updated.get_json()["inquiry"]["admin_notes"] == "Scheduled a discovery call."
    invalid = client.patch(f"/api/v1/admin/inquiries/{first['id']}", headers=admin_headers, json={"status": "bogus"})
    assert invalid.status_code == 422

    assert client.get("/api/v1/admin/inquiries?status=reviewing", headers=admin_headers).get_json()["total"] == 1
    assert client.get("/api/v1/admin/inquiries?q=Second", headers=admin_headers).get_json()["total"] == 1

    assert client.delete(f"/api/v1/admin/inquiries/{first['id']}", headers=admin_headers).status_code == 400
    assert client.delete(f"/api/v1/admin/inquiries/{first['id']}?confirm=true", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/admin/inquiries/{first['id']}", headers=admin_headers).status_code == 404


# ---------------------------------------------------------------- Admin users


def test_admin_user_management(client, admin_headers):
    created = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={"full_name": "Third Partner", "email": "third@test.example", "password": "ThirdPass@2026!"},
    )
    assert created.status_code == 201
    user = created.get_json()["user"]
    assert user["role"] == "admin"
    assert "password_hash" not in user

    duplicate = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={"full_name": "Dup", "email": "third@test.example", "password": "ThirdPass@2026!"},
    )
    assert duplicate.status_code == 409
    weak = client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={"full_name": "Weak", "email": "weak@test.example", "password": "short"},
    )
    assert weak.status_code == 422

    third_headers = login(client, "third@test.example", "ThirdPass@2026!")
    assert client.get("/api/v1/auth/me", headers=third_headers).status_code == 200

    me = client.get("/api/v1/auth/me", headers=admin_headers).get_json()["user"]
    self_deactivate = client.patch(f"/api/v1/admin/users/{me['id']}", headers=admin_headers, json={"is_active": False})
    assert self_deactivate.status_code == 422

    renamed = client.patch(
        f"/api/v1/admin/users/{user['id']}",
        headers=admin_headers,
        json={"full_name": "Third Renamed", "is_active": True, "password": "NewThirdPass@2026!"},
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["user"]["full_name"] == "Third Renamed"
    # Password reset revokes existing sessions for that user.
    assert client.get("/api/v1/auth/me", headers=third_headers).status_code == 401
    assert login(client, "third@test.example", "NewThirdPass@2026!")

    users = client.get("/api/v1/admin/users", headers=admin_headers).get_json()["users"]
    assert len(users) == 2
    assert all("password_hash" not in u for u in users)


# ---------------------------------------------------------------- Revisions


def test_project_revision_restore_and_missing_reference_handling(client, admin_headers):
    category_id = first_project_category_id(client)
    project = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, title="Revision Project", short_description="Original short description for revision testing."),
    ).get_json()["project"]
    previous_version = client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).get_json()["project"]

    updated = client.patch(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers, json={"title": "Revision Project v2", "short_description": "Updated short description for revision testing."})
    assert updated.status_code == 200
    revisions = client.get(f"/api/v1/admin/revisions?entity_type=project&entity_id={project['id']}", headers=admin_headers).get_json()["revisions"]
    update_rev = next(r for r in revisions if r["change_type"] == "update")

    restored = client.post(f"/api/v1/admin/revisions/{update_rev['id']}/restore", headers=admin_headers, json={"version": "previous"})
    assert restored.status_code == 200
    assert client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).get_json()["project"]["title"] == "Revision Project"

    bad_version = client.post(f"/api/v1/admin/revisions/{update_rev['id']}/restore", headers=admin_headers, json={"version": "nonsense"})
    assert bad_version.status_code == 422

    # Delete the project, then restore it from the delete revision.
    assert client.delete(f"/api/v1/admin/projects/{project['id']}?confirm=true", headers=admin_headers).status_code == 200
    delete_rev = client.get(f"/api/v1/admin/revisions?entity_type=project&entity_id={project['id']}", headers=admin_headers).get_json()["revisions"][0]
    assert delete_rev["change_type"] == "delete"
    resurrect = client.post(f"/api/v1/admin/revisions/{delete_rev['id']}/restore", headers=admin_headers, json={"version": "previous"})
    assert resurrect.status_code == 200, resurrect.get_data(as_text=True)
    assert client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).status_code == 200

    # Restoring a version that references a deleted category fails safely (409) and leaves data intact.
    categories = client.get("/api/v1/admin/project-categories", headers=admin_headers).get_json()["categories"]
    other = next(c for c in categories if c["id"] != category_id)
    temp_cat = client.post("/api/v1/admin/project-categories", headers=admin_headers, json={"name": "Temporary Category"}).get_json()["category"]
    # Move the project into the temporary category, then back out again.
    assert client.patch(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers, json={"category_id": temp_cat["id"]}).status_code == 200
    assert client.patch(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers, json={"category_id": other["id"]}).status_code == 200
    # Now the category is empty and can be deleted; the latest update revision still remembers it as the previous category.
    assert client.delete(f"/api/v1/admin/project-categories/{temp_cat['id']}", headers=admin_headers).status_code == 200
    latest = client.get(f"/api/v1/admin/revisions?entity_type=project&entity_id={project['id']}", headers=admin_headers).get_json()["revisions"][0]
    failure = client.post(f"/api/v1/admin/revisions/{latest['id']}/restore", headers=admin_headers, json={"version": "previous"})
    assert failure.status_code == 409
    assert "referenced item" in failure.get_json()["detail"]
    # The failed restore was rolled back: the project remains in the valid category.
    unchanged = client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).get_json()["project"]
    assert unchanged["category_id"] == other["id"]


def test_activity_log_and_overview(client, admin_headers):
    category_id = first_project_category_id(client)
    client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload(category_id))
    overview = client.get("/api/v1/admin/overview", headers=admin_headers).get_json()
    assert overview["counts"]["draft_projects"] == 1
    assert overview["counts"]["active_services"] == 10
    assert overview["counts"]["active_packages"] == 5
    assert overview["counts"]["project_categories"] == 9
    assert len(overview["recent_activity"]) >= 1

    activity = client.get("/api/v1/admin/activity", headers=admin_headers).get_json()
    assert activity["total"] >= 2
    actions = {item["action"] for item in activity["activity"]}
    assert "auth.login" in actions
    assert "project.create" in actions
    search = client.get("/api/v1/admin/activity?q=project.create", headers=admin_headers).get_json()
    assert search["total"] == 1
    login_events = client.get("/api/v1/admin/activity?q=qa-none", headers=admin_headers).get_json()
    assert login_events["total"] == 0


# ---------------------------------------------------------------- Backups


def test_backup_create_verify_download_tamper_and_delete(client, admin_headers, app):
    media = upload_image(client, admin_headers, title="Backup image").get_json()["media"]
    create = client.post("/api/v1/admin/backups", headers=admin_headers, json={"includes_media": True, "note": "Pre-release snapshot"})
    assert create.status_code == 201, create.get_data(as_text=True)
    backup = create.get_json()["backup"]
    assert backup["status"] == "verified"
    assert backup["includes_media"] is True
    assert backup["size_bytes"] > 0
    assert len(backup["checksum_sha256"]) == 64
    assert backup["note"] == "Pre-release snapshot"

    archive_path = Path(app.config["BACKUP_DIR"]) / backup["filename"]
    assert archive_path.is_file()
    listing = client.get("/api/v1/admin/backups", headers=admin_headers).get_json()
    assert listing["backups"][0]["id"] == backup["id"]

    verify = client.post(f"/api/v1/admin/backups/{backup['id']}/verify", headers=admin_headers)
    assert verify.status_code == 200
    assert verify.get_json()["ok"] is True
    assert all(check["passed"] for check in verify.get_json()["checks"])

    download = client.get(f"/api/v1/admin/backups/{backup['id']}/download", headers=admin_headers)
    assert download.status_code == 200
    assert download.mimetype == "application/zip"
    assert len(download.data) == backup["size_bytes"]
    assert download.data[:2] == b"PK"
    import zipfile

    with zipfile.ZipFile(io.BytesIO(download.data)) as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "database/strawhat.sqlite" in names
        assert f"media/{media['filename']}" in names
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["includes_media"] is True

    # Database-only backup.
    db_only = client.post("/api/v1/admin/backups", headers=admin_headers, json={"includes_media": False}).get_json()["backup"]
    with zipfile.ZipFile(Path(app.config["BACKUP_DIR"]) / db_only["filename"]) as zf:
        assert not any(n.startswith("media/") for n in zf.namelist())

    # Tampering is detected by verification.
    data = bytearray(archive_path.read_bytes())
    data[-30] ^= 0xFF
    archive_path.write_bytes(bytes(data))
    tampered = client.post(f"/api/v1/admin/backups/{backup['id']}/verify", headers=admin_headers)
    assert tampered.status_code == 200
    assert tampered.get_json()["ok"] is False
    assert tampered.get_json()["backup"]["status"] == "failed"

    assert client.delete(f"/api/v1/admin/backups/{backup['id']}", headers=admin_headers).status_code == 400
    assert client.delete(f"/api/v1/admin/backups/{backup['id']}?confirm=true", headers=admin_headers).status_code == 200
    assert not archive_path.exists()
    assert client.get(f"/api/v1/admin/backups/{backup['id']}/download", headers=admin_headers).status_code == 404


def test_restore_cli_round_trip(client, admin_headers, app, tmp_path):
    media = upload_image(client, admin_headers, title="Restore image").get_json()["media"]
    backup = client.post("/api/v1/admin/backups", headers=admin_headers, json={"includes_media": True}).get_json()["backup"]
    archive = Path(app.config["BACKUP_DIR"]) / backup["filename"]

    backend_dir = Path(__file__).resolve().parent.parent
    target_db = tmp_path / "restored" / "strawhat.db"
    target_uploads = tmp_path / "restored" / "uploads"
    script = backend_dir / "scripts" / "restore_backup.py"
    result = subprocess.run(
        [sys.executable, str(script), str(archive), "--database", str(target_db), "--uploads", str(target_uploads), "--yes"],
        capture_output=True,
        text=True,
        cwd=str(backend_dir),
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Restore completed successfully" in result.stdout
    assert target_db.is_file()
    assert (target_uploads / media["filename"]).is_file()
    conn = sqlite3.connect(str(target_db))
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("SELECT COUNT(*) FROM services").fetchone()[0] == 10
        assert conn.execute("SELECT COUNT(*) FROM media_assets").fetchone()[0] == 1
    finally:
        conn.close()

    # Second run keeps a .pre-restore backup of the previous target database.
    result2 = subprocess.run(
        [sys.executable, str(script), str(archive), "--database", str(target_db), "--uploads", str(target_uploads), "--yes"],
        capture_output=True,
        text=True,
        cwd=str(backend_dir),
        timeout=120,
    )
    assert result2.returncode == 0
    pre = list(target_db.parent.glob("strawhat.db.pre-restore-*.bak"))
    assert len(pre) == 1
