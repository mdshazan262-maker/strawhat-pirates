from __future__ import annotations

import math

from flask import Blueprint, g, jsonify, request

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, j, new_id, pj, utcnow
from app.errors import (
    ApiError,
    clean_bool,
    clean_list,
    clean_multiline,
    clean_str,
    pagination_args,
    valid_email,
    valid_url,
)
from app.revisions import record_revision, restore_revision, snapshot_entity
from app.routes.admin_common import admin_summary, audit, json_body
from app.routes.auth import admin_required
from app.security import hash_password

admin_core_bp = Blueprint("admin_core", __name__)


def _count(db, sql: str, params: tuple = ()) -> int:
    row = db.execute(sql, params).fetchone()
    return int(row["c"] if row else 0)


@admin_core_bp.get("/overview")
@admin_required
def overview():
    db = get_db()
    published = _count(db, "SELECT COUNT(*) AS c FROM projects WHERE publication_state = 'published'")
    drafts = _count(db, "SELECT COUNT(*) AS c FROM projects WHERE publication_state = 'draft'")
    unpublished = _count(db, "SELECT COUNT(*) AS c FROM projects WHERE publication_state = 'unpublished'")
    archived = _count(db, "SELECT COUNT(*) AS c FROM projects WHERE publication_state = 'archived'")
    project_categories = _count(db, "SELECT COUNT(*) AS c FROM project_categories WHERE is_archived = 0")
    active_services = _count(db, "SELECT COUNT(*) AS c FROM services WHERE is_published = 1 AND is_archived = 0")
    service_categories = _count(db, "SELECT COUNT(*) AS c FROM service_categories WHERE is_archived = 0")
    active_packages = _count(db, "SELECT COUNT(*) AS c FROM combo_packages WHERE is_published = 1 AND is_archived = 0")
    pending = _count(db, "SELECT COUNT(*) AS c FROM contact_inquiries WHERE status = 'new'")
    total_inquiries = _count(db, "SELECT COUNT(*) AS c FROM contact_inquiries")
    connected_platforms = _count(
        db,
        "SELECT COUNT(*) AS c FROM social_platforms WHERE is_approved = 1 AND is_public = 1 AND connection_status IN ('manual', 'connected')",
    )
    technologies = _count(db, "SELECT COUNT(*) AS c FROM technologies")
    media_count = _count(db, "SELECT COUNT(*) AS c FROM media_assets")
    backup = fetch_one(db, "SELECT * FROM backups WHERE status = 'verified' ORDER BY created_at DESC LIMIT 1")

    recent_inquiries = fetch_all(
        db, "SELECT * FROM contact_inquiries ORDER BY created_at DESC, rowid DESC LIMIT 5"
    )
    recent_activity = fetch_all(db, "SELECT * FROM activity_logs ORDER BY created_at DESC, rowid DESC LIMIT 8")
    recent_revisions = fetch_all(db, "SELECT * FROM content_revisions ORDER BY created_at DESC, rowid DESC LIMIT 5")
    recent_projects = fetch_all(
        db, "SELECT * FROM projects ORDER BY updated_at DESC, rowid DESC LIMIT 5"
    )
    return jsonify(
        {
            "counts": {
                "published_projects": published,
                "draft_projects": drafts,
                "unpublished_projects": unpublished,
                "archived_projects": archived,
                "project_categories": project_categories,
                "active_services": active_services,
                "service_categories": service_categories,
                "active_packages": active_packages,
                "pending_inquiries": pending,
                "total_inquiries": total_inquiries,
                "connected_platforms": connected_platforms,
                "technologies": technologies,
                "media_assets": media_count,
            },
            "latest_backup": S.serialize_backup(backup) if backup else None,
            "recent_inquiries": [S.serialize_inquiry(r) for r in recent_inquiries],
            "recent_activity": [
                {
                    **r,
                    "metadata": pj(r.get("metadata"), {}),
                }
                for r in recent_activity
            ],
            "recent_revisions": [S.serialize_revision(r, include_data=False) for r in recent_revisions],
            "recent_projects": [S.serialize_project_summary(db, p) for p in recent_projects],
        }
    )


@admin_core_bp.get("/site")
@admin_required
def get_admin_site():
    row = fetch_one(get_db(), "SELECT * FROM site_settings WHERE id = 1")
    return jsonify({"settings": S.serialize_settings(row)})


@admin_core_bp.put("/site")
@admin_required
def update_site():
    data = json_body()
    db = get_db()
    row = fetch_one(db, "SELECT * FROM site_settings WHERE id = 1")
    if not row:
        raise ApiError("Website settings are missing.", 500)
    errors: list[dict[str, str]] = []

    def text(field: str, label: str, min_len: int, max_len: int) -> str:
        value = clean_multiline(data.get(field), max_len) if field in ("welcome_statement", "meta_description", "footer_text", "contact_notes") else clean_str(data.get(field), max_len)
        if len(value) < min_len:
            errors.append({"field": field, "message": f"{label} must be at least {min_len} characters."})
        return value

    values = {
        "team_name": text("team_name", "Team name", 2, 100),
        "tagline": text("tagline", "Tagline", 2, 140),
        "welcome_kicker": text("welcome_kicker", "Welcome kicker", 2, 120),
        "welcome_headline": text("welcome_headline", "Welcome headline", 2, 220),
        "welcome_statement": text("welcome_statement", "Welcome statement", 20, 1200),
        "primary_cta_label": text("primary_cta_label", "Primary button label", 2, 60),
        "meta_title": text("meta_title", "Meta title", 5, 190),
        "meta_description": text("meta_description", "Meta description", 20, 340),
        "footer_text": text("footer_text", "Footer text", 2, 600),
    }
    logo_url = valid_url(data.get("logo_url", row.get("logo_url") or ""), allow_relative=True)
    if logo_url is None:
        errors.append({"field": "logo_url", "message": "Logo URL must be a valid http(s) or /uploads/ path."})
    og_image_url = valid_url(data.get("og_image_url", row.get("og_image_url") or ""), allow_relative=True)
    if og_image_url is None:
        errors.append({"field": "og_image_url", "message": "Open Graph image URL must be valid."})
    contact_email = clean_str(data.get("contact_email", ""), 254).lower()
    if contact_email and not valid_email(contact_email):
        errors.append({"field": "contact_email", "message": "Enter a valid contact email address or leave it blank."})
    contact_phone = clean_str(data.get("contact_phone", ""), 60)
    contact_notes = clean_str(data.get("contact_notes", ""), 1200)

    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)

    before = snapshot_entity(db, "site_settings", "1")
    now = utcnow()
    db.execute(
        """
        UPDATE site_settings SET team_name=?, tagline=?, welcome_kicker=?, welcome_headline=?,
            welcome_statement=?, primary_cta_label=?, logo_url=?, meta_title=?, meta_description=?,
            og_image_url=?, footer_text=?, contact_email=?, contact_phone=?, contact_notes=?,
            contact_form_enabled=?, updated_by=?, updated_at=? WHERE id=1
        """,
        (
            values["team_name"], values["tagline"], values["welcome_kicker"], values["welcome_headline"],
            values["welcome_statement"], values["primary_cta_label"], logo_url or "",
            values["meta_title"], values["meta_description"], og_image_url or "",
            values["footer_text"], contact_email, contact_phone, contact_notes,
            1 if clean_bool(data.get("contact_form_enabled"), bool(row["contact_form_enabled"])) else 0,
            g.admin_user["id"], now,
        ),
    )
    after = snapshot_entity(db, "site_settings", "1")
    record_revision(
        db, entity_type="site_settings", entity_id="1", change_type="update",
        previous=before, current=after, user=g.admin_user, summary="Updated website identity and settings",
        label=values["team_name"],
    )
    audit(db, "site.update", entity_type="site_settings", entity_id="1", summary="Updated website identity and settings")
    db.commit()
    return jsonify({"settings": S.serialize_settings(fetch_one(db, "SELECT * FROM site_settings WHERE id = 1"))})


@admin_core_bp.get("/team")
@admin_required
def get_admin_team():
    row = fetch_one(get_db(), "SELECT * FROM team_content WHERE id = 1")
    return jsonify({"team": S.serialize_team(row)})


@admin_core_bp.put("/team")
@admin_required
def update_team():
    data = json_body()
    db = get_db()
    errors: list[dict[str, str]] = []
    who_title = clean_str(data.get("who_title"), 180)
    who_body = clean_multiline(data.get("who_body"), 8000)
    mission_title = clean_str(data.get("mission_title"), 180)
    mission_body = clean_multiline(data.get("mission_body"), 8000)
    how = clean_list(data.get("how_we_work"), max_items=20, max_len=300)
    approach = clean_list(data.get("approach"), max_items=20, max_len=200)
    expectations = clean_list(data.get("expectations"), max_items=20, max_len=300)
    if len(who_title) < 3:
        errors.append({"field": "who_title", "message": "Who We Are title is required."})
    if len(who_body) < 30:
        errors.append({"field": "who_body", "message": "Who We Are content must be at least 30 characters."})
    if len(mission_title) < 3:
        errors.append({"field": "mission_title", "message": "Mission title is required."})
    if len(mission_body) < 30:
        errors.append({"field": "mission_body", "message": "Mission content must be at least 30 characters."})
    if not how:
        errors.append({"field": "how_we_work", "message": "Add at least one point describing how you work."})
    if not approach:
        errors.append({"field": "approach", "message": "Add at least one approach step."})
    if not expectations:
        errors.append({"field": "expectations", "message": "Add at least one client expectation."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)

    before = snapshot_entity(db, "team_content", "1")
    db.execute(
        """
        UPDATE team_content SET who_title=?, who_body=?, mission_title=?, mission_body=?,
            how_we_work=?, approach=?, expectations=?, updated_by=?, updated_at=? WHERE id=1
        """,
        (who_title, who_body, mission_title, mission_body, j(how), j(approach), j(expectations), g.admin_user["id"], utcnow()),
    )
    after = snapshot_entity(db, "team_content", "1")
    record_revision(
        db, entity_type="team_content", entity_id="1", change_type="update",
        previous=before, current=after, user=g.admin_user, summary="Updated About Our Team content",
        label="About Our Team",
    )
    audit(db, "team.update", entity_type="team_content", entity_id="1", summary="Updated About Our Team content")
    db.commit()
    return jsonify({"team": S.serialize_team(fetch_one(db, "SELECT * FROM team_content WHERE id = 1"))})


@admin_core_bp.get("/users")
@admin_required
def list_admins():
    rows = fetch_all(get_db(), "SELECT * FROM admin_users ORDER BY created_at, email")
    return jsonify({"users": [admin_summary(u) for u in rows]})


@admin_core_bp.post("/users")
@admin_required
def create_admin():
    data = json_body()
    db = get_db()
    full_name = clean_str(data.get("full_name"), 120)
    email = valid_email(data.get("email"))
    password = str(data.get("password") or "")
    errors: list[dict[str, str]] = []
    if len(full_name) < 2:
        errors.append({"field": "full_name", "message": "Full name is required."})
    if not email:
        errors.append({"field": "email", "message": "Enter a valid email address."})
    if len(password) < 10:
        errors.append({"field": "password", "message": "Password must be at least 10 characters."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    if fetch_one(db, "SELECT id FROM admin_users WHERE email = ?", (email,)):
        raise ApiError("An administrator with this email already exists.", 409)
    uid = new_id()
    now = utcnow()
    db.execute(
        """INSERT INTO admin_users (id, email, full_name, password_hash, role, is_active, created_at, updated_at)
           VALUES (?, ?, ?, ?, 'admin', 1, ?, ?)""",
        (uid, email, full_name, hash_password(password), now, now),
    )
    audit(db, "admin.create", entity_type="admin_user", entity_id=uid, summary=f"Added administrator {email}")
    db.commit()
    return jsonify({"user": admin_summary(fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (uid,)))}), 201


@admin_core_bp.patch("/users/<user_id>")
@admin_required
def update_admin(user_id: str):
    data = json_body()
    db = get_db()
    user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (user_id,))
    if not user:
        raise ApiError("Administrator not found.", 404)
    full_name = clean_str(data.get("full_name", user["full_name"]), 120)
    email = valid_email(data.get("email", user["email"]))
    is_active = clean_bool(data.get("is_active"), bool(user["is_active"]))
    password = data.get("password")
    errors: list[dict[str, str]] = []
    if len(full_name) < 2:
        errors.append({"field": "full_name", "message": "Full name is required."})
    if not email:
        errors.append({"field": "email", "message": "Enter a valid email address."})
    if password is not None and str(password) != "" and len(str(password)) < 10:
        errors.append({"field": "password", "message": "Password must be at least 10 characters when provided."})
    if user_id == g.admin_user["id"] and not is_active:
        errors.append({"field": "is_active", "message": "You cannot deactivate your own account."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    if fetch_one(db, "SELECT id FROM admin_users WHERE email = ? AND id != ?", (email, user_id)):
        raise ApiError("An administrator with this email already exists.", 409)
    if not is_active and user["is_active"]:
        active_others = _count(db, "SELECT COUNT(*) AS c FROM admin_users WHERE is_active = 1 AND id != ?", (user_id,))
        if active_others < 1:
            raise ApiError("At least one active administrator must remain.", 409)
    db.execute(
        "UPDATE admin_users SET full_name=?, email=?, is_active=?, updated_at=? WHERE id=?",
        (full_name, email, 1 if is_active else 0, utcnow(), user_id),
    )
    if password is not None and str(password) != "":
        db.execute(
            "UPDATE admin_users SET password_hash=?, password_set=1 WHERE id=?",
            (hash_password(str(password)), user_id),
        )
        db.execute(
            "UPDATE admin_sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL AND id != ?",
            (utcnow(), user_id, g.admin_session["id"] if user_id == g.admin_user["id"] else ""),
        )
    if not is_active:
        db.execute(
            "UPDATE admin_sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL",
            (utcnow(), user_id),
        )
    audit(db, "admin.update", entity_type="admin_user", entity_id=user_id, summary=f"Updated administrator {email}")
    db.commit()
    return jsonify({"user": admin_summary(fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (user_id,)))})


# ---------------------------------------------------------------- Inquiries


@admin_core_bp.get("/inquiries")
@admin_required
def list_inquiries():
    db = get_db()
    page, limit = pagination_args(request.args, default_limit=20, max_limit=100)
    q = clean_str(request.args.get("q"), 120)
    status = clean_str(request.args.get("status"), 30)
    where = ["1=1"]
    params: list = []
    if status and status in ("new", "reviewing", "responded", "archived", "spam"):
        where.append("status = ?")
        params.append(status)
    if q:
        like = f"%{q.replace('%', '').replace('_', '')}%"
        where.append("(name LIKE ? OR email LIKE ? OR company LIKE ? OR service_interest LIKE ? OR project_description LIKE ?)")
        params.extend([like] * 5)
    where_sql = " AND ".join(where)
    total = _count(db, f"SELECT COUNT(*) AS c FROM contact_inquiries WHERE {where_sql}", tuple(params))
    rows = fetch_all(
        db,
        f"SELECT * FROM contact_inquiries WHERE {where_sql} ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
        params + [limit, (page - 1) * limit],
    )
    counts_rows = fetch_all(db, "SELECT status, COUNT(*) AS c FROM contact_inquiries GROUP BY status")
    counts = {r["status"]: r["c"] for r in counts_rows}
    return jsonify(
        {
            "inquiries": [S.serialize_inquiry(r) for r in rows],
            "total": total,
            "page": page,
            "page_size": limit,
            "pages": max(1, math.ceil(total / limit)),
            "counts": counts,
        }
    )


@admin_core_bp.get("/inquiries/<inquiry_id>")
@admin_required
def get_inquiry(inquiry_id: str):
    row = fetch_one(get_db(), "SELECT * FROM contact_inquiries WHERE id = ?", (inquiry_id,))
    if not row:
        raise ApiError("Inquiry not found.", 404)
    return jsonify({"inquiry": S.serialize_inquiry(row)})


@admin_core_bp.patch("/inquiries/<inquiry_id>")
@admin_required
def update_inquiry(inquiry_id: str):
    data = json_body()
    db = get_db()
    row = fetch_one(db, "SELECT * FROM contact_inquiries WHERE id = ?", (inquiry_id,))
    if not row:
        raise ApiError("Inquiry not found.", 404)
    status = clean_str(data.get("status", row["status"]), 30)
    if status not in ("new", "reviewing", "responded", "archived", "spam"):
        raise ApiError("Invalid inquiry status.", 422)
    notes = clean_multiline(data.get("admin_notes", row.get("admin_notes") or ""), 6000)
    db.execute("UPDATE contact_inquiries SET status = ?, admin_notes = ?, updated_at = ? WHERE id = ?", (status, notes, utcnow(), inquiry_id))
    audit(db, "inquiry.update", entity_type="contact_inquiry", entity_id=inquiry_id, summary=f"Marked inquiry from {row['name']} as {status}")
    db.commit()
    return jsonify({"inquiry": S.serialize_inquiry(fetch_one(db, "SELECT * FROM contact_inquiries WHERE id = ?", (inquiry_id,)))})


@admin_core_bp.delete("/inquiries/<inquiry_id>")
@admin_required
def delete_inquiry(inquiry_id: str):
    if request.args.get("confirm") != "true":
        raise ApiError("Confirm deletion with ?confirm=true.", 400)
    db = get_db()
    row = fetch_one(db, "SELECT * FROM contact_inquiries WHERE id = ?", (inquiry_id,))
    if not row:
        raise ApiError("Inquiry not found.", 404)
    db.execute("DELETE FROM contact_inquiries WHERE id = ?", (inquiry_id,))
    audit(db, "inquiry.delete", entity_type="contact_inquiry", entity_id=inquiry_id, summary=f"Deleted inquiry from {row['name']}")
    db.commit()
    return jsonify({"message": "Inquiry deleted."})


# ---------------------------------------------------------------- Revisions


@admin_core_bp.get("/revisions")
@admin_required
def list_revisions():
    db = get_db()
    page, limit = pagination_args(request.args, default_limit=25, max_limit=100)
    entity_type = clean_str(request.args.get("entity_type"), 60)
    entity_id = clean_str(request.args.get("entity_id"), 80)
    q = clean_str(request.args.get("q"), 120)
    where = ["1=1"]
    params: list = []
    if entity_type:
        where.append("entity_type = ?")
        params.append(entity_type)
    if entity_id:
        where.append("entity_id = ?")
        params.append(entity_id)
    if q:
        where.append("(entity_label LIKE ? OR summary LIKE ? OR changed_by_name LIKE ?)")
        params.extend([f"%{q}%"] * 3)
    where_sql = " AND ".join(where)
    total = _count(db, f"SELECT COUNT(*) AS c FROM content_revisions WHERE {where_sql}", tuple(params))
    rows = fetch_all(
        db,
        f"SELECT * FROM content_revisions WHERE {where_sql} ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
        params + [limit, (page - 1) * limit],
    )
    return jsonify(
        {
            "revisions": [S.serialize_revision(r, include_data=False) for r in rows],
            "total": total,
            "page": page,
            "page_size": limit,
            "pages": max(1, math.ceil(total / limit)),
        }
    )


@admin_core_bp.get("/revisions/<revision_id>")
@admin_required
def get_revision(revision_id: str):
    row = fetch_one(get_db(), "SELECT * FROM content_revisions WHERE id = ?", (revision_id,))
    if not row:
        raise ApiError("Revision not found.", 404)
    return jsonify({"revision": S.serialize_revision(row, include_data=True)})


@admin_core_bp.post("/revisions/<revision_id>/restore")
@admin_required
def restore_revision_route(revision_id: str):
    data = request.get_json(silent=True) or {}
    version = clean_str(data.get("version"), 20) or ("previous" if True else "current")
    if version not in ("previous", "current"):
        raise ApiError("Version must be 'previous' or 'current'.", 422)
    db = get_db()
    row = fetch_one(db, "SELECT * FROM content_revisions WHERE id = ?", (revision_id,))
    if not row:
        raise ApiError("Revision not found.", 404)
    try:
        restored = restore_revision(db, row, g.admin_user, version=version)
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise ApiError(str(exc), 409)
    return jsonify({"message": "Revision restored. A new history entry has been recorded.", "restored": restored})


# ---------------------------------------------------------------- Activity log


@admin_core_bp.get("/activity")
@admin_required
def list_activity():
    db = get_db()
    page, limit = pagination_args(request.args, default_limit=30, max_limit=100)
    q = clean_str(request.args.get("q"), 120)
    where = ["1=1"]
    params: list = []
    if q:
        where.append("(summary LIKE ? OR user_email LIKE ? OR action LIKE ? OR entity_type LIKE ?)")
        params.extend([f"%{q}%"] * 4)
    where_sql = " AND ".join(where)
    total = _count(db, f"SELECT COUNT(*) AS c FROM activity_logs WHERE {where_sql}", tuple(params))
    rows = fetch_all(
        db,
        f"SELECT * FROM activity_logs WHERE {where_sql} ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
        params + [limit, (page - 1) * limit],
    )
    items = []
    for r in rows:
        item = dict(r)
        item["metadata"] = pj(item.get("metadata"), {})
        items.append(item)
    return jsonify(
        {
            "activity": items,
            "total": total,
            "page": page,
            "page_size": limit,
            "pages": max(1, math.ceil(total / limit)),
        }
    )
