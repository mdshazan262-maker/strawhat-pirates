from __future__ import annotations

import math
import re
from typing import Any

from flask import Blueprint, g, jsonify, request

from app import serializers as S
from app.db import (
    fetch_all,
    fetch_one,
    get_db,
    j,
    new_id,
    pj,
    unique_slug,
    utcnow,
)
from app.errors import (
    ApiError,
    clean_bool,
    clean_faqs,
    clean_features,
    clean_float,
    clean_id_list,
    clean_int,
    clean_list,
    clean_multiline,
    clean_str,
    pagination_args,
    valid_url,
)
from app.revisions import record_revision, snapshot_entity
from app.routes.admin_common import audit, json_body, reorder_rows
from app.routes.auth import admin_required

admin_content_bp = Blueprint("admin_content", __name__)

PROJECT_STATES = ("draft", "published", "unpublished", "archived")
PROJECT_STATUSES = ("completed", "live", "demo", "personal", "experimental", "in_progress")
LINK_TYPES = ("live", "source", "demo", "other")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _get_or_404(db, table: str, item_id: str, label: str) -> dict[str, Any]:
    row = fetch_one(db, f"SELECT * FROM {table} WHERE id = ?", (item_id,))
    if not row:
        raise ApiError(f"{label} not found.", 404)
    return row


def _clean_url_or_error(value: Any, field: str, errors: list[dict[str, str]], *, allow_relative: bool = False) -> str:
    url = valid_url(value, allow_relative=allow_relative)
    if url is None:
        errors.append({"field": field, "message": "Enter a valid http(s) URL" + (" or /uploads/ path." if allow_relative else ".")})
        return ""
    return url


def _validate_reference_ids(db, table: str, ids: list[str], field: str, errors: list[dict[str, str]]) -> list[str]:
    valid: list[str] = []
    for item_id in ids:
        if fetch_one(db, f"SELECT id FROM {table} WHERE id = ?", (item_id,)):
            valid.append(item_id)
        else:
            errors.append({"field": field, "message": f"A selected item no longer exists ({item_id[:8]})."})
    return valid


# ================================================================ Service categories


@admin_content_bp.get("/service-categories")
@admin_required
def admin_list_service_categories():
    db = get_db()
    rows = fetch_all(
        db,
        """
        SELECT c.*, (SELECT COUNT(*) FROM services s WHERE s.category_id = c.id AND s.is_archived = 0) AS service_count
        FROM service_categories c ORDER BY c.sort_order, c.name
        """,
    )
    return jsonify({"categories": [S.serialize_service_category(db, r) for r in rows]})


@admin_content_bp.post("/service-categories")
@admin_required
def admin_create_service_category():
    data = json_body()
    db = get_db()
    errors: list[dict[str, str]] = []
    name = clean_str(data.get("name"), 120)
    if len(name) < 2:
        errors.append({"field": "name", "message": "Category name is required."})
    image_url = _clean_url_or_error(data.get("image_url", ""), "image_url", errors, allow_relative=True) if data.get("image_url") else ""
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    cid = new_id()
    now = utcnow()
    slug = unique_slug(db, "service_categories", clean_str(data.get("slug"), 160) or name)
    max_order = fetch_one(db, "SELECT COALESCE(MAX(sort_order), -1) AS m FROM service_categories")["m"]
    db.execute(
        """INSERT INTO service_categories
           (id, name, slug, short_description, description, icon, accent, image_url, sort_order,
            is_published, is_archived, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)""",
        (
            cid, name, slug, clean_str(data.get("short_description"), 600), clean_multiline(data.get("description"), 6000),
            clean_str(data.get("icon"), 60) or "layers", clean_str(data.get("accent"), 30) or "violet", image_url,
            clean_int(data.get("sort_order"), max_order + 1, minimum=0, maximum=100000),
            1 if clean_bool(data.get("is_published"), True) else 0, now, now,
        ),
    )
    after = snapshot_entity(db, "service_category", cid)
    record_revision(db, entity_type="service_category", entity_id=cid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Created service category “{name}”")
    audit(db, "service_category.create", entity_type="service_category", entity_id=cid, summary=f"Created service category “{name}”")
    db.commit()
    return jsonify({"category": after}), 201


@admin_content_bp.patch("/service-categories/<category_id>")
@admin_required
def admin_update_service_category(category_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "service_categories", category_id, "Service category")
    errors: list[dict[str, str]] = []
    name = clean_str(data.get("name", row["name"]), 120)
    if len(name) < 2:
        errors.append({"field": "name", "message": "Category name is required."})
    image_url = row.get("image_url") or ""
    if "image_url" in data:
        image_url = clean_str(data.get("image_url"), 1200)
        if image_url and valid_url(image_url, allow_relative=True) is None:
            errors.append({"field": "image_url", "message": "Enter a valid URL or /uploads/ path."})
    slug_value = data.get("slug")
    if "slug" in data and clean_str(slug_value):
        slug = unique_slug(db, "service_categories", clean_str(slug_value, 160), exclude_id=category_id)
    elif name != row["name"]:
        slug = unique_slug(db, "service_categories", clean_str(slug_value, 160) or name, exclude_id=category_id)
    else:
        slug = row["slug"]
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    before = snapshot_entity(db, "service_category", category_id)
    db.execute(
        """UPDATE service_categories SET name=?, slug=?, short_description=?, description=?, icon=?, accent=?,
           image_url=?, sort_order=?, is_published=?, is_archived=?, updated_at=? WHERE id=?""",
        (
            name, slug, clean_str(data.get("short_description", row.get("short_description")), 600),
            clean_multiline(data.get("description", row.get("description")), 6000),
            clean_str(data.get("icon", row.get("icon")), 60) or "layers",
            clean_str(data.get("accent", row.get("accent")), 30) or "violet", image_url,
            clean_int(data.get("sort_order", row.get("sort_order")), 0, minimum=0, maximum=100000),
            1 if clean_bool(data.get("is_published"), bool(row["is_published"])) else 0,
            1 if clean_bool(data.get("is_archived"), bool(row["is_archived"])) else 0,
            utcnow(), category_id,
        ),
    )
    after = snapshot_entity(db, "service_category", category_id)
    record_revision(db, entity_type="service_category", entity_id=category_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated service category “{name}”")
    audit(db, "service_category.update", entity_type="service_category", entity_id=category_id, summary=f"Updated service category “{name}”")
    db.commit()
    return jsonify({"category": after})


@admin_content_bp.delete("/service-categories/<category_id>")
@admin_required
def admin_delete_service_category(category_id: str):
    db = get_db()
    row = _get_or_404(db, "service_categories", category_id, "Service category")
    assigned = db.execute("SELECT COUNT(*) AS c FROM services WHERE category_id = ?", (category_id,)).fetchone()["c"]
    if assigned:
        raise ApiError(
            f"This category still contains {assigned} service(s). Move or delete those services first — no services were deleted.",
            409,
        )
    before = snapshot_entity(db, "service_category", category_id)
    db.execute("DELETE FROM service_categories WHERE id = ?", (category_id,))
    record_revision(db, entity_type="service_category", entity_id=category_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted service category “{row['name']}”", label=row["name"])
    audit(db, "service_category.delete", entity_type="service_category", entity_id=category_id, summary=f"Deleted service category “{row['name']}”")
    db.commit()
    return jsonify({"message": "Service category deleted."})


@admin_content_bp.post("/service-categories/reorder")
@admin_required
def admin_reorder_service_categories():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of category ids.", 422)
    db = get_db()
    reorder_rows(db, "service_categories", ids)
    audit(db, "service_category.reorder", entity_type="service_category", summary="Reordered service categories")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Services


def _service_list_fields(data: dict[str, Any], existing: dict[str, Any] | None = None) -> dict[str, Any]:
    def gv(key, default=None):
        if key in data:
            return data[key]
        if existing is not None:
            return existing.get(key)
        return default

    return {
        "category_id": clean_str(gv("category_id", ""), 64),
        "name": clean_str(gv("name", ""), 140),
        "slug_input": clean_str(gv("slug", ""), 180),
        "tagline": clean_str(gv("tagline", ""), 220),
        "short_description": clean_str(gv("short_description", ""), 600),
        "intro": clean_multiline(gv("intro", ""), 6000),
        "what_is": clean_multiline(gv("what_is", ""), 8000),
        "what_we_can_build": clean_list(gv("what_we_can_build", []), max_items=40, max_len=240),
        "problems": clean_list(gv("problems", []), max_items=40, max_len=300),
        "capabilities": clean_list(gv("capabilities", []), max_items=40, max_len=300),
        "deliverables": clean_list(gv("deliverables", []), max_items=40, max_len=300),
        "faqs": clean_faqs(gv("faqs", [])),
        "icon": clean_str(gv("icon", "sparkles"), 60) or "sparkles",
        "image_url": clean_str(gv("image_url", ""), 1200),
        "related_project_category_ids": clean_id_list(gv("related_project_category_ids", [])),
        "technology_ids": clean_id_list(gv("technology_ids", [])),
        "is_featured": clean_bool(gv("is_featured", False)),
        "sort_order": gv("sort_order", 0),
        "is_published": clean_bool(gv("is_published", True)),
        "is_archived": clean_bool(gv("is_archived", False)),
        "meta_title": clean_str(gv("meta_title", ""), 200),
        "meta_description": clean_str(gv("meta_description", ""), 400),
    }


def _validate_service_fields(db, fields: dict[str, Any], *, service_id: str | None = None) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if len(fields["name"]) < 2:
        errors.append({"field": "name", "message": "Service name is required."})
    if not fields["category_id"] or not fetch_one(db, "SELECT id FROM service_categories WHERE id = ?", (fields["category_id"],)):
        errors.append({"field": "category_id", "message": "Choose a valid service category."})
    if len(fields["short_description"]) < 15:
        errors.append({"field": "short_description", "message": "Short description must be at least 15 characters."})
    if len(fields["intro"]) < 20:
        errors.append({"field": "intro", "message": "Professional introduction must be at least 20 characters."})
    if fields["image_url"] and valid_url(fields["image_url"], allow_relative=True) is None:
        errors.append({"field": "image_url", "message": "Enter a valid image URL or /uploads/ path."})
    for item in fields["related_project_category_ids"]:
        if not fetch_one(db, "SELECT id FROM project_categories WHERE id = ?", (item,)):
            errors.append({"field": "related_project_category_ids", "message": "A selected portfolio category no longer exists."})
    for item in fields["technology_ids"]:
        if not fetch_one(db, "SELECT id FROM technologies WHERE id = ?", (item,)):
            errors.append({"field": "technology_ids", "message": "A selected technology no longer exists."})
    return errors


def _apply_service_technologies(db, service_id: str, tech_ids: list[str]) -> None:
    db.execute("DELETE FROM service_technologies WHERE service_id = ?", (service_id,))
    for tid in tech_ids:
        db.execute("INSERT OR IGNORE INTO service_technologies (service_id, technology_id) VALUES (?, ?)", (service_id, tid))


def _raw_service_existing(row: dict[str, Any]) -> dict[str, Any]:
    tech_rows = fetch_all(db := get_db(), "SELECT technology_id FROM service_technologies WHERE service_id = ?", (row["id"],))
    return {
        **row,
        "what_we_can_build": pj(row.get("what_we_can_build"), []),
        "problems": pj(row.get("problems"), []),
        "capabilities": pj(row.get("capabilities"), []),
        "deliverables": pj(row.get("deliverables"), []),
        "faqs": pj(row.get("faqs"), []),
        "related_project_category_ids": pj(row.get("related_project_category_ids"), []),
        "technology_ids": [t["technology_id"] for t in tech_rows],
    }


@admin_content_bp.get("/services")
@admin_required
def admin_list_services():
    db = get_db()
    category_id = clean_str(request.args.get("category_id"), 64)
    q = clean_str(request.args.get("q"), 120).lower()
    rows = fetch_all(db, "SELECT * FROM services ORDER BY sort_order, name")
    result = []
    for row in rows:
        if category_id and row["category_id"] != category_id:
            continue
        if q and q not in row["name"].lower() and q not in (row.get("short_description") or "").lower():
            continue
        result.append(S.serialize_service(db, row, public_only=False))
    return jsonify({"services": result})


@admin_content_bp.post("/services")
@admin_required
def admin_create_service():
    data = json_body()
    db = get_db()
    fields = _service_list_fields(data)
    errors = _validate_service_fields(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    sid = new_id()
    now = utcnow()
    slug = unique_slug(db, "services", fields["slug_input"] or fields["name"])
    sort_order = clean_int(fields["sort_order"], 0, minimum=0, maximum=100000)
    if "sort_order" not in data:
        sort_order = fetch_one(db, "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM services")["n"]
    db.execute(
        """INSERT INTO services
           (id, category_id, name, slug, tagline, short_description, intro, what_is, what_we_can_build,
            problems, capabilities, deliverables, faqs, icon, image_url, related_project_category_ids,
            is_featured, sort_order, is_published, is_archived, meta_title, meta_description, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            sid, fields["category_id"], fields["name"], slug, fields["tagline"], fields["short_description"],
            fields["intro"], fields["what_is"], j(fields["what_we_can_build"]), j(fields["problems"]),
            j(fields["capabilities"]), j(fields["deliverables"]), j(fields["faqs"]), fields["icon"],
            fields["image_url"], j(fields["related_project_category_ids"]), 1 if fields["is_featured"] else 0,
            sort_order, 1 if fields["is_published"] else 0, 1 if fields["is_archived"] else 0,
            fields["meta_title"], fields["meta_description"], now, now,
        ),
    )
    _apply_service_technologies(db, sid, fields["technology_ids"])
    after = snapshot_entity(db, "service", sid)
    record_revision(db, entity_type="service", entity_id=sid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Created service “{fields['name']}”")
    audit(db, "service.create", entity_type="service", entity_id=sid, summary=f"Created service “{fields['name']}”")
    db.commit()
    return jsonify({"service": S.serialize_service(db, fetch_one(db, "SELECT * FROM services WHERE id = ?", (sid,)), public_only=False)}), 201


@admin_content_bp.patch("/services/<service_id>")
@admin_required
def admin_update_service(service_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "services", service_id, "Service")
    existing = _raw_service_existing(row)
    fields = _service_list_fields(data, existing)
    errors = _validate_service_fields(db, fields, service_id=service_id)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    if "slug" in data and fields["slug_input"]:
        slug = unique_slug(db, "services", fields["slug_input"], exclude_id=service_id)
    elif fields["name"] != row["name"]:
        slug = unique_slug(db, "services", fields["slug_input"] or fields["name"], exclude_id=service_id)
    else:
        slug = row["slug"]
    before = snapshot_entity(db, "service", service_id)
    db.execute(
        """UPDATE services SET category_id=?, name=?, slug=?, tagline=?, short_description=?, intro=?, what_is=?,
           what_we_can_build=?, problems=?, capabilities=?, deliverables=?, faqs=?, icon=?, image_url=?,
           related_project_category_ids=?, is_featured=?, sort_order=?, is_published=?, is_archived=?,
           meta_title=?, meta_description=?, updated_at=? WHERE id=?""",
        (
            fields["category_id"], fields["name"], slug, fields["tagline"], fields["short_description"],
            fields["intro"], fields["what_is"], j(fields["what_we_can_build"]), j(fields["problems"]),
            j(fields["capabilities"]), j(fields["deliverables"]), j(fields["faqs"]), fields["icon"],
            fields["image_url"], j(fields["related_project_category_ids"]), 1 if fields["is_featured"] else 0,
            clean_int(fields["sort_order"], row.get("sort_order", 0), minimum=0, maximum=100000),
            1 if fields["is_published"] else 0, 1 if fields["is_archived"] else 0,
            fields["meta_title"], fields["meta_description"], utcnow(), service_id,
        ),
    )
    _apply_service_technologies(db, service_id, fields["technology_ids"])
    after = snapshot_entity(db, "service", service_id)
    record_revision(db, entity_type="service", entity_id=service_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated service “{fields['name']}”")
    audit(db, "service.update", entity_type="service", entity_id=service_id, summary=f"Updated service “{fields['name']}”")
    db.commit()
    return jsonify({"service": S.serialize_service(db, fetch_one(db, "SELECT * FROM services WHERE id = ?", (service_id,)), public_only=False)})


@admin_content_bp.delete("/services/<service_id>")
@admin_required
def admin_delete_service(service_id: str):
    db = get_db()
    row = _get_or_404(db, "services", service_id, "Service")
    before = snapshot_entity(db, "service", service_id)
    db.execute("DELETE FROM services WHERE id = ?", (service_id,))
    record_revision(db, entity_type="service", entity_id=service_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted service “{row['name']}”", label=row["name"])
    audit(db, "service.delete", entity_type="service", entity_id=service_id, summary=f"Deleted service “{row['name']}”")
    db.commit()
    return jsonify({"message": "Service deleted."})


@admin_content_bp.post("/services/reorder")
@admin_required
def admin_reorder_services():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of service ids.", 422)
    db = get_db()
    reorder_rows(db, "services", ids)
    audit(db, "service.reorder", entity_type="service", summary="Reordered services")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Combo packages


def _package_fields(data: dict[str, Any], existing: dict[str, Any] | None = None) -> dict[str, Any]:
    def gv(key, default=None):
        if key in data:
            return data[key]
        if existing is not None:
            return existing.get(key)
        return default

    return {
        "title": clean_str(gv("title", ""), 160),
        "slug_input": clean_str(gv("slug", ""), 180),
        "short_description": clean_str(gv("short_description", ""), 700),
        "description": clean_multiline(gv("description", ""), 8000),
        "image_url": clean_str(gv("image_url", ""), 1200),
        "cta_label": clean_str(gv("cta_label", "REQUEST A CUSTOM SOLUTION"), 80) or "REQUEST A CUSTOM SOLUTION",
        "cta_url": clean_str(gv("cta_url", "/contact"), 1200) or "/contact",
        "service_ids": clean_id_list(gv("service_ids", [])),
        "optional_service_ids": clean_id_list(gv("optional_service_ids", [])),
        "sort_order": gv("sort_order", 0),
        "is_published": clean_bool(gv("is_published", True)),
        "is_archived": clean_bool(gv("is_archived", False)),
    }


def _validate_package_fields(db, fields: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if len(fields["title"]) < 3:
        errors.append({"field": "title", "message": "Package title is required."})
    if len(fields["short_description"]) < 15:
        errors.append({"field": "short_description", "message": "Short description must be at least 15 characters."})
    if fields["image_url"] and valid_url(fields["image_url"], allow_relative=True) is None:
        errors.append({"field": "image_url", "message": "Enter a valid image URL or /uploads/ path."})
    cta = valid_url(fields["cta_url"], allow_relative=True)
    if cta is None:
        errors.append({"field": "cta_url", "message": "CTA URL must be a valid http(s) URL, /path or /uploads/ path."})
    all_ids = list(dict.fromkeys(fields["service_ids"] + fields["optional_service_ids"]))
    if not all_ids:
        errors.append({"field": "service_ids", "message": "Add at least one included service to the package."})
    for sid in all_ids:
        if not fetch_one(db, "SELECT id FROM services WHERE id = ?", (sid,)):
            errors.append({"field": "service_ids", "message": "A selected service no longer exists."})
    return errors


def _apply_package_services(db, package_id: str, included: list[str], optional: list[str]) -> None:
    db.execute("DELETE FROM package_services WHERE package_id = ?", (package_id,))
    optional_set = set(optional)
    ordered = list(dict.fromkeys(included + [x for x in optional if x not in included]))
    for idx, sid in enumerate(ordered):
        db.execute(
            "INSERT OR IGNORE INTO package_services (package_id, service_id, is_optional, sort_order) VALUES (?, ?, ?, ?)",
            (package_id, sid, 1 if sid in optional_set else 0, idx),
        )


def _raw_package_existing(row: dict[str, Any]) -> dict[str, Any]:
    links = fetch_all(get_db(), "SELECT service_id, is_optional FROM package_services WHERE package_id = ? ORDER BY sort_order", (row["id"],))
    return {
        **row,
        "service_ids": [x["service_id"] for x in links if not x["is_optional"]],
        "optional_service_ids": [x["service_id"] for x in links if x["is_optional"]],
    }


@admin_content_bp.get("/packages")
@admin_required
def admin_list_packages():
    db = get_db()
    rows = fetch_all(db, "SELECT * FROM combo_packages ORDER BY sort_order, title")
    return jsonify({"packages": [S.serialize_package(db, r, include_unpublished_services=True) for r in rows]})


@admin_content_bp.post("/packages")
@admin_required
def admin_create_package():
    data = json_body()
    db = get_db()
    fields = _package_fields(data)
    errors = _validate_package_fields(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    pid = new_id()
    now = utcnow()
    slug = unique_slug(db, "combo_packages", fields["slug_input"] or fields["title"])
    sort_order = clean_int(fields["sort_order"], 0, minimum=0, maximum=100000)
    if "sort_order" not in data:
        sort_order = fetch_one(db, "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM combo_packages")["n"]
    db.execute(
        """INSERT INTO combo_packages
           (id, title, slug, short_description, description, image_url, cta_label, cta_url, sort_order,
            is_published, is_archived, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            pid, fields["title"], slug, fields["short_description"], fields["description"], fields["image_url"],
            fields["cta_label"], fields["cta_url"], sort_order, 1 if fields["is_published"] else 0,
            1 if fields["is_archived"] else 0, now, now,
        ),
    )
    _apply_package_services(db, pid, fields["service_ids"], fields["optional_service_ids"])
    after = snapshot_entity(db, "combo_package", pid)
    record_revision(db, entity_type="combo_package", entity_id=pid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Created package “{fields['title']}”")
    audit(db, "package.create", entity_type="combo_package", entity_id=pid, summary=f"Created package “{fields['title']}”")
    db.commit()
    return jsonify({"package": S.serialize_package(db, fetch_one(db, "SELECT * FROM combo_packages WHERE id = ?", (pid,)), include_unpublished_services=True)}), 201


@admin_content_bp.patch("/packages/<package_id>")
@admin_required
def admin_update_package(package_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "combo_packages", package_id, "Package")
    existing = _raw_package_existing(row)
    fields = _package_fields(data, existing)
    errors = _validate_package_fields(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    slug = row["slug"]
    if "slug" in data and fields["slug_input"]:
        slug = unique_slug(db, "combo_packages", fields["slug_input"], exclude_id=package_id)
    elif fields["title"] != row["title"] and "slug" not in data:
        pass
    before = snapshot_entity(db, "combo_package", package_id)
    db.execute(
        """UPDATE combo_packages SET title=?, slug=?, short_description=?, description=?, image_url=?,
           cta_label=?, cta_url=?, sort_order=?, is_published=?, is_archived=?, updated_at=? WHERE id=?""",
        (
            fields["title"], slug, fields["short_description"], fields["description"], fields["image_url"],
            fields["cta_label"], fields["cta_url"],
            clean_int(fields["sort_order"], row.get("sort_order", 0), minimum=0, maximum=100000),
            1 if fields["is_published"] else 0, 1 if fields["is_archived"] else 0, utcnow(), package_id,
        ),
    )
    _apply_package_services(db, package_id, fields["service_ids"], fields["optional_service_ids"])
    after = snapshot_entity(db, "combo_package", package_id)
    record_revision(db, entity_type="combo_package", entity_id=package_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated package “{fields['title']}”")
    audit(db, "package.update", entity_type="combo_package", entity_id=package_id, summary=f"Updated package “{fields['title']}”")
    db.commit()
    return jsonify({"package": S.serialize_package(db, fetch_one(db, "SELECT * FROM combo_packages WHERE id = ?", (package_id,)), include_unpublished_services=True)})


@admin_content_bp.delete("/packages/<package_id>")
@admin_required
def admin_delete_package(package_id: str):
    db = get_db()
    row = _get_or_404(db, "combo_packages", package_id, "Package")
    before = snapshot_entity(db, "combo_package", package_id)
    db.execute("DELETE FROM combo_packages WHERE id = ?", (package_id,))
    record_revision(db, entity_type="combo_package", entity_id=package_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted package “{row['title']}”", label=row["title"])
    audit(db, "package.delete", entity_type="combo_package", entity_id=package_id, summary=f"Deleted package “{row['title']}”")
    db.commit()
    return jsonify({"message": "Package deleted."})


@admin_content_bp.post("/packages/reorder")
@admin_required
def admin_reorder_packages():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of package ids.", 422)
    db = get_db()
    reorder_rows(db, "combo_packages", ids)
    audit(db, "package.reorder", entity_type="combo_package", summary="Reordered packages")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Project categories


@admin_content_bp.get("/project-categories")
@admin_required
def admin_list_project_categories():
    db = get_db()
    rows = fetch_all(db, "SELECT * FROM project_categories ORDER BY sort_order, name")
    categories = []
    for row in rows:
        item = S.serialize_project_category(db, row)
        item["all_project_count"] = db.execute(
            "SELECT COUNT(*) AS c FROM projects WHERE category_id = ?", (row["id"],)
        ).fetchone()["c"]
        categories.append(item)
    return jsonify({"categories": categories})


def _project_category_payload(data, row=None):
    def gv(key, default=None):
        return data[key] if key in data else (row.get(key) if row else default)

    return {
        "name": clean_str(gv("name", ""), 120),
        "slug_input": clean_str(gv("slug", ""), 180),
        "description": clean_multiline(gv("description", ""), 6000),
        "image_url": clean_str(gv("image_url", ""), 1200),
        "sort_order": gv("sort_order", 0),
        "is_published": clean_bool(gv("is_published", True)),
        "is_archived": clean_bool(gv("is_archived", False)),
    }


@admin_content_bp.post("/project-categories")
@admin_required
def admin_create_project_category():
    data = json_body()
    db = get_db()
    fields = _project_category_payload(data)
    errors: list[dict[str, str]] = []
    if len(fields["name"]) < 2:
        errors.append({"field": "name", "message": "Category name is required."})
    if fields["image_url"] and valid_url(fields["image_url"], allow_relative=True) is None:
        errors.append({"field": "image_url", "message": "Enter a valid image URL or /uploads/ path."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    cid = new_id()
    now = utcnow()
    slug = unique_slug(db, "project_categories", fields["slug_input"] or fields["name"])
    sort_order = clean_int(fields["sort_order"], 0, minimum=0, maximum=100000)
    if "sort_order" not in data:
        sort_order = fetch_one(db, "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM project_categories")["n"]
    db.execute(
        """INSERT INTO project_categories
           (id, name, slug, description, image_url, sort_order, is_published, is_archived, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (cid, fields["name"], slug, fields["description"], fields["image_url"], sort_order, 1 if fields["is_published"] else 0, 1 if fields["is_archived"] else 0, now, now),
    )
    after = snapshot_entity(db, "project_category", cid)
    record_revision(db, entity_type="project_category", entity_id=cid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Created portfolio category “{fields['name']}”")
    audit(db, "project_category.create", entity_type="project_category", entity_id=cid, summary=f"Created portfolio category “{fields['name']}”")
    db.commit()
    return jsonify({"category": after}), 201


@admin_content_bp.patch("/project-categories/<category_id>")
@admin_required
def admin_update_project_category(category_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "project_categories", category_id, "Project category")
    fields = _project_category_payload(data, row)
    errors: list[dict[str, str]] = []
    if len(fields["name"]) < 2:
        errors.append({"field": "name", "message": "Category name is required."})
    if fields["image_url"] and valid_url(fields["image_url"], allow_relative=True) is None:
        errors.append({"field": "image_url", "message": "Enter a valid image URL or /uploads/ path."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    slug = row["slug"]
    if "slug" in data and fields["slug_input"]:
        slug = unique_slug(db, "project_categories", fields["slug_input"], exclude_id=category_id)
    before = snapshot_entity(db, "project_category", category_id)
    db.execute(
        """UPDATE project_categories SET name=?, slug=?, description=?, image_url=?, sort_order=?,
           is_published=?, is_archived=?, updated_at=? WHERE id=?""",
        (fields["name"], slug, fields["description"], fields["image_url"],
         clean_int(fields["sort_order"], row.get("sort_order", 0), minimum=0, maximum=100000),
         1 if fields["is_published"] else 0, 1 if fields["is_archived"] else 0, utcnow(), category_id),
    )
    after = snapshot_entity(db, "project_category", category_id)
    record_revision(db, entity_type="project_category", entity_id=category_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated portfolio category “{fields['name']}”")
    audit(db, "project_category.update", entity_type="project_category", entity_id=category_id, summary=f"Updated portfolio category “{fields['name']}”")
    db.commit()
    return jsonify({"category": after})


@admin_content_bp.delete("/project-categories/<category_id>")
@admin_required
def admin_delete_project_category(category_id: str):
    db = get_db()
    row = _get_or_404(db, "project_categories", category_id, "Project category")
    count = db.execute("SELECT COUNT(*) AS c FROM projects WHERE category_id = ?", (category_id,)).fetchone()["c"]
    reassign_to = clean_str(request.args.get("reassign_to") or (request.get_json(silent=True) or {}).get("reassign_to"), 64)
    if count and not reassign_to:
        raise ApiError(
            f"This category contains {count} project(s). Choose a category to reassign them to first. No projects were deleted or changed.",
            409,
            [{"field": "reassign_to", "message": "Select another category to receive these projects."}],
        )
    if reassign_to:
        if reassign_to == category_id:
            raise ApiError("Projects cannot be reassigned to the category being deleted.", 422)
        target = fetch_one(db, "SELECT * FROM project_categories WHERE id = ?", (reassign_to,))
        if not target:
            raise ApiError("The reassignment category was not found.", 404)
        db.execute("UPDATE projects SET category_id = ?, updated_at = ? WHERE category_id = ?", (reassign_to, utcnow(), category_id))
        audit(db, "project_category.reassign", entity_type="project_category", entity_id=reassign_to, summary=f"Reassigned {count} project(s) from “{row['name']}” to “{target['name']}”")
    before = snapshot_entity(db, "project_category", category_id)
    db.execute("DELETE FROM project_categories WHERE id = ?", (category_id,))
    record_revision(db, entity_type="project_category", entity_id=category_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted portfolio category “{row['name']}”", label=row["name"])
    audit(db, "project_category.delete", entity_type="project_category", entity_id=category_id, summary=f"Deleted portfolio category “{row['name']}”")
    db.commit()
    return jsonify({"message": "Category deleted. No projects were deleted.", "reassigned": count})


@admin_content_bp.post("/project-categories/reorder")
@admin_required
def admin_reorder_project_categories():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of category ids.", 422)
    db = get_db()
    reorder_rows(db, "project_categories", ids)
    audit(db, "project_category.reorder", entity_type="project_category", summary="Reordered portfolio categories")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Technologies


@admin_content_bp.get("/technologies")
@admin_required
def admin_list_technologies():
    db = get_db()
    rows = fetch_all(db, "SELECT * FROM technologies ORDER BY sort_order, name")
    items = []
    for row in rows:
        data = S.serialize_technology(row)
        data["project_count"] = db.execute("SELECT COUNT(*) AS c FROM project_technologies WHERE technology_id = ?", (row["id"],)).fetchone()["c"]
        data["service_count"] = db.execute("SELECT COUNT(*) AS c FROM service_technologies WHERE technology_id = ?", (row["id"],)).fetchone()["c"]
        items.append(data)
    return jsonify({"technologies": items})


def _tech_payload(data, row=None):
    def gv(key, default=None):
        return data[key] if key in data else (row.get(key) if row else default)
    return {
        "name": clean_str(gv("name", ""), 100),
        "slug_input": clean_str(gv("slug", ""), 140),
        "category": clean_str(gv("category", ""), 80),
        "icon": clean_str(gv("icon", ""), 60),
        "color": clean_str(gv("color", ""), 30),
        "description": clean_multiline(gv("description", ""), 2000),
        "website_url": clean_str(gv("website_url", ""), 1000),
        "is_public": clean_bool(gv("is_public", True)),
        "sort_order": gv("sort_order", 0),
    }


@admin_content_bp.post("/technologies")
@admin_required
def admin_create_technology():
    data = json_body()
    db = get_db()
    fields = _tech_payload(data)
    errors: list[dict[str, str]] = []
    if len(fields["name"]) < 2:
        errors.append({"field": "name", "message": "Technology name is required."})
    if fields["website_url"] and valid_url(fields["website_url"]) is None:
        errors.append({"field": "website_url", "message": "Enter a valid http(s) URL."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    tid = new_id()
    now = utcnow()
    slug = unique_slug(db, "technologies", fields["slug_input"] or fields["name"])
    sort_order = clean_int(fields["sort_order"], 0, minimum=0, maximum=100000)
    if "sort_order" not in data:
        sort_order = fetch_one(db, "SELECT COALESCE(MAX(sort_order), -1) + 1 AS n FROM technologies")["n"]
    db.execute(
        """INSERT INTO technologies (id, name, slug, category, icon, color, description, website_url, is_public, sort_order, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (tid, fields["name"], slug, fields["category"], fields["icon"], fields["color"], fields["description"], fields["website_url"], 1 if fields["is_public"] else 0, sort_order, now, now),
    )
    after = snapshot_entity(db, "technology", tid)
    record_revision(db, entity_type="technology", entity_id=tid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Added technology “{fields['name']}”")
    audit(db, "technology.create", entity_type="technology", entity_id=tid, summary=f"Added technology “{fields['name']}”")
    db.commit()
    return jsonify({"technology": after}), 201


@admin_content_bp.patch("/technologies/<tech_id>")
@admin_required
def admin_update_technology(tech_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "technologies", tech_id, "Technology")
    fields = _tech_payload(data, row)
    errors: list[dict[str, str]] = []
    if len(fields["name"]) < 2:
        errors.append({"field": "name", "message": "Technology name is required."})
    if fields["website_url"] and valid_url(fields["website_url"]) is None:
        errors.append({"field": "website_url", "message": "Enter a valid http(s) URL."})
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    slug = row["slug"]
    if "slug" in data and fields["slug_input"]:
        slug = unique_slug(db, "technologies", fields["slug_input"], exclude_id=tech_id)
    before = snapshot_entity(db, "technology", tech_id)
    db.execute(
        """UPDATE technologies SET name=?, slug=?, category=?, icon=?, color=?, description=?, website_url=?,
           is_public=?, sort_order=?, updated_at=? WHERE id=?""",
        (fields["name"], slug, fields["category"], fields["icon"], fields["color"], fields["description"],
         fields["website_url"], 1 if fields["is_public"] else 0,
         clean_int(fields["sort_order"], row.get("sort_order", 0), minimum=0, maximum=100000), utcnow(), tech_id),
    )
    after = snapshot_entity(db, "technology", tech_id)
    record_revision(db, entity_type="technology", entity_id=tech_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated technology “{fields['name']}”")
    audit(db, "technology.update", entity_type="technology", entity_id=tech_id, summary=f"Updated technology “{fields['name']}”")
    db.commit()
    return jsonify({"technology": after})


@admin_content_bp.delete("/technologies/<tech_id>")
@admin_required
def admin_delete_technology(tech_id: str):
    db = get_db()
    row = _get_or_404(db, "technologies", tech_id, "Technology")
    project_uses = db.execute("SELECT COUNT(*) AS c FROM project_technologies WHERE technology_id = ?", (tech_id,)).fetchone()["c"]
    service_uses = db.execute("SELECT COUNT(*) AS c FROM service_technologies WHERE technology_id = ?", (tech_id,)).fetchone()["c"]
    if project_uses or service_uses:
        raise ApiError(f"This technology is assigned to {project_uses} project(s) and {service_uses} service(s). Remove those assignments first.", 409)
    before = snapshot_entity(db, "technology", tech_id)
    db.execute("DELETE FROM technologies WHERE id = ?", (tech_id,))
    record_revision(db, entity_type="technology", entity_id=tech_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted technology “{row['name']}”", label=row["name"])
    audit(db, "technology.delete", entity_type="technology", entity_id=tech_id, summary=f"Deleted technology “{row['name']}”")
    db.commit()
    return jsonify({"message": "Technology deleted."})


@admin_content_bp.post("/technologies/reorder")
@admin_required
def admin_reorder_technologies():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of technology ids.", 422)
    db = get_db()
    reorder_rows(db, "technologies", ids)
    audit(db, "technology.reorder", entity_type="technology", summary="Reordered technologies")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Testimonials


@admin_content_bp.get("/testimonials")
@admin_required
def admin_list_testimonials():
    db = get_db()
    rows = fetch_all(db, "SELECT * FROM testimonials ORDER BY sort_order, created_at DESC")
    return jsonify({"testimonials": [S.serialize_testimonial(db, r) for r in rows]})


def _testimonial_payload(data, row=None):
    def gv(key, default=None):
        return data[key] if key in data else (row.get(key) if row else default)
    return {
        "client_name": clean_str(gv("client_name", ""), 140),
        "client_role": clean_str(gv("client_role", ""), 140),
        "company": clean_str(gv("company", ""), 160),
        "quote": clean_multiline(gv("quote", ""), 4000),
        "project_id": clean_str(gv("project_id", ""), 64) or None,
        "avatar_url": clean_str(gv("avatar_url", ""), 1000),
        "is_approved": clean_bool(gv("is_approved", False)),
        "is_published": clean_bool(gv("is_published", False)),
        "is_archived": clean_bool(gv("is_archived", False)),
        "sort_order": gv("sort_order", 0),
    }


def _validate_testimonial(db, fields):
    errors: list[dict[str, str]] = []
    if len(fields["client_name"]) < 2:
        errors.append({"field": "client_name", "message": "Client name is required."})
    if len(fields["quote"]) < 20:
        errors.append({"field": "quote", "message": "Testimonial quote must be at least 20 characters."})
    if fields["project_id"] and not fetch_one(db, "SELECT id FROM projects WHERE id = ?", (fields["project_id"],)):
        errors.append({"field": "project_id", "message": "Selected project no longer exists."})
    if fields["avatar_url"] and valid_url(fields["avatar_url"], allow_relative=True) is None:
        errors.append({"field": "avatar_url", "message": "Enter a valid image URL or /uploads/ path."})
    if fields["is_published"] and not fields["is_approved"]:
        errors.append({"field": "is_approved", "message": "Approve the testimonial before publishing it."})
    return errors


@admin_content_bp.post("/testimonials")
@admin_required
def admin_create_testimonial():
    data = json_body()
    db = get_db()
    fields = _testimonial_payload(data)
    errors = _validate_testimonial(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    tid = new_id()
    now = utcnow()
    db.execute(
        """INSERT INTO testimonials (id, client_name, client_role, company, quote, project_id, avatar_url,
           is_approved, is_published, is_archived, sort_order, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (tid, fields["client_name"], fields["client_role"], fields["company"], fields["quote"], fields["project_id"],
         fields["avatar_url"], 1 if fields["is_approved"] else 0, 1 if fields["is_published"] else 0,
         1 if fields["is_archived"] else 0, clean_int(fields["sort_order"], 0, minimum=0, maximum=100000), now, now),
    )
    after = snapshot_entity(db, "testimonial", tid)
    record_revision(db, entity_type="testimonial", entity_id=tid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Added testimonial from {fields['client_name']}")
    audit(db, "testimonial.create", entity_type="testimonial", entity_id=tid, summary=f"Added testimonial from {fields['client_name']}")
    db.commit()
    return jsonify({"testimonial": S.serialize_testimonial(db, fetch_one(db, "SELECT * FROM testimonials WHERE id = ?", (tid,)))}), 201


@admin_content_bp.patch("/testimonials/<testimonial_id>")
@admin_required
def admin_update_testimonial(testimonial_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "testimonials", testimonial_id, "Testimonial")
    fields = _testimonial_payload(data, row)
    errors = _validate_testimonial(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    before = snapshot_entity(db, "testimonial", testimonial_id)
    db.execute(
        """UPDATE testimonials SET client_name=?, client_role=?, company=?, quote=?, project_id=?, avatar_url=?,
           is_approved=?, is_published=?, is_archived=?, sort_order=?, updated_at=? WHERE id=?""",
        (fields["client_name"], fields["client_role"], fields["company"], fields["quote"], fields["project_id"],
         fields["avatar_url"], 1 if fields["is_approved"] else 0, 1 if fields["is_published"] else 0,
         1 if fields["is_archived"] else 0, clean_int(fields["sort_order"], row.get("sort_order", 0), minimum=0, maximum=100000),
         utcnow(), testimonial_id),
    )
    after = snapshot_entity(db, "testimonial", testimonial_id)
    record_revision(db, entity_type="testimonial", entity_id=testimonial_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated testimonial from {fields['client_name']}")
    audit(db, "testimonial.update", entity_type="testimonial", entity_id=testimonial_id, summary=f"Updated testimonial from {fields['client_name']}")
    db.commit()
    return jsonify({"testimonial": S.serialize_testimonial(db, fetch_one(db, "SELECT * FROM testimonials WHERE id = ?", (testimonial_id,)))})


@admin_content_bp.delete("/testimonials/<testimonial_id>")
@admin_required
def admin_delete_testimonial(testimonial_id: str):
    db = get_db()
    row = _get_or_404(db, "testimonials", testimonial_id, "Testimonial")
    before = snapshot_entity(db, "testimonial", testimonial_id)
    db.execute("DELETE FROM testimonials WHERE id = ?", (testimonial_id,))
    record_revision(db, entity_type="testimonial", entity_id=testimonial_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted testimonial from {row['client_name']}", label=row["client_name"])
    audit(db, "testimonial.delete", entity_type="testimonial", entity_id=testimonial_id, summary=f"Deleted testimonial from {row['client_name']}")
    db.commit()
    return jsonify({"message": "Testimonial deleted."})


@admin_content_bp.post("/testimonials/reorder")
@admin_required
def admin_reorder_testimonials():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of testimonial ids.", 422)
    db = get_db()
    reorder_rows(db, "testimonials", ids)
    audit(db, "testimonial.reorder", entity_type="testimonial", summary="Reordered testimonials")
    db.commit()
    return jsonify({"message": "Order saved."})


# ================================================================ Projects


def _raw_project_existing(db, row: dict[str, Any]) -> dict[str, Any]:
    gallery = fetch_all(db, "SELECT * FROM project_gallery WHERE project_id = ? ORDER BY sort_order", (row["id"],))
    techs = fetch_all(db, "SELECT technology_id FROM project_technologies WHERE project_id = ?", (row["id"],))
    links = fetch_all(db, "SELECT * FROM project_links WHERE project_id = ? ORDER BY sort_order", (row["id"],))
    return {
        **row,
        "objectives": pj(row.get("objectives"), []),
        "features": pj(row.get("features"), []),
        "gallery": [{"media_id": g["media_id"], "caption": g.get("caption") or "", "alt_text": g.get("alt_text") or ""} for g in gallery],
        "technology_ids": [t["technology_id"] for t in techs],
        "links": [
            {"label": l["label"], "url": l["url"], "link_type": l["link_type"], "is_approved": bool(l["is_approved"])}
            for l in links
        ],
    }


def _project_payload(db, data: dict[str, Any], existing: dict[str, Any] | None = None) -> dict[str, Any]:
    def gv(key, default=None):
        if key in data:
            return data[key]
        if existing is not None:
            return existing.get(key)
        return default

    links_raw = gv("links", [])
    links: list[dict[str, Any]] = []
    if isinstance(links_raw, list):
        for link in links_raw[:30]:
            if not isinstance(link, dict):
                continue
            links.append(
                {
                    "label": clean_str(link.get("label"), 140),
                    "url": clean_str(link.get("url"), 1200),
                    "link_type": clean_str(link.get("link_type"), 20) or "other",
                    "is_approved": clean_bool(link.get("is_approved"), True),
                }
            )
    gallery_raw = gv("gallery", [])
    gallery: list[dict[str, Any]] = []
    if isinstance(gallery_raw, list):
        for item in gallery_raw[:60]:
            if not isinstance(item, dict):
                continue
            media_id = clean_str(item.get("media_id") or item.get("id"), 64)
            if media_id:
                gallery.append(
                    {
                        "media_id": media_id,
                        "caption": clean_str(item.get("caption"), 400),
                        "alt_text": clean_str(item.get("alt_text"), 300),
                    }
                )
    return {
        "title": clean_str(gv("title", ""), 180),
        "slug_input": clean_str(gv("slug", ""), 200),
        "category_id": clean_str(gv("category_id", ""), 64),
        "status": clean_str(gv("status", "completed"), 30) or "completed",
        "publication_state": clean_str(gv("publication_state", "draft"), 30) or "draft",
        "short_description": clean_str(gv("short_description", ""), 700),
        "overview": clean_multiline(gv("overview", ""), 12000),
        "objectives": clean_list(gv("objectives", []), max_items=30, max_len=400),
        "challenge": clean_multiline(gv("challenge", ""), 12000),
        "solution": clean_multiline(gv("solution", ""), 14000),
        "features": clean_features(gv("features", [])),
        "outcome": clean_multiline(gv("outcome", ""), 8000),
        "development_notes": clean_multiline(gv("development_notes", ""), 5000),
        "cover_media_id": clean_str(gv("cover_media_id", ""), 64) or None,
        "gallery": gallery,
        "technology_ids": clean_id_list(gv("technology_ids", [])),
        "links": links,
        "is_featured": clean_bool(gv("is_featured", False)),
        "working_hours": gv("working_hours", None),
        "hours_type": clean_str(gv("hours_type", "recorded"), 20) or "recorded",
        "calendar_days": gv("calendar_days", None),
        "start_date": clean_str(gv("start_date", ""), 20) or None,
        "completion_date": clean_str(gv("completion_date", ""), 20) or None,
    }


def _validate_project_payload(db, fields: dict[str, Any]) -> tuple[list[dict[str, str]], dict[str, Any]]:
    errors: list[dict[str, str]] = []
    out = dict(fields)
    if len(fields["title"]) < 2:
        errors.append({"field": "title", "message": "Project name is required."})
    if not fields["category_id"] or not fetch_one(db, "SELECT id FROM project_categories WHERE id = ?", (fields["category_id"],)):
        errors.append({"field": "category_id", "message": "Choose a valid project category."})
    if fields["status"] not in PROJECT_STATUSES:
        errors.append({"field": "status", "message": "Choose a valid project status."})
    if fields["publication_state"] not in PROJECT_STATES:
        errors.append({"field": "publication_state", "message": "Invalid publishing state."})
    if fields["hours_type"] not in ("recorded", "estimated"):
        errors.append({"field": "hours_type", "message": "Hours type must be recorded or estimated."})
    out["working_hours"] = clean_float(fields["working_hours"], minimum=0, maximum=1000000)
    if fields["working_hours"] not in (None, "") and out["working_hours"] is None:
        errors.append({"field": "working_hours", "message": "Working hours must be a positive number or left blank."})
    out["calendar_days"] = clean_int(fields["calendar_days"], None, minimum=0, maximum=36500)
    if fields["calendar_days"] not in (None, "") and out["calendar_days"] is None:
        errors.append({"field": "calendar_days", "message": "Calendar days must be a whole number of 0 or more, or left blank."})
    for field in ("start_date", "completion_date"):
        value = fields[field]
        if value and not DATE_RE.match(value):
            errors.append({"field": field, "message": "Use YYYY-MM-DD format or leave blank."})
    if fields["start_date"] and fields["completion_date"] and DATE_RE.match(fields["start_date"]) and DATE_RE.match(fields["completion_date"]):
        if fields["completion_date"] < fields["start_date"]:
            errors.append({"field": "completion_date", "message": "Completion date cannot be earlier than the start date."})
    if fields["cover_media_id"] and not fetch_one(db, "SELECT id FROM media_assets WHERE id = ?", (fields["cover_media_id"],)):
        errors.append({"field": "cover_media_id", "message": "The selected cover image no longer exists."})
    seen_media = set()
    for idx, item in enumerate(fields["gallery"]):
        if item["media_id"] in seen_media:
            errors.append({"field": "gallery", "message": "The same media item cannot be added to the gallery twice."})
            break
        seen_media.add(item["media_id"])
        if not fetch_one(db, "SELECT id FROM media_assets WHERE id = ?", (item["media_id"],)):
            errors.append({"field": "gallery", "message": "A gallery media item no longer exists."})
            break
    for tid in fields["technology_ids"]:
        if not fetch_one(db, "SELECT id FROM technologies WHERE id = ?", (tid,)):
            errors.append({"field": "technology_ids", "message": "A selected technology no longer exists."})
            break
    for idx, link in enumerate(fields["links"]):
        if not link["label"]:
            errors.append({"field": "links", "message": f"Link {idx + 1} needs a label."})
        if valid_url(link["url"]) in (None, ""):
            errors.append({"field": "links", "message": f"Link {idx + 1} needs a valid http(s) URL."})
        if link["link_type"] not in LINK_TYPES:
            errors.append({"field": "links", "message": f"Link {idx + 1} has an invalid type."})
    if fields["publication_state"] == "published":
        errors.extend(_publish_validation(fields))
    return errors, out


def _publish_validation(fields_or_row: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    def check(field: str, label: str, minimum: int) -> None:
        value = fields_or_row.get(field) or ""
        if len(str(value).strip()) < minimum:
            errors.append({"field": field, "message": f"{label} must be at least {minimum} characters before publishing."})

    check("title", "Project name", 2)
    check("category_id", "Category", 1)
    check("short_description", "Short description", 20)
    check("overview", "Overview", 30)
    check("challenge", "The Challenge", 20)
    check("solution", "Our Solution", 30)
    check("outcome", "Project Outcome", 20)
    features = fields_or_row.get("features") or []
    if not features:
        errors.append({"field": "features", "message": "Add at least one key feature before publishing."})
    return errors


def _apply_project_relations(db, project_id: str, fields: dict[str, Any]) -> None:
    db.execute("DELETE FROM project_gallery WHERE project_id = ?", (project_id,))
    for idx, item in enumerate(fields["gallery"]):
        db.execute(
            "INSERT INTO project_gallery (id, project_id, media_id, caption, alt_text, sort_order) VALUES (?, ?, ?, ?, ?, ?)",
            (new_id(), project_id, item["media_id"], item["caption"], item["alt_text"], idx),
        )
    db.execute("DELETE FROM project_technologies WHERE project_id = ?", (project_id,))
    for tid in fields["technology_ids"]:
        db.execute("INSERT OR IGNORE INTO project_technologies (project_id, technology_id) VALUES (?, ?)", (project_id, tid))
    db.execute("DELETE FROM project_links WHERE project_id = ?", (project_id,))
    for idx, link in enumerate(fields["links"]):
        db.execute(
            "INSERT INTO project_links (id, project_id, label, url, link_type, sort_order, is_approved) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (new_id(), project_id, link["label"], link["url"], link["link_type"], idx, 1 if link["is_approved"] else 0),
        )


def _insert_project(db, fields: dict[str, Any], user: dict[str, Any], *, slug_value: str | None = None) -> str:
    pid = new_id()
    now = utcnow()
    slug = unique_slug(db, "projects", slug_value or fields["slug_input"] or fields["title"])
    published = fields["publication_state"] == "published"
    db.execute(
        """INSERT INTO projects
           (id, category_id, title, slug, short_description, overview, objectives, challenge, solution, features,
            outcome, status, publication_state, is_featured, cover_media_id, working_hours, hours_type,
            calendar_days, start_date, completion_date, development_notes, created_by, updated_by, created_at,
            updated_at, published_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            pid, fields["category_id"], fields["title"], slug, fields["short_description"], fields["overview"],
            j(fields["objectives"]), fields["challenge"], fields["solution"], j(fields["features"]), fields["outcome"],
            fields["status"], fields["publication_state"], 1 if fields["is_featured"] else 0, fields["cover_media_id"],
            fields["working_hours"], fields["hours_type"], fields["calendar_days"], fields["start_date"],
            fields["completion_date"], fields["development_notes"], user["id"], user["id"], now, now,
            now if published else None,
        ),
    )
    _apply_project_relations(db, pid, fields)
    return pid


def _update_project_row(db, project_id: str, fields: dict[str, Any], user: dict[str, Any], existing: dict[str, Any]) -> None:
    now = utcnow()
    published = fields["publication_state"] == "published"
    published_at = existing.get("published_at")
    if published and not published_at:
        published_at = now
    db.execute(
        """UPDATE projects SET category_id=?, title=?, slug=?, short_description=?, overview=?, objectives=?,
           challenge=?, solution=?, features=?, outcome=?, status=?, publication_state=?, is_featured=?,
           cover_media_id=?, working_hours=?, hours_type=?, calendar_days=?, start_date=?, completion_date=?,
           development_notes=?, updated_by=?, updated_at=?, published_at=? WHERE id=?""",
        (
            fields["category_id"], fields["title"], fields["slug"], fields["short_description"], fields["overview"],
            j(fields["objectives"]), fields["challenge"], fields["solution"], j(fields["features"]), fields["outcome"],
            fields["status"], fields["publication_state"], 1 if fields["is_featured"] else 0, fields["cover_media_id"],
            fields["working_hours"], fields["hours_type"], fields["calendar_days"], fields["start_date"],
            fields["completion_date"], fields["development_notes"], user["id"], now, published_at, project_id,
        ),
    )
    _apply_project_relations(db, project_id, fields)


def _admin_project_serialized(db, project_id: str) -> dict[str, Any]:
    row = fetch_one(db, "SELECT * FROM projects WHERE id = ?", (project_id,))
    return S.serialize_project_detail(db, row, public_only=False)


@admin_content_bp.get("/projects")
@admin_required
def admin_list_projects():
    db = get_db()
    page, limit = pagination_args(request.args, default_limit=20, max_limit=100)
    q = clean_str(request.args.get("q"), 120)
    category_id = clean_str(request.args.get("category_id"), 64)
    state = clean_str(request.args.get("publication_state"), 30)
    status = clean_str(request.args.get("status"), 30)
    featured = request.args.get("featured")
    sort = clean_str(request.args.get("sort"), 20) or "updated"
    where = ["1=1"]
    params: list[Any] = []
    if q:
        like = f"%{q.replace('%', '').replace('_', '')}%"
        where.append("(title LIKE ? OR short_description LIKE ? OR slug LIKE ?)")
        params.extend([like] * 3)
    if category_id:
        where.append("category_id = ?")
        params.append(category_id)
    if state in PROJECT_STATES:
        where.append("publication_state = ?")
        params.append(state)
    if status in PROJECT_STATUSES:
        where.append("status = ?")
        params.append(status)
    if featured in ("0", "1"):
        where.append("is_featured = ?")
        params.append(int(featured))
    where_sql = " AND ".join(where)
    order_sql = {
        "created": "created_at DESC, rowid DESC",
        "title": "title COLLATE NOCASE ASC",
        "published": "published_at IS NULL, published_at DESC, updated_at DESC",
        "hours": "working_hours IS NULL, working_hours DESC",
        "updated": "updated_at DESC, rowid DESC",
    }.get(sort, "updated_at DESC, rowid DESC")
    total = db.execute(f"SELECT COUNT(*) AS c FROM projects WHERE {where_sql}", params).fetchone()["c"]
    rows = fetch_all(db, f"SELECT * FROM projects WHERE {where_sql} ORDER BY {order_sql} LIMIT ? OFFSET ?", params + [limit, (page - 1) * limit])
    counts = {r["publication_state"]: r["c"] for r in fetch_all(db, "SELECT publication_state, COUNT(*) AS c FROM projects GROUP BY publication_state")}
    return jsonify(
        {
            "projects": [S.serialize_project_summary(db, r) for r in rows],
            "total": total,
            "page": page,
            "page_size": limit,
            "pages": max(1, math.ceil(total / limit)),
            "counts": counts,
        }
    )


@admin_content_bp.post("/projects")
@admin_required
def admin_create_project():
    data = json_body()
    db = get_db()
    fields = _project_payload(db, data)
    errors, fields = _validate_project_payload(db, fields)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    pid = _insert_project(db, fields, g.admin_user)
    after = snapshot_entity(db, "project", pid)
    record_revision(db, entity_type="project", entity_id=pid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Created project “{fields['title']}”")
    audit(db, "project.create", entity_type="project", entity_id=pid, summary=f"Created project “{fields['title']}”")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, pid)}), 201


@admin_content_bp.get("/projects/<project_id>")
@admin_required
def admin_get_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    return jsonify({"project": S.serialize_project_detail(db, row, public_only=False)})


@admin_content_bp.patch("/projects/<project_id>")
@admin_required
def admin_update_project(project_id: str):
    data = json_body()
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    existing = _raw_project_existing(db, row)
    fields = _project_payload(db, data, existing)
    errors, fields = _validate_project_payload(db, fields)
    if not errors and fields["publication_state"] == "published":
        # If the request changes only publishing state, validate the merged existing content.
        pass
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    before = snapshot_entity(db, "project", project_id)
    if "slug" in data and fields["slug_input"]:
        fields["slug"] = unique_slug(db, "projects", fields["slug_input"], exclude_id=project_id)
    else:
        fields["slug"] = row["slug"]
    _update_project_row(db, project_id, fields, g.admin_user, row)
    after = snapshot_entity(db, "project", project_id)
    record_revision(db, entity_type="project", entity_id=project_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated project “{fields['title']}”")
    audit(db, "project.update", entity_type="project", entity_id=project_id, summary=f"Updated project “{fields['title']}”")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, project_id)})


def _set_project_state(db, row: dict[str, Any], new_state: str, summary: str, action: str) -> dict[str, Any]:
    project_id = row["id"]
    before = snapshot_entity(db, "project", project_id)
    now = utcnow()
    published_at = row.get("published_at")
    if new_state == "published" and not published_at:
        published_at = now
    db.execute(
        "UPDATE projects SET publication_state=?, published_at=?, updated_by=?, updated_at=? WHERE id=?",
        (new_state, published_at, g.admin_user["id"], now, project_id),
    )
    after = snapshot_entity(db, "project", project_id)
    record_revision(db, entity_type="project", entity_id=project_id, change_type=action, previous=before, current=after, user=g.admin_user, summary=summary, label=row["title"])
    audit(db, f"project.{action}", entity_type="project", entity_id=project_id, summary=summary)
    return after


def _validate_existing_for_publish(db, row: dict[str, Any]) -> list[dict[str, str]]:
    existing = _raw_project_existing(db, row)
    return _publish_validation({**row, **existing})


@admin_content_bp.post("/projects/<project_id>/publish")
@admin_required
def admin_publish_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    if row["publication_state"] == "archived":
        raise ApiError("Restore the project from the archive before publishing it.", 409)
    errors = _validate_existing_for_publish(db, row)
    if errors:
        raise ApiError("This project is not ready to publish yet.", 422, errors)
    if row["publication_state"] == "published":
        return jsonify({"project": _admin_project_serialized(db, project_id), "message": "Project is already published."})
    _set_project_state(db, row, "published", f"Published project “{row['title']}”", "publish")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, project_id), "message": "Project published."})


@admin_content_bp.post("/projects/<project_id>/unpublish")
@admin_required
def admin_unpublish_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    if row["publication_state"] == "archived":
        raise ApiError("Archived projects are already hidden from the public website.", 409)
    _set_project_state(db, row, "unpublished", f"Unpublished project “{row['title']}”", "unpublish")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, project_id), "message": "Project unpublished. It is no longer publicly visible."})


@admin_content_bp.post("/projects/<project_id>/archive")
@admin_required
def admin_archive_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    _set_project_state(db, row, "archived", f"Archived project “{row['title']}”", "archive")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, project_id), "message": "Project archived."})


@admin_content_bp.post("/projects/<project_id>/restore")
@admin_required
def admin_restore_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    if row["publication_state"] != "archived":
        raise ApiError("Only archived projects need to be restored.", 409)
    _set_project_state(db, row, "draft", f"Restored project “{row['title']}” from archive as a draft", "restore")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, project_id), "message": "Project restored as a draft. Review it before publishing."})


@admin_content_bp.post("/projects/<project_id>/duplicate")
@admin_required
def admin_duplicate_project(project_id: str):
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    existing = _raw_project_existing(db, row)
    fields = _project_payload(db, existing, existing)
    fields["title"] = f"{row['title']} (Copy)"[:180]
    fields["publication_state"] = "draft"
    fields["is_featured"] = False
    errors, fields = _validate_project_payload(db, fields)
    if errors:
        raise ApiError("The project could not be duplicated because some referenced items are missing.", 422, errors)
    new_project_id = _insert_project(db, fields, g.admin_user, slug_value=f"{row['slug']}-copy")
    after = snapshot_entity(db, "project", new_project_id)
    record_revision(db, entity_type="project", entity_id=new_project_id, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Duplicated project “{row['title']}” as a draft")
    audit(db, "project.duplicate", entity_type="project", entity_id=new_project_id, summary=f"Duplicated project “{row['title']}”")
    db.commit()
    return jsonify({"project": _admin_project_serialized(db, new_project_id)}), 201


@admin_content_bp.delete("/projects/<project_id>")
@admin_required
def admin_delete_project(project_id: str):
    if request.args.get("confirm") != "true":
        raise ApiError("Confirm permanent deletion with ?confirm=true.", 400)
    db = get_db()
    row = _get_or_404(db, "projects", project_id, "Project")
    before = snapshot_entity(db, "project", project_id)
    db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    record_revision(db, entity_type="project", entity_id=project_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted project “{row['title']}”", label=row["title"])
    audit(db, "project.delete", entity_type="project", entity_id=project_id, summary=f"Deleted project “{row['title']}”")
    db.commit()
    return jsonify({"message": "Project deleted. Its revision history has been kept."})


@admin_content_bp.post("/projects/bulk")
@admin_required
def admin_bulk_projects():
    data = json_body()
    action = clean_str(data.get("action"), 30)
    ids = clean_id_list(data.get("ids"))
    if action not in ("publish", "unpublish", "archive", "restore", "delete"):
        raise ApiError("Unsupported bulk action.", 422)
    if not ids:
        raise ApiError("Select at least one project.", 422)
    if action == "delete" and not clean_bool(data.get("confirm"), False):
        raise ApiError("Confirm bulk deletion before continuing.", 400)
    db = get_db()
    updated = 0
    failed: list[dict[str, Any]] = []
    for project_id in ids:
        row = fetch_one(db, "SELECT * FROM projects WHERE id = ?", (project_id,))
        if not row:
            failed.append({"id": project_id, "title": "Unknown project", "reason": "Project not found."})
            continue
        try:
            if action == "publish":
                if row["publication_state"] == "archived":
                    raise ApiError("Restore the project from the archive first.", 409)
                errors = _validate_existing_for_publish(db, row)
                if errors:
                    raise ApiError(errors[0]["message"], 422)
                if row["publication_state"] != "published":
                    _set_project_state(db, row, "published", f"Published project “{row['title']}” (bulk action)", "publish")
                    updated += 1
            elif action == "unpublish":
                if row["publication_state"] == "published":
                    _set_project_state(db, row, "unpublished", f"Unpublished project “{row['title']}” (bulk action)", "unpublish")
                    updated += 1
            elif action == "archive":
                _set_project_state(db, row, "archived", f"Archived project “{row['title']}” (bulk action)", "archive")
                updated += 1
            elif action == "restore":
                if row["publication_state"] == "archived":
                    _set_project_state(db, row, "draft", f"Restored project “{row['title']}” as a draft (bulk action)", "restore")
                    updated += 1
            elif action == "delete":
                before = snapshot_entity(db, "project", project_id)
                db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
                record_revision(db, entity_type="project", entity_id=project_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Deleted project “{row['title']}” (bulk action)", label=row["title"])
                audit(db, "project.delete", entity_type="project", entity_id=project_id, summary=f"Deleted project “{row['title']}” (bulk action)")
                updated += 1
            db.commit()
        except ApiError as exc:
            db.rollback()
            failed.append({"id": project_id, "title": row["title"], "reason": exc.message})
    db.commit()
    return jsonify({"updated": updated, "failed": failed, "message": f"{updated} project(s) updated." + (f" {len(failed)} failed." if failed else "")})
