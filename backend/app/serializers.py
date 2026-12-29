from __future__ import annotations

import sqlite3
from typing import Any

from app.db import fetch_all, fetch_one, parse_iso, pj, utcnow


def _bool(value: Any) -> bool:
    return bool(value)


def serialize_settings(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "team_name": row["team_name"],
        "tagline": row["tagline"],
        "welcome_kicker": row["welcome_kicker"],
        "welcome_headline": row["welcome_headline"],
        "welcome_statement": row["welcome_statement"],
        "primary_cta_label": row["primary_cta_label"],
        "logo_url": row.get("logo_url") or "",
        "meta_title": row["meta_title"],
        "meta_description": row["meta_description"],
        "og_image_url": row.get("og_image_url") or "",
        "footer_text": row["footer_text"],
        "contact_email": row.get("contact_email") or "",
        "contact_phone": row.get("contact_phone") or "",
        "contact_notes": row.get("contact_notes") or "",
        "contact_form_enabled": _bool(row.get("contact_form_enabled", 1)),
        "updated_at": row.get("updated_at"),
    }


def serialize_team(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "who_title": row["who_title"],
        "who_body": row["who_body"],
        "mission_title": row["mission_title"],
        "mission_body": row["mission_body"],
        "how_we_work": pj(row.get("how_we_work"), []),
        "approach": pj(row.get("approach"), []),
        "expectations": pj(row.get("expectations"), []),
        "updated_at": row.get("updated_at"),
    }


def serialize_media(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    return {
        "id": row["id"],
        "filename": row["filename"],
        "original_name": row.get("original_name") or "",
        "url": row["url"],
        "thumbnail_url": row.get("thumbnail_url") or "",
        "media_type": row["media_type"],
        "mime_type": row["mime_type"],
        "size_bytes": row["size_bytes"],
        "width": row.get("width"),
        "height": row.get("height"),
        "title": row.get("title") or "",
        "alt_text": row.get("alt_text") or "",
        "tags": pj(row.get("tags"), []),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _media_by_id(db: sqlite3.Connection, media_id: str | None) -> dict[str, Any] | None:
    if not media_id:
        return None
    return serialize_media(fetch_one(db, "SELECT * FROM media_assets WHERE id = ?", (media_id,)))


def serialize_service_category(
    db: sqlite3.Connection, row: dict[str, Any], *, include_services: bool = False, public_only: bool = True
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": row["id"],
        "name": row["name"],
        "slug": row["slug"],
        "short_description": row.get("short_description") or "",
        "description": row.get("description") or "",
        "icon": row.get("icon") or "layers",
        "accent": row.get("accent") or "violet",
        "image_url": row.get("image_url") or "",
        "sort_order": row.get("sort_order", 0),
        "is_published": _bool(row.get("is_published", 1)),
        "is_archived": _bool(row.get("is_archived", 0)),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "service_count": row.get("service_count"),
    }
    if include_services:
        where = "category_id = ?"
        params: list[Any] = [row["id"]]
        if public_only:
            where += " AND is_published = 1 AND is_archived = 0"
        else:
            where += " AND is_archived = 0"
        services = fetch_all(db, f"SELECT * FROM services WHERE {where} ORDER BY sort_order, name", params)
        data["services"] = [serialize_service(db, s, include_category=False) for s in services]
    return data


def serialize_service(
    db: sqlite3.Connection, row: dict[str, Any], *, include_category: bool = True, public_only: bool = True
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": row["id"],
        "category_id": row["category_id"],
        "name": row["name"],
        "slug": row["slug"],
        "tagline": row.get("tagline") or "",
        "short_description": row.get("short_description") or "",
        "intro": row.get("intro") or "",
        "what_is": row.get("what_is") or "",
        "what_we_can_build": pj(row.get("what_we_can_build"), []),
        "problems": pj(row.get("problems"), []),
        "capabilities": pj(row.get("capabilities"), []),
        "deliverables": pj(row.get("deliverables"), []),
        "faqs": pj(row.get("faqs"), []),
        "icon": row.get("icon") or "sparkles",
        "image_url": row.get("image_url") or "",
        "related_project_category_ids": pj(row.get("related_project_category_ids"), []),
        "is_featured": _bool(row.get("is_featured", 0)),
        "sort_order": row.get("sort_order", 0),
        "is_published": _bool(row.get("is_published", 1)),
        "is_archived": _bool(row.get("is_archived", 0)),
        "meta_title": row.get("meta_title") or "",
        "meta_description": row.get("meta_description") or "",
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }
    if include_category:
        category = fetch_one(db, "SELECT * FROM service_categories WHERE id = ?", (row["category_id"],))
        data["category"] = (
            {
                "id": category["id"],
                "name": category["name"],
                "slug": category["slug"],
                "accent": category["accent"],
                "icon": category["icon"],
            }
            if category
            else None
        )
    tech_rows = fetch_all(
        db,
        """
        SELECT t.* FROM technologies t
        JOIN service_technologies st ON st.technology_id = t.id
        WHERE st.service_id = ? AND (? = 0 OR t.is_public = 1)
        ORDER BY t.sort_order, t.name
        """,
        (row["id"], 1 if public_only else 0),
    )
    data["technologies"] = [serialize_technology(t) for t in tech_rows]
    data["technology_ids"] = [t["id"] for t in tech_rows]
    return data


def serialize_technology(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "slug": row["slug"],
        "category": row.get("category") or "",
        "icon": row.get("icon") or "",
        "color": row.get("color") or "",
        "description": row.get("description") or "",
        "website_url": row.get("website_url") or "",
        "is_public": _bool(row.get("is_public", 1)),
        "sort_order": row.get("sort_order", 0),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_package(
    db: sqlite3.Connection, row: dict[str, Any], *, include_unpublished_services: bool = False
) -> dict[str, Any]:
    links = fetch_all(
        db,
        """
        SELECT ps.is_optional, ps.sort_order AS link_order, s.*
        FROM package_services ps
        JOIN services s ON s.id = ps.service_id
        WHERE ps.package_id = ? AND s.is_archived = 0
          AND (? = 1 OR s.is_published = 1)
        ORDER BY ps.sort_order, s.sort_order, s.name
        """,
        (row["id"], 1 if include_unpublished_services else 0),
    )
    services = []
    for item in links:
        services.append(
            {
                "id": item["id"],
                "name": item["name"],
                "slug": item["slug"],
                "short_description": item.get("short_description") or "",
                "icon": item.get("icon") or "sparkles",
                "is_optional": bool(item["is_optional"]),
                "category_id": item["category_id"],
            }
        )
    return {
        "id": row["id"],
        "title": row["title"],
        "slug": row["slug"],
        "short_description": row.get("short_description") or "",
        "description": row.get("description") or "",
        "image_url": row.get("image_url") or "",
        "cta_label": row.get("cta_label") or "REQUEST A CUSTOM SOLUTION",
        "cta_url": row.get("cta_url") or "/contact",
        "sort_order": row.get("sort_order", 0),
        "is_published": _bool(row.get("is_published", 1)),
        "is_archived": _bool(row.get("is_archived", 0)),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "services": services,
        "service_ids": [s["id"] for s in services if not s["is_optional"]],
        "optional_service_ids": [s["id"] for s in services if s["is_optional"]],
    }


def serialize_project_category(db: sqlite3.Connection, row: dict[str, Any]) -> dict[str, Any]:
    count = 0
    try:
        count = fetch_one(
            db,
            "SELECT COUNT(*) AS c FROM projects WHERE category_id = ? AND publication_state != 'archived'",
            (row["id"],),
        )["c"]
    except Exception:
        pass
    return {
        "id": row["id"],
        "name": row["name"],
        "slug": row["slug"],
        "description": row.get("description") or "",
        "image_url": row.get("image_url") or "",
        "sort_order": row.get("sort_order", 0),
        "is_published": _bool(row.get("is_published", 1)),
        "is_archived": _bool(row.get("is_archived", 0)),
        "project_count": count,
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_project_summary(db: sqlite3.Connection, row: dict[str, Any]) -> dict[str, Any]:
    category = fetch_one(db, "SELECT id, name, slug FROM project_categories WHERE id = ?", (row["category_id"],))
    if category:
        category["accent"] = "violet"
    return {
        "id": row["id"],
        "title": row["title"],
        "slug": row["slug"],
        "short_description": row.get("short_description") or "",
        "category": category,
        "category_id": row["category_id"],
        "status": row["status"],
        "publication_state": row["publication_state"],
        "is_featured": _bool(row.get("is_featured", 0)),
        "cover": _media_by_id(db, row.get("cover_media_id")),
        "working_hours": row.get("working_hours"),
        "hours_type": row.get("hours_type") or "recorded",
        "calendar_days": row.get("calendar_days"),
        "start_date": row.get("start_date"),
        "completion_date": row.get("completion_date"),
        "published_at": row.get("published_at"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_project_detail(
    db: sqlite3.Connection, row: dict[str, Any], *, public_only: bool = True
) -> dict[str, Any]:
    base = serialize_project_summary(db, row)
    gallery_rows = fetch_all(
        db,
        """
        SELECT pg.id AS gallery_id, pg.caption, pg.alt_text, pg.sort_order AS gallery_order, m.*
        FROM project_gallery pg
        JOIN media_assets m ON m.id = pg.media_id
        WHERE pg.project_id = ?
        ORDER BY pg.sort_order, pg.rowid
        """,
        (row["id"],),
    )
    gallery = []
    for item in gallery_rows:
        media = serialize_media(item)
        if media:
            gallery.append(
                {
                    "id": item["gallery_id"],
                    "media_id": media["id"],
                    "caption": item.get("caption") or "",
                    "alt_text": item.get("alt_text") or "",
                    "sort_order": item.get("gallery_order") or 0,
                    "media": media,
                }
            )
    tech_rows = fetch_all(
        db,
        """
        SELECT t.* FROM technologies t
        JOIN project_technologies pt ON pt.technology_id = t.id
        WHERE pt.project_id = ? AND (? = 0 OR t.is_public = 1)
        ORDER BY t.sort_order, t.name
        """,
        (row["id"], 1 if public_only else 0),
    )
    link_rows = fetch_all(
        db,
        """
        SELECT * FROM project_links
        WHERE project_id = ? AND (? = 0 OR is_approved = 1)
        ORDER BY sort_order, rowid
        """,
        (row["id"], 1 if public_only else 0),
    )
    base.update(
        {
            "overview": row.get("overview") or "",
            "objectives": pj(row.get("objectives"), []),
            "challenge": row.get("challenge") or "",
            "solution": row.get("solution") or "",
            "features": pj(row.get("features"), []),
            "outcome": row.get("outcome") or "",
            "development_notes": row.get("development_notes") or "",
            "gallery": gallery,
            "technologies": [serialize_technology(t) for t in tech_rows],
            "technology_ids": [t["id"] for t in tech_rows],
            "links": [
                {
                    "id": link["id"],
                    "label": link["label"],
                    "url": link["url"],
                    "link_type": link["link_type"],
                    "sort_order": link.get("sort_order", 0),
                    "is_approved": _bool(link.get("is_approved", 0)),
                }
                for link in link_rows
            ],
            "gallery_media_ids": [g["media"]["id"] for g in gallery],
        }
    )
    return base


def serialize_testimonial(db: sqlite3.Connection, row: dict[str, Any]) -> dict[str, Any]:
    project = None
    if row.get("project_id"):
        p = fetch_one(db, "SELECT id, title, slug FROM projects WHERE id = ?", (row["project_id"],))
        if p:
            project = p
    return {
        "id": row["id"],
        "client_name": row["client_name"],
        "client_role": row.get("client_role") or "",
        "company": row.get("company") or "",
        "quote": row["quote"],
        "project_id": row.get("project_id"),
        "project": project,
        "avatar_url": row.get("avatar_url") or "",
        "is_approved": _bool(row.get("is_approved", 0)),
        "is_published": _bool(row.get("is_published", 0)),
        "is_archived": _bool(row.get("is_archived", 0)),
        "sort_order": row.get("sort_order", 0),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_platform(row: dict[str, Any]) -> dict[str, Any]:
    expires = parse_iso(row.get("token_expires_at"))
    expired = bool(expires and expires <= parse_iso(utcnow()))
    return {
        "id": row["id"],
        "platform": row["platform"],
        "display_name": row.get("display_name") or "",
        "profile_url": row.get("profile_url") or "",
        "icon": row.get("icon") or "",
        "connection_method": row["connection_method"],
        "connection_status": row["connection_status"],
        "verification_status": row["verification_status"],
        "is_public": _bool(row.get("is_public", 0)),
        "is_approved": _bool(row.get("is_approved", 0)),
        "sort_order": row.get("sort_order", 0),
        "external_account_id": row.get("external_account_id") or "",
        "external_username": row.get("external_username") or "",
        "oauth_scopes": row.get("oauth_scopes") or "",
        "token_expires_at": row.get("token_expires_at"),
        "token_expired": expired,
        "has_access_token": bool(row.get("access_token_encrypted")),
        "last_synced_at": row.get("last_synced_at"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_inquiry(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "company": row.get("company") or "",
        "service_interest": row.get("service_interest") or "",
        "project_description": row["project_description"],
        "preferred_contact_method": row.get("preferred_contact_method") or "",
        "status": row["status"],
        "admin_notes": row.get("admin_notes") or "",
        "source_page": row.get("source_page") or "",
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def serialize_revision(row: dict[str, Any], *, include_data: bool = True) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": row["id"],
        "entity_type": row["entity_type"],
        "entity_id": row["entity_id"],
        "entity_label": row["entity_label"],
        "changed_by": row.get("changed_by"),
        "changed_by_name": row.get("changed_by_name") or "System",
        "change_type": row["change_type"],
        "summary": row.get("summary") or "",
        "has_previous": row.get("previous_data") is not None,
        "created_at": row.get("created_at"),
    }
    if include_data:
        data["previous_data"] = pj(row.get("previous_data"), None)
        data["current_data"] = pj(row.get("current_data"), None)
    return data


def serialize_backup(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "filename": row["filename"],
        "size_bytes": row["size_bytes"],
        "checksum_sha256": row["checksum_sha256"],
        "includes_media": _bool(row.get("includes_media", 1)),
        "status": row["status"],
        "note": row.get("note") or "",
        "created_by": row.get("created_by"),
        "created_by_name": row.get("created_by_name") or "",
        "created_at": row.get("created_at"),
    }
