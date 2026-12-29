from __future__ import annotations

import io
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

ALLOWED_IMAGE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_VIDEO = {
    "video/mp4": ".mp4",
    "video/webm": ".webm",
}
IMAGE_MAX_DIMENSION = 2400
THUMB_MAX_DIMENSION = 720
Image.MAX_IMAGE_PIXELS = 40_000_000


class MediaError(ValueError):
    pass


def _file_size(storage: FileStorage) -> int:
    stream = storage.stream
    pos = stream.tell()
    stream.seek(0, 2)
    size = stream.tell()
    stream.seek(pos)
    return size


def _process_image(data: bytes, upload_dir: Path, name_seed: str) -> dict[str, Any]:
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)
            if img.width < 1 or img.height < 1:
                raise MediaError("Image has invalid dimensions.")
            has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
            base = img.convert("RGBA" if has_alpha else "RGB")
            if max(base.size) > IMAGE_MAX_DIMENSION:
                base.thumbnail((IMAGE_MAX_DIMENSION, IMAGE_MAX_DIMENSION), Image.Resampling.LANCZOS)
            width, height = base.size
            main_name = f"{name_seed}.webp"
            thumb_name = f"{name_seed}-thumb.webp"
            base.save(upload_dir / main_name, "WEBP", quality=88, method=4)
            thumb = base.copy()
            thumb.thumbnail((THUMB_MAX_DIMENSION, THUMB_MAX_DIMENSION), Image.Resampling.LANCZOS)
            thumb.save(upload_dir / "thumbs" / thumb_name, "WEBP", quality=78, method=4)
            return {
                "filename": main_name,
                "url": f"/uploads/{main_name}",
                "thumbnail_url": f"/uploads/thumbs/{thumb_name}",
                "media_type": "image",
                "mime_type": "image/webp",
                "width": width,
                "height": height,
                "duration_seconds": None,
            }
    except MediaError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise MediaError("The uploaded image could not be read or is not a supported format.") from exc


def _process_video(
    data: bytes,
    upload_dir: Path,
    name_seed: str,
    ext: str,
    mime: str,
    thumbnail: FileStorage | None,
    thumbnail_dir: Path,
) -> dict[str, Any]:
    if ext == ".mp4":
        if b"ftyp" not in data[:64]:
            raise MediaError("The uploaded file does not look like a valid MP4 video.")
    elif ext == ".webm":
        if not data.startswith(b"\x1a\x45\xdf\xa3"):
            raise MediaError("The uploaded file does not look like a valid WebM video.")
    main_name = f"{name_seed}{ext}"
    target = upload_dir / main_name
    target.write_bytes(data)
    thumbnail_url = ""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        frame_name = f"{name_seed}-poster.jpg"
        try:
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-ss", "00:00:01", "-i", str(target),
                 "-frames:v", "1", "-vf", "scale=960:-2", str(upload_dir / "thumbs" / frame_name)],
                check=True, timeout=25, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            thumbnail_url = f"/uploads/thumbs/{frame_name}"
        except Exception:
            thumbnail_url = ""
    if not thumbnail_url and thumbnail is not None and thumbnail.filename:
        thumb_bytes = thumbnail.read()
        if len(thumb_bytes) > 8 * 1024 * 1024:
            target.unlink(missing_ok=True)
            raise MediaError("Thumbnail image is too large.")
        try:
            processed = _process_image(thumb_bytes, thumbnail_dir, f"{name_seed}-thumb")
            thumbnail_url = processed["thumbnail_url"]
        except MediaError:
            target.unlink(missing_ok=True)
            raise
    return {
        "filename": main_name,
        "url": f"/uploads/{main_name}",
        "thumbnail_url": thumbnail_url,
        "media_type": "video",
        "mime_type": mime,
        "width": None,
        "height": None,
        "duration_seconds": None,
    }


def process_upload(
    storage: FileStorage,
    config: dict[str, Any],
    *,
    thumbnail: FileStorage | None = None,
    allow_video: bool = True,
) -> tuple[dict[str, Any], bytes]:
    if storage is None or not storage.filename:
        raise MediaError("Choose a file to upload.")
    mime = (storage.mimetype or "").lower().split(";")[0].strip()
    ext = Path(storage.filename).suffix.lower()
    data = storage.read()
    if not data:
        raise MediaError("The uploaded file is empty.")

    upload_dir: Path = Path(config["UPLOAD_DIR"])
    (upload_dir / "thumbs").mkdir(parents=True, exist_ok=True)
    name_seed = f"{uuid.uuid4().hex}"

    if mime in ALLOWED_IMAGE or ext in (".jpg", ".jpeg", ".png", ".webp"):
        if mime and mime not in ALLOWED_IMAGE and mime != "application/octet-stream":
            raise MediaError("Unsupported image type. Use JPG, PNG or WebP.")
        if len(data) > int(config["MAX_IMAGE_MB"]) * 1024 * 1024:
            raise MediaError(f"Image exceeds the {config['MAX_IMAGE_MB']} MB limit.")
        return _process_image(data, upload_dir, name_seed), data

    if allow_video and (mime in ALLOWED_VIDEO or ext in (".mp4", ".webm")):
        if not mime or mime == "application/octet-stream":
            mime = "video/mp4" if ext == ".mp4" else "video/webm"
        if mime not in ALLOWED_VIDEO:
            raise MediaError("Unsupported video type. Use MP4 or WebM.")
        if len(data) > int(config["MAX_VIDEO_MB"]) * 1024 * 1024:
            raise MediaError(f"Video exceeds the {config['MAX_VIDEO_MB']} MB limit.")
        real_ext = ALLOWED_VIDEO[mime]
        result = _process_video(data, upload_dir, name_seed, real_ext, mime, thumbnail, upload_dir)
        return result, data

    raise MediaError("Unsupported file type. Upload JPG, PNG, WebP, MP4 or WebM.")


def remove_media_files(config: dict[str, Any], row: dict[str, Any]) -> None:
    upload_dir = Path(config["UPLOAD_DIR"])
    for url_key in ("url", "thumbnail_url"):
        url = row.get(url_key) or ""
        if not url.startswith("/uploads/"):
            continue
        rel = url.removeprefix("/uploads/").lstrip("/")
        target = (upload_dir / rel).resolve()
        if target.is_relative_to(upload_dir.resolve()) and target.is_file():
            try:
                target.unlink()
            except OSError:
                pass


def media_usage(db, media: dict[str, Any]) -> list[dict[str, str]]:
    usage: list[dict[str, str]] = []
    if db.execute("SELECT 1 FROM projects WHERE cover_media_id = ? LIMIT 1", (media["id"],)).fetchone():
        usage.append({"where": "project", "label": "Used as a project cover image."})
    if db.execute("SELECT 1 FROM project_gallery WHERE media_id = ? LIMIT 1", (media["id"],)).fetchone():
        usage.append({"where": "project_gallery", "label": "Included in a project gallery."})
    if db.execute("SELECT 1 FROM site_settings WHERE logo_media_id = ? LIMIT 1", (media["id"],)).fetchone():
        usage.append({"where": "site_settings", "label": "Used as the website logo."})
    url = media.get("url") or ""
    if url:
        like = f"%{url}%"
        checks = [
            ("site_settings", "Site identity", "SELECT 1 FROM site_settings WHERE logo_url LIKE ? OR og_image_url LIKE ? LIMIT 1", (like, like)),
            ("service_categories", "Service category image", "SELECT 1 FROM service_categories WHERE image_url LIKE ? LIMIT 1", (like,)),
            ("services", "Service image", "SELECT 1 FROM services WHERE image_url LIKE ? LIMIT 1", (like,)),
            ("combo_packages", "Package image", "SELECT 1 FROM combo_packages WHERE image_url LIKE ? LIMIT 1", (like,)),
            ("project_categories", "Project category image", "SELECT 1 FROM project_categories WHERE image_url LIKE ? LIMIT 1", (like,)),
            ("testimonials", "Testimonial avatar", "SELECT 1 FROM testimonials WHERE avatar_url LIKE ? LIMIT 1", (like,)),
            ("social_platforms", "Platform icon", "SELECT 1 FROM social_platforms WHERE icon LIKE ? LIMIT 1", (like,)),
        ]
        for key, label, sql, params in checks:
            if db.execute(sql, params).fetchone():
                usage.append({"where": key, "label": label})
    return usage
