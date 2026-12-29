from __future__ import annotations

import math

from flask import Blueprint, current_app, g, jsonify, request

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, j, new_id, pj, utcnow
from app.errors import ApiError, clean_list, clean_str, pagination_args
from app.media import MediaError, media_usage, process_upload, remove_media_files
from app.routes.admin_common import audit, json_body
from app.routes.auth import admin_required

admin_media_bp = Blueprint("admin_media", __name__)


@admin_media_bp.get("/media")
@admin_required
def list_media():
    db = get_db()
    page, limit = pagination_args(request.args, default_limit=24, max_limit=100)
    q = clean_str(request.args.get("q"), 120)
    media_type = clean_str(request.args.get("media_type"), 20)
    where = ["1=1"]
    params: list = []
    if q:
        like = f"%{q.replace('%', '').replace('_', '')}%"
        where.append("(title LIKE ? OR original_name LIKE ? OR alt_text LIKE ? OR tags LIKE ?)")
        params.extend([like] * 4)
    if media_type in ("image", "video"):
        where.append("media_type = ?")
        params.append(media_type)
    where_sql = " AND ".join(where)
    total = db.execute(f"SELECT COUNT(*) AS c FROM media_assets WHERE {where_sql}", params).fetchone()["c"]
    rows = fetch_all(
        db,
        f"SELECT * FROM media_assets WHERE {where_sql} ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
        params + [limit, (page - 1) * limit],
    )
    return jsonify(
        {
            "media": [S.serialize_media(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": limit,
            "pages": max(1, math.ceil(total / limit)),
        }
    )


@admin_media_bp.post("/media")
@admin_required
def upload_media():
    upload = request.files.get("file")
    if upload is None:
        raise ApiError("Choose a file to upload.", 422)
    title = clean_str(request.form.get("title"), 180)
    alt_text = clean_str(request.form.get("alt_text"), 400)
    tags_raw = request.form.get("tags", "").replace(",", "\n")
    tags = clean_list(tags_raw, max_items=20, max_len=40)
    try:
        processed, _ = process_upload(
            upload, current_app.config, thumbnail=request.files.get("thumbnail"), allow_video=True
        )
    except MediaError as exc:
        raise ApiError(str(exc), 422)
    db = get_db()
    mid = new_id()
    now = utcnow()
    original_name = clean_str(upload.filename, 240)
    if not title:
        title = original_name.rsplit(".", 1)[0][:180] or "Untitled media"
    db.execute(
        """INSERT INTO media_assets
           (id, filename, original_name, url, thumbnail_url, media_type, mime_type, size_bytes, width, height,
            title, alt_text, tags, uploaded_by, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            mid, processed["filename"], original_name, processed["url"], processed["thumbnail_url"],
            processed["media_type"], processed["mime_type"],
            (len(upload.read() or b"") if False else 0), processed["width"], processed["height"],
            title, alt_text or title, j(tags), g.admin_user["id"], now, now,
        ),
    )
    # Accurate stored size: read from disk.
    from pathlib import Path

    stored = Path(current_app.config["UPLOAD_DIR"]) / processed["filename"]
    size_bytes = stored.stat().st_size if stored.is_file() else 0
    db.execute("UPDATE media_assets SET size_bytes = ? WHERE id = ?", (size_bytes, mid))
    audit(
        db, "media.upload", entity_type="media_asset", entity_id=mid,
        summary=f"Uploaded {processed['media_type']} “{title}”",
        metadata={"media_type": processed["media_type"], "size_bytes": size_bytes},
    )
    db.commit()
    return jsonify({"media": S.serialize_media(fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (mid,)))}), 201


@admin_media_bp.get("/media/<media_id>")
@admin_required
def get_media(media_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,))
    if not row:
        raise ApiError("Media item not found.", 404)
    data = S.serialize_media(row)
    data["usage"] = media_usage(db, row)
    return jsonify({"media": data})


@admin_media_bp.get("/media/<media_id>/usage")
@admin_required
def get_media_usage(media_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,))
    if not row:
        raise ApiError("Media item not found.", 404)
    return jsonify({"usage": media_usage(db, row)})


@admin_media_bp.patch("/media/<media_id>")
@admin_required
def update_media(media_id: str):
    data = json_body()
    db = get_db()
    row = fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,))
    if not row:
        raise ApiError("Media item not found.", 404)
    title = clean_str(data.get("title", row["title"]), 180)
    alt_text = clean_str(data.get("alt_text", row["alt_text"]), 400)
    tags = clean_list(data.get("tags", pj(row.get("tags"), [])), max_items=20, max_len=40)
    if not title:
        raise ApiError("Media title is required.", 422)
    db.execute(
        "UPDATE media_assets SET title=?, alt_text=?, tags=?, updated_at=? WHERE id=?",
        (title, alt_text, j(tags), utcnow(), media_id),
    )
    audit(db, "media.update", entity_type="media_asset", entity_id=media_id, summary=f"Updated media details for “{title}”")
    db.commit()
    return jsonify({"media": S.serialize_media(fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,)))})


@admin_media_bp.post("/media/<media_id>/replace")
@admin_required
def replace_media(media_id: str):
    db = get_db()
    old = fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,))
    if not old:
        raise ApiError("Media item not found.", 404)
    upload = request.files.get("file")
    if upload is None:
        raise ApiError("Choose a replacement file.", 422)
    try:
        processed, _ = process_upload(
            upload, current_app.config, thumbnail=request.files.get("thumbnail"), allow_video=True
        )
    except MediaError as exc:
        raise ApiError(str(exc), 422)
    from pathlib import Path

    stored = Path(current_app.config["UPLOAD_DIR"]) / processed["filename"]
    new_row = {
        **old,
        **processed,
        "filename": processed["filename"],
        "original_name": clean_str(upload.filename, 240),
        "size_bytes": stored.stat().st_size if stored.is_file() else 0,
        "updated_at": utcnow(),
    }
    if processed["media_type"] != old["media_type"]:
        # A media item referenced as a cover cannot change type safely.
        usage = media_usage(db, old)
        if usage:
            remove_media_files(current_app.config, new_row)
            raise ApiError("This media item is in use. Create a new media item instead of changing its type.", 409)
    db.execute(
        """UPDATE media_assets SET filename=?, original_name=?, url=?, thumbnail_url=?, media_type=?, mime_type=?,
           size_bytes=?, width=?, height=?, updated_at=? WHERE id=?""",
        (
            new_row["filename"], new_row["original_name"], new_row["url"], new_row["thumbnail_url"],
            new_row["media_type"], new_row["mime_type"], new_row["size_bytes"], new_row["width"],
            new_row["height"], new_row["updated_at"], media_id,
        ),
    )
    audit(db, "media.replace", entity_type="media_asset", entity_id=media_id, summary=f"Replaced media file for “{old['title']}”")
    db.commit()
    remove_media_files(current_app.config, old)
    return jsonify({"media": S.serialize_media(fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,)))})


@admin_media_bp.delete("/media/<media_id>")
@admin_required
def delete_media(media_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,))
    if not row:
        raise ApiError("Media item not found.", 404)
    usage = media_usage(db, row)
    if usage:
        labels = "; ".join(item["label"] for item in usage)
        raise ApiError(f"This media item is still in use and was not deleted. {labels} Remove those references first.", 409)
    db.execute("DELETE FROM media_assets WHERE id = ?", (media_id,))
    audit(db, "media.delete", entity_type="media_asset", entity_id=media_id, summary=f"Deleted media “{row['title']}”")
    db.commit()
    remove_media_files(current_app.config, row)
    return jsonify({"message": "Media item deleted."})
