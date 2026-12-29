from __future__ import annotations

import sqlite3
from typing import Any

from app import serializers as S
from app.db import fetch_one, j, new_id, pj, utcnow

SINGLETON_TYPES = {"site_settings": 1, "team_content": 1}


def _user_values(user: dict[str, Any] | None) -> tuple[str | None, str]:
    if not user:
        return None, "System"
    return user.get("id"), user.get("full_name") or user.get("email") or "Admin"


def entity_label(db: sqlite3.Connection, entity_type: str, entity_id: str) -> str:
    table_map = {
        "service_category": ("service_categories", "name"),
        "service": ("services", "name"),
        "combo_package": ("combo_packages", "title"),
        "technology": ("technologies", "name"),
        "project_category": ("project_categories", "name"),
        "project": ("projects", "title"),
        "testimonial": ("testimonials", "client_name"),
        "social_platform": ("social_platforms", "display_name"),
    }
    if entity_type == "site_settings":
        row = fetch_one(db, "SELECT team_name FROM site_settings WHERE id = 1")
        return row["team_name"] if row else "Website Identity"
    if entity_type == "team_content":
        return "About Our Team"
    if entity_type in table_map:
        table, field = table_map[entity_type]
        row = fetch_one(db, f"SELECT {field} AS label FROM {table} WHERE id = ?", (entity_id,))
        if row and row.get("label"):
            return str(row["label"])
    return entity_id


def snapshot_entity(db: sqlite3.Connection, entity_type: str, entity_id: str) -> dict[str, Any] | None:
    if entity_type == "site_settings":
        row = fetch_one(db, "SELECT * FROM site_settings WHERE id = 1")
        return S.serialize_settings(row) if row else None
    if entity_type == "team_content":
        row = fetch_one(db, "SELECT * FROM team_content WHERE id = 1")
        return S.serialize_team(row) if row else None
    if entity_type == "service_category":
        row = fetch_one(db, "SELECT * FROM service_categories WHERE id = ?", (entity_id,))
        return S.serialize_service_category(db, row, include_services=False, public_only=False) if row else None
    if entity_type == "service":
        row = fetch_one(db, "SELECT * FROM services WHERE id = ?", (entity_id,))
        return S.serialize_service(db, row, include_category=False, public_only=False) if row else None
    if entity_type == "combo_package":
        row = fetch_one(db, "SELECT * FROM combo_packages WHERE id = ?", (entity_id,))
        return S.serialize_package(db, row, include_unpublished_services=True) if row else None
    if entity_type == "technology":
        row = fetch_one(db, "SELECT * FROM technologies WHERE id = ?", (entity_id,))
        return S.serialize_technology(row) if row else None
    if entity_type == "project_category":
        row = fetch_one(db, "SELECT * FROM project_categories WHERE id = ?", (entity_id,))
        return S.serialize_project_category(db, row) if row else None
    if entity_type == "project":
        row = fetch_one(db, "SELECT * FROM projects WHERE id = ?", (entity_id,))
        return S.serialize_project_detail(db, row, public_only=False) if row else None
    if entity_type == "testimonial":
        row = fetch_one(db, "SELECT * FROM testimonials WHERE id = ?", (entity_id,))
        return S.serialize_testimonial(db, row) if row else None
    if entity_type == "social_platform":
        row = fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (entity_id,))
        return S.serialize_platform(row) if row else None
    raise ValueError(f"Unsupported entity type: {entity_type}")


def record_revision(
    db: sqlite3.Connection,
    *,
    entity_type: str,
    entity_id: str,
    change_type: str,
    previous: dict[str, Any] | None,
    current: dict[str, Any] | None,
    user: dict[str, Any] | None,
    summary: str = "",
    label: str | None = None,
) -> str:
    user_id, user_name = _user_values(user)
    rev_id = new_id()
    db.execute(
        """
        INSERT INTO content_revisions
            (id, entity_type, entity_id, entity_label, changed_by, changed_by_name, change_type,
             previous_data, current_data, summary, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rev_id, entity_type, entity_id, label or entity_label(db, entity_type, entity_id),
            user_id, user_name, change_type,
            j(previous) if previous is not None else None,
            j(current) if current is not None else None,
            summary, utcnow(),
        ),
    )
    return rev_id


def log_activity(
    db: sqlite3.Connection,
    *,
    user: dict[str, Any] | None,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    summary: str = "",
    metadata: dict[str, Any] | None = None,
    ip_address: str = "",
) -> None:
    user_id, user_name = _user_values(user)
    db.execute(
        """
        INSERT INTO activity_logs
            (id, user_id, user_email, action, entity_type, entity_id, summary, metadata, ip_address, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id(), user_id, user_name if user else "", action, entity_type, entity_id,
            summary, j(metadata or {}), ip_address[:64], utcnow(),
        ),
    )


def _replace_relation(db: sqlite3.Connection, table: str, child_col: str, parent_col: str, parent_id: str, values) -> None:
    db.execute(f"DELETE FROM {table} WHERE {parent_col} = ?", (parent_id,))
    for value in values:
        db.execute(f"INSERT OR IGNORE INTO {table} ({parent_col}, {child_col}) VALUES (?, ?)", (parent_id, value))


def restore_snapshot(db: sqlite3.Connection, entity_type: str, data: dict[str, Any], user: dict[str, Any] | None) -> None:
    """Restore an entity from a saved snapshot. Raises ValueError on invalid references."""
    now = utcnow()
    try:
        if entity_type == "site_settings":
            db.execute(
                """
                UPDATE site_settings SET
                    team_name = ?, tagline = ?, welcome_kicker = ?, welcome_headline = ?,
                    welcome_statement = ?, primary_cta_label = ?, logo_url = ?, meta_title = ?,
                    meta_description = ?, og_image_url = ?, footer_text = ?, contact_email = ?,
                    contact_phone = ?, contact_notes = ?, contact_form_enabled = ?, updated_by = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    data["team_name"], data["tagline"], data["welcome_kicker"], data["welcome_headline"],
                    data["welcome_statement"], data["primary_cta_label"], data.get("logo_url", ""),
                    data["meta_title"], data["meta_description"], data.get("og_image_url", ""),
                    data["footer_text"], data.get("contact_email", ""), data.get("contact_phone", ""),
                    data.get("contact_notes", ""), 1 if data.get("contact_form_enabled", True) else 0,
                    _user_values(user)[0], now,
                ),
            )
        elif entity_type == "team_content":
            db.execute(
                """
                UPDATE team_content SET who_title = ?, who_body = ?, mission_title = ?, mission_body = ?,
                    how_we_work = ?, approach = ?, expectations = ?, updated_by = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    data["who_title"], data["who_body"], data["mission_title"], data["mission_body"],
                    j(data.get("how_we_work", [])), j(data.get("approach", [])), j(data.get("expectations", [])),
                    _user_values(user)[0], now,
                ),
            )
        elif entity_type == "service_category":
            existing = fetch_one(db, "SELECT id FROM service_categories WHERE id = ?", (data["id"],))
            if existing:
                db.execute(
                    """UPDATE service_categories SET name=?, slug=?, short_description=?, description=?, icon=?, accent=?,
                       image_url=?, sort_order=?, is_published=?, is_archived=?, updated_at=? WHERE id=?""",
                    (data["name"], data["slug"], data.get("short_description", ""), data.get("description", ""),
                     data.get("icon", "layers"), data.get("accent", "violet"), data.get("image_url", ""),
                     data.get("sort_order", 0), 1 if data.get("is_published", True) else 0,
                     1 if data.get("is_archived", False) else 0, now, data["id"]),
                )
            else:
                db.execute(
                    """INSERT INTO service_categories (id, name, slug, short_description, description, icon, accent,
                       image_url, sort_order, is_published, is_archived, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (data["id"], data["name"], data["slug"], data.get("short_description", ""),
                     data.get("description", ""), data.get("icon", "layers"), data.get("accent", "violet"),
                     data.get("image_url", ""), data.get("sort_order", 0),
                     1 if data.get("is_published", True) else 0, 1 if data.get("is_archived", False) else 0,
                     now, now),
                )
        elif entity_type == "service":
            existing = fetch_one(db, "SELECT id FROM services WHERE id = ?", (data["id"],))
            values = (
                data["category_id"], data["name"], data["slug"], data.get("tagline", ""),
                data.get("short_description", ""), data.get("intro", ""), data.get("what_is", ""),
                j(data.get("what_we_can_build", [])), j(data.get("problems", [])), j(data.get("capabilities", [])),
                j(data.get("deliverables", [])), j(data.get("faqs", [])), data.get("icon", "sparkles"),
                data.get("image_url", ""), j(data.get("related_project_category_ids", [])),
                1 if data.get("is_featured", False) else 0, data.get("sort_order", 0),
                1 if data.get("is_published", True) else 0, 1 if data.get("is_archived", False) else 0,
                data.get("meta_title", ""), data.get("meta_description", ""), now,
            )
            if existing:
                db.execute(
                    """UPDATE services SET category_id=?, name=?, slug=?, tagline=?, short_description=?, intro=?,
                       what_is=?, what_we_can_build=?, problems=?, capabilities=?, deliverables=?, faqs=?, icon=?,
                       image_url=?, related_project_category_ids=?, is_featured=?, sort_order=?, is_published=?,
                       is_archived=?, meta_title=?, meta_description=?, updated_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO services (category_id, name, slug, tagline, short_description, intro, what_is,
                       what_we_can_build, problems, capabilities, deliverables, faqs, icon, image_url,
                       related_project_category_ids, is_featured, sort_order, is_published, is_archived,
                       meta_title, meta_description, updated_at, id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
            tech_ids = [t["id"] if isinstance(t, dict) else t for t in data.get("technologies", [])]
            tech_ids = tech_ids or data.get("technology_ids", [])
            _replace_relation(db, "service_technologies", "technology_id", "service_id", data["id"], tech_ids)
        elif entity_type == "combo_package":
            existing = fetch_one(db, "SELECT id FROM combo_packages WHERE id = ?", (data["id"],))
            values = (
                data["title"], data["slug"], data.get("short_description", ""), data.get("description", ""),
                data.get("image_url", ""), data.get("cta_label", "REQUEST A CUSTOM SOLUTION"),
                data.get("cta_url", "/contact"), data.get("sort_order", 0),
                1 if data.get("is_published", True) else 0, 1 if data.get("is_archived", False) else 0, now,
            )
            if existing:
                db.execute(
                    """UPDATE combo_packages SET title=?, slug=?, short_description=?, description=?, image_url=?,
                       cta_label=?, cta_url=?, sort_order=?, is_published=?, is_archived=?, updated_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO combo_packages (title, slug, short_description, description, image_url, cta_label,
                       cta_url, sort_order, is_published, is_archived, updated_at, id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
            db.execute("DELETE FROM package_services WHERE package_id = ?", (data["id"],))
            optional_ids = set(data.get("optional_service_ids", []))
            service_ids = list(dict.fromkeys(list(data.get("service_ids", [])) + list(optional_ids)))
            for idx, sid in enumerate(service_ids):
                db.execute(
                    "INSERT OR IGNORE INTO package_services (package_id, service_id, is_optional, sort_order) VALUES (?, ?, ?, ?)",
                    (data["id"], sid, 1 if sid in optional_ids else 0, idx),
                )
        elif entity_type == "technology":
            existing = fetch_one(db, "SELECT id FROM technologies WHERE id = ?", (data["id"],))
            values = (
                data["name"], data["slug"], data.get("category", ""), data.get("icon", ""), data.get("color", ""),
                data.get("description", ""), data.get("website_url", ""), 1 if data.get("is_public", True) else 0,
                data.get("sort_order", 0), now,
            )
            if existing:
                db.execute(
                    """UPDATE technologies SET name=?, slug=?, category=?, icon=?, color=?, description=?,
                       website_url=?, is_public=?, sort_order=?, updated_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO technologies (name, slug, category, icon, color, description, website_url,
                       is_public, sort_order, updated_at, id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
        elif entity_type == "project_category":
            existing = fetch_one(db, "SELECT id FROM project_categories WHERE id = ?", (data["id"],))
            values = (
                data["name"], data["slug"], data.get("description", ""), data.get("image_url", ""),
                data.get("sort_order", 0), 1 if data.get("is_published", True) else 0,
                1 if data.get("is_archived", False) else 0, now,
            )
            if existing:
                db.execute(
                    """UPDATE project_categories SET name=?, slug=?, description=?, image_url=?, sort_order=?,
                       is_published=?, is_archived=?, updated_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO project_categories (name, slug, description, image_url, sort_order, is_published,
                       is_archived, updated_at, id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
        elif entity_type == "project":
            existing = fetch_one(db, "SELECT id FROM projects WHERE id = ?", (data["id"],))
            cover_id = (data.get("cover") or {}).get("id") if isinstance(data.get("cover"), dict) else data.get("cover_media_id")
            values = (
                data["category_id"], data["title"], data["slug"], data.get("short_description", ""),
                data.get("overview", ""), j(data.get("objectives", [])), data.get("challenge", ""),
                data.get("solution", ""), j(data.get("features", [])), data.get("outcome", ""),
                data.get("status", "completed"), data.get("publication_state", "draft"),
                1 if data.get("is_featured", False) else 0, cover_id, data.get("working_hours"),
                data.get("hours_type") or "recorded", data.get("calendar_days"), data.get("start_date"),
                data.get("completion_date"), data.get("development_notes", ""), _user_values(user)[0], now,
                data.get("published_at"),
            )
            if existing:
                db.execute(
                    """UPDATE projects SET category_id=?, title=?, slug=?, short_description=?, overview=?, objectives=?,
                       challenge=?, solution=?, features=?, outcome=?, status=?, publication_state=?, is_featured=?,
                       cover_media_id=?, working_hours=?, hours_type=?, calendar_days=?, start_date=?, completion_date=?,
                       development_notes=?, updated_by=?, updated_at=?, published_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO projects (category_id, title, slug, short_description, overview, objectives, challenge,
                       solution, features, outcome, status, publication_state, is_featured, cover_media_id,
                       working_hours, hours_type, calendar_days, start_date, completion_date, development_notes,
                       updated_by, updated_at, published_at, id, created_by, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], _user_values(user)[0], now),
                )
            db.execute("DELETE FROM project_gallery WHERE project_id = ?", (data["id"],))
            for idx, g in enumerate(data.get("gallery", [])):
                mid = g.get("media_id") or (g.get("media") or {}).get("id")
                if not mid:
                    continue
                db.execute(
                    """INSERT OR IGNORE INTO project_gallery (id, project_id, media_id, caption, alt_text, sort_order)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (g.get("id") or new_id(), data["id"], mid, g.get("caption", ""), g.get("alt_text", ""), idx),
                )
            _replace_relation(
                db, "project_technologies", "technology_id", "project_id", data["id"],
                [t["id"] if isinstance(t, dict) else t for t in data.get("technologies", [])] or data.get("technology_ids", []),
            )
            db.execute("DELETE FROM project_links WHERE project_id = ?", (data["id"],))
            for idx, link in enumerate(data.get("links", [])):
                db.execute(
                    """INSERT INTO project_links (id, project_id, label, url, link_type, sort_order, is_approved)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (link.get("id") or new_id(), data["id"], link["label"], link["url"],
                     link.get("link_type", "other"), idx, 1 if link.get("is_approved", False) else 0),
                )
        elif entity_type == "testimonial":
            existing = fetch_one(db, "SELECT id FROM testimonials WHERE id = ?", (data["id"],))
            values = (
                data["client_name"], data.get("client_role", ""), data.get("company", ""), data["quote"],
                data.get("project_id"), data.get("avatar_url", ""), 1 if data.get("is_approved", False) else 0,
                1 if data.get("is_published", False) else 0, 1 if data.get("is_archived", False) else 0,
                data.get("sort_order", 0), now,
            )
            if existing:
                db.execute(
                    """UPDATE testimonials SET client_name=?, client_role=?, company=?, quote=?, project_id=?,
                       avatar_url=?, is_approved=?, is_published=?, is_archived=?, sort_order=?, updated_at=?
                       WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO testimonials (client_name, client_role, company, quote, project_id, avatar_url,
                       is_approved, is_published, is_archived, sort_order, updated_at, id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
        elif entity_type == "social_platform":
            existing = fetch_one(db, "SELECT id FROM social_platforms WHERE id = ?", (data["id"],))
            values = (
                data["platform"], data.get("display_name", ""), data.get("profile_url", ""),
                data.get("icon", ""), data.get("connection_method", "manual"),
                data.get("connection_status", "manual"), data.get("verification_status", "unverified"),
                1 if data.get("is_public", False) else 0, 1 if data.get("is_approved", False) else 0,
                data.get("sort_order", 0), data.get("external_account_id", ""),
                data.get("external_username", ""), data.get("oauth_scopes", ""), now,
            )
            if existing:
                db.execute(
                    """UPDATE social_platforms SET platform=?, display_name=?, profile_url=?, icon=?,
                       connection_method=?, connection_status=?, verification_status=?, is_public=?, is_approved=?,
                       sort_order=?, external_account_id=?, external_username=?, oauth_scopes=?, updated_at=? WHERE id=?""",
                    values + (data["id"],),
                )
            else:
                db.execute(
                    """INSERT INTO social_platforms (platform, display_name, profile_url, icon, connection_method,
                       connection_status, verification_status, is_public, is_approved, sort_order,
                       external_account_id, external_username, oauth_scopes, updated_at, id, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values + (data["id"], now),
                )
        else:
            raise ValueError(f"Unsupported entity type: {entity_type}")
    except sqlite3.IntegrityError as exc:
        raise ValueError(
            "This version could not be restored because a referenced item (category, media or technology) no longer exists."
        ) from exc


def restore_revision(
    db: sqlite3.Connection,
    revision: dict[str, Any],
    user: dict[str, Any] | None,
    version: str = "previous",
) -> dict[str, Any]:
    entity_type = revision["entity_type"]
    entity_id = revision["entity_id"]
    previous = pj(revision.get("previous_data"), None)
    current = pj(revision.get("current_data"), None)
    target = previous if version == "previous" and previous is not None else current
    if target is None:
        raise ValueError("The selected version has no content to restore.")
    before = snapshot_entity(db, entity_type, entity_id)
    restore_snapshot(db, entity_type, target, user)
    after = snapshot_entity(db, entity_type, entity_id)
    record_revision(
        db,
        entity_type=entity_type,
        entity_id=entity_id,
        change_type="restore",
        previous=before,
        current=after,
        user=user,
        summary=f"Restored {version} version from revision {revision['id'][:8]}",
        label=revision.get("entity_label"),
    )
    log_activity(
        db,
        user=user,
        action="revision.restore",
        entity_type=entity_type,
        entity_id=entity_id,
        summary=f"Restored {revision.get('entity_label')} from revision {revision['id'][:8]}",
        metadata={"revision_id": revision["id"], "version": version},
    )
    return after or {}
