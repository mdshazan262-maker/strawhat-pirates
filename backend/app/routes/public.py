from __future__ import annotations

import hashlib
import hmac
import math
import re

from flask import Blueprint, current_app, jsonify, request

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, new_id, utcnow
from app.errors import (
    ApiError,
    clean_int,
    clean_multiline,
    clean_str,
    pagination_args,
    valid_email,
)
from app.rate_limit import client_ip, limit

public_bp = Blueprint("public", __name__)


def _public_socials(db):
    rows = fetch_all(
        db,
        """
        SELECT * FROM social_platforms
        WHERE is_approved = 1 AND is_public = 1 AND connection_status IN ('manual', 'connected')
          AND profile_url != ''
        ORDER BY sort_order, platform
        """,
    )
    items = []
    for row in rows:
        full = S.serialize_platform(row)
        items.append(
            {
                "id": full["id"],
                "platform": full["platform"],
                "display_name": full["display_name"],
                "profile_url": full["profile_url"],
                "icon": full["icon"],
                "verification_status": full["verification_status"],
            }
        )
    return items


@public_bp.get("/site")
def get_site():
    db = get_db()
    settings_row = fetch_one(db, "SELECT * FROM site_settings WHERE id = 1")
    team_row = fetch_one(db, "SELECT * FROM team_content WHERE id = 1")
    if not settings_row or not team_row:
        raise ApiError("Website content is not initialised.", 500)
    return jsonify(
        {
            "settings": S.serialize_settings(settings_row),
            "team": S.serialize_team(team_row),
            "socials": _public_socials(db),
        }
    )


@public_bp.get("/services")
def get_services():
    db = get_db()
    categories = fetch_all(
        db,
        """
        SELECT c.*, (SELECT COUNT(*) FROM services s
                     WHERE s.category_id = c.id AND s.is_published = 1 AND s.is_archived = 0) AS service_count
        FROM service_categories c
        WHERE c.is_published = 1 AND c.is_archived = 0
        ORDER BY c.sort_order, c.name
        """,
    )
    return jsonify(
        {
            "categories": [
                S.serialize_service_category(db, c, include_services=True, public_only=True) for c in categories
            ]
        }
    )


@public_bp.get("/services/categories/<slug>")
def get_service_category(slug: str):
    db = get_db()
    row = fetch_one(
        db,
        """
        SELECT c.*, (SELECT COUNT(*) FROM services s
                     WHERE s.category_id = c.id AND s.is_published = 1 AND s.is_archived = 0) AS service_count
        FROM service_categories c
        WHERE c.slug = ? AND c.is_published = 1 AND c.is_archived = 0
        """,
        (slug,),
    )
    if not row:
        raise ApiError("Service category not found.", 404)
    category = S.serialize_service_category(db, row, include_services=True, public_only=True)
    others = fetch_all(
        db,
        """
        SELECT c.*, (SELECT COUNT(*) FROM services s
                     WHERE s.category_id = c.id AND s.is_published = 1 AND s.is_archived = 0) AS service_count
        FROM service_categories c WHERE c.id != ? AND c.is_published = 1 AND c.is_archived = 0
        ORDER BY c.sort_order, c.name LIMIT 4
        """,
        (row["id"],),
    )
    return jsonify(
        {
            "category": category,
            "other_categories": [S.serialize_service_category(db, c) for c in others],
        }
    )


@public_bp.get("/services/<slug>")
def get_service(slug: str):
    db = get_db()
    row = fetch_one(
        db,
        """
        SELECT s.* FROM services s
        JOIN service_categories c ON c.id = s.category_id
        WHERE s.slug = ? AND s.is_published = 1 AND s.is_archived = 0
          AND c.is_published = 1 AND c.is_archived = 0
        """,
        (slug,),
    )
    if not row:
        raise ApiError("Service not found.", 404)
    service = S.serialize_service(db, row, public_only=True)

    related = fetch_all(
        db,
        """
        SELECT * FROM services
        WHERE category_id = ? AND id != ? AND is_published = 1 AND is_archived = 0
        ORDER BY sort_order, name LIMIT 4
        """,
        (row["category_id"], row["id"]),
    )
    service["related_services"] = [S.serialize_service(db, r, include_category=False) for r in related]

    cat_ids = S.pj(row.get("related_project_category_ids"), [])
    related_projects = []
    if cat_ids:
        placeholders = ",".join("?" for _ in cat_ids)
        projects = fetch_all(
            db,
            f"""
            SELECT * FROM projects
            WHERE publication_state = 'published' AND category_id IN ({placeholders})
            ORDER BY is_featured DESC, COALESCE(published_at, created_at) DESC LIMIT 3
            """,
            cat_ids,
        )
        related_projects = [S.serialize_project_summary(db, p) for p in projects]
    service["related_projects"] = related_projects
    return jsonify({"service": service})


@public_bp.get("/packages")
def get_packages():
    db = get_db()
    rows = fetch_all(
        db,
        "SELECT * FROM combo_packages WHERE is_published = 1 AND is_archived = 0 ORDER BY sort_order, title",
    )
    return jsonify({"packages": [S.serialize_package(db, r) for r in rows]})


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@public_bp.get("/portfolio")
def get_portfolio():
    db = get_db()
    page, page_size = pagination_args(request.args, default_limit=24, max_limit=48)
    q = clean_str(request.args.get("q"), 120)
    category_slug = clean_str(request.args.get("category"), 140)
    status_filter = clean_str(request.args.get("status"), 40)
    featured_only = clean_str(request.args.get("featured"), 10).lower() in ("1", "true", "yes")
    sort = clean_str(request.args.get("sort"), 20)

    where = ["p.publication_state = 'published'", "c.is_published = 1", "c.is_archived = 0"]
    params: list = []
    if q:
        where.append("(p.title LIKE ? ESCAPE '\\' OR p.short_description LIKE ? ESCAPE '\\' OR p.overview LIKE ? ESCAPE '\\' OR p.challenge LIKE ? ESCAPE '\\' OR p.solution LIKE ? ESCAPE '\\')")
        params.extend([_like(q)] * 5)
    if category_slug:
        where.append("c.slug = ?")
        params.append(category_slug)
    if status_filter and status_filter in ("completed", "live", "demo", "personal", "experimental", "in_progress"):
        where.append("p.status = ?")
        params.append(status_filter)
    if featured_only:
        where.append("p.is_featured = 1")
    where_sql = " AND ".join(where)
    order_sql = {
        "oldest": "COALESCE(p.published_at, p.created_at) ASC",
        "title": "p.title COLLATE NOCASE ASC",
        "hours": "p.working_hours IS NULL, p.working_hours DESC",
        "newest": "p.is_featured DESC, COALESCE(p.published_at, p.created_at) DESC",
    }.get(sort, "p.is_featured DESC, COALESCE(p.published_at, p.created_at) DESC")

    total = fetch_one(
        db,
        f"SELECT COUNT(*) AS c FROM projects p JOIN project_categories c ON c.id = p.category_id WHERE {where_sql}",
        params,
    )["c"]
    rows = fetch_all(
        db,
        f"""
        SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        params + [page_size, (page - 1) * page_size],
    )
    projects = [S.serialize_project_summary(db, r) for r in rows]

    featured_rows = fetch_all(
        db,
        """
        SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE p.publication_state = 'published' AND p.is_featured = 1
          AND c.is_published = 1 AND c.is_archived = 0
        ORDER BY COALESCE(p.published_at, p.created_at) DESC LIMIT 6
        """,
    )

    categories = fetch_all(
        db,
        """
        SELECT c.*, (SELECT COUNT(*) FROM projects p
                     WHERE p.category_id = c.id AND p.publication_state = 'published') AS project_count
        FROM project_categories c
        WHERE c.is_published = 1 AND c.is_archived = 0
        ORDER BY c.sort_order, c.name
        """,
    )
    total_projects = fetch_one(
        db,
        """
        SELECT COUNT(*) AS c FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE p.publication_state = 'published' AND c.is_published = 1 AND c.is_archived = 0
        """,
    )["c"]

    return jsonify(
        {
            "site_total": total_projects,
            "featured": [S.serialize_project_summary(db, r) for r in featured_rows],
            "categories": [S.serialize_project_category(db, c) for c in categories],
            "projects": projects,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": max(1, math.ceil(total / page_size)),
            "query": {"q": q, "category": category_slug, "status": status_filter, "featured": featured_only, "sort": sort},
        }
    )


@public_bp.get("/projects/<slug>")
def get_project(slug: str):
    db = get_db()
    row = fetch_one(
        db,
        """
        SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE p.slug = ? AND p.publication_state = 'published'
          AND c.is_published = 1 AND c.is_archived = 0
        """,
        (slug,),
    )
    if not row:
        raise ApiError("Project not found.", 404)
    project = S.serialize_project_detail(db, row, public_only=True)
    related_rows = fetch_all(
        db,
        """
        SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE p.publication_state = 'published' AND p.id != ? AND c.is_published = 1 AND c.is_archived = 0
          AND (p.category_id = ? OR ? = '')
        ORDER BY (p.category_id = ?) DESC, COALESCE(p.published_at, p.created_at) DESC LIMIT 3
        """,
        (row["id"], row["category_id"], "", row["category_id"]),
    )
    if len(related_rows) < 3:
        seen = {row["id"], *(r["id"] for r in related_rows)}
        extra = fetch_all(
            db,
            """
            SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
            WHERE p.publication_state = 'published' AND c.is_published = 1 AND c.is_archived = 0
            ORDER BY COALESCE(p.published_at, p.created_at) DESC LIMIT 8
            """,
        )
        for item in extra:
            if item["id"] not in seen:
                related_rows.append(item)
                seen.add(item["id"])
                if len(related_rows) >= 3:
                    break
    project["related_projects"] = [S.serialize_project_summary(db, r) for r in related_rows[:3]]
    return jsonify({"project": project})


@public_bp.get("/testimonials")
def get_testimonials():
    db = get_db()
    rows = fetch_all(
        db,
        "SELECT * FROM testimonials WHERE is_approved = 1 AND is_published = 1 AND is_archived = 0 ORDER BY sort_order, created_at DESC",
    )
    return jsonify({"testimonials": [S.serialize_testimonial(db, r) for r in rows]})


@public_bp.post("/contact")
def submit_contact():
    limit("contact", int(current_app.config["RATE_LIMIT_CONTACT_PER_HOUR"]), 3600)
    data = request.get_json(silent=True) or {}
    db = get_db()
    settings = fetch_one(db, "SELECT contact_form_enabled FROM site_settings WHERE id = 1")
    if not settings or not settings["contact_form_enabled"]:
        raise ApiError("The contact form is currently unavailable. Please try again later.", 503)

    # Honeypot: real visitors never see or fill this field.
    if clean_str(data.get("website"), 200):
        raise ApiError("Submission could not be accepted.", 400)

    errors: list[dict[str, str]] = []
    name = clean_str(data.get("name"), 120)
    if len(name) < 2:
        errors.append({"field": "name", "message": "Enter your name (at least 2 characters)."})
    email = valid_email(data.get("email"))
    if not email:
        errors.append({"field": "email", "message": "Enter a valid email address."})
    company = clean_str(data.get("company"), 160)
    service_interest = clean_str(data.get("service_interest"), 180)
    description = clean_multiline(data.get("project_description"), 5000)
    if len(description) < 20:
        errors.append({"field": "project_description", "message": "Describe your requirement in at least 20 characters."})
    if len(description) > 5000:
        errors.append({"field": "project_description", "message": "Please keep your description under 5000 characters."})
    preferred = clean_str(data.get("preferred_contact_method"), 60)
    if preferred and preferred not in ("Email", "Phone", "Video call", "Any"):
        preferred = clean_str(preferred, 60)
    source_page = clean_str(data.get("source_page"), 200)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)

    ip_hash = hmac.new(
        str(current_app.config["SECRET_KEY"]).encode(), client_ip().encode(), hashlib.sha256
    ).hexdigest()[:32]
    inquiry_id = new_id()
    now = utcnow()
    try:
        db.execute(
            """
            INSERT INTO contact_inquiries
                (id, name, email, company, service_interest, project_description, preferred_contact_method,
                 status, admin_notes, source_page, ip_hash, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'new', '', ?, ?, ?, ?)
            """,
            (inquiry_id, name, email, company, service_interest, description, preferred, source_page, ip_hash, now, now),
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    saved = fetch_one(db, "SELECT id FROM contact_inquiries WHERE id = ?", (inquiry_id,))
    if not saved:
        raise ApiError("The inquiry could not be saved. Please try again.", 500)
    return (
        jsonify(
            {
                "message": "Your inquiry has been received. We will review your requirements and respond using your preferred contact method.",
                "reference": inquiry_id.split("-")[0].upper(),
                "id": inquiry_id,
            }
        ),
        201,
    )
