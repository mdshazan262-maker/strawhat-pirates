from __future__ import annotations

from typing import Any

from flask import g, request

from app.db import utcnow
from app.errors import ApiError
from app.rate_limit import client_ip
from app.revisions import log_activity


def json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A JSON request body is required.", 400)
    return data


def audit(
    db,
    action: str,
    *,
    entity_type: str = "",
    entity_id: str = "",
    summary: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    log_activity(
        db,
        user=g.admin_user,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
        metadata=metadata,
        ip_address=client_ip(),
    )


def admin_summary(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
        "last_login_at": user.get("last_login_at"),
        "created_at": user.get("created_at"),
        "updated_at": user.get("updated_at"),
        "has_password": bool(user.get("password_set", 1)),
        "google_linked": bool(user.get("google_sub")),
    }


def reorder_rows(db, table: str, ids: list[str]) -> int:
    allowed = {
        "service_categories",
        "services",
        "combo_packages",
        "project_categories",
        "technologies",
        "testimonials",
    }
    if table not in allowed:
        raise ApiError("Unsupported reorder target.", 400)
    updated = 0
    now = utcnow()
    for index, item_id in enumerate(ids):
        if table == "testimonials":
            cur = db.execute(
                f"UPDATE {table} SET sort_order = ?, updated_at = ? WHERE id = ?", (index, now, item_id)
            )
        else:
            cur = db.execute(
                f"UPDATE {table} SET sort_order = ?, updated_at = ? WHERE id = ?", (index, now, item_id)
            )
        updated += cur.rowcount
    return updated
