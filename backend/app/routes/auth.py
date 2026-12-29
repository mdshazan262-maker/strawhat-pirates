from __future__ import annotations

from datetime import datetime, timezone
from functools import wraps
from typing import Any, Callable

import jwt
from flask import Blueprint, current_app, g, jsonify, make_response, request

from app.db import fetch_one, get_db, iso_after, new_id, parse_iso, utcnow
from app.errors import ApiError, clean_str, valid_email
from app.rate_limit import client_ip, limit
from app.revisions import log_activity
from app.security import (
    create_access_token,
    decode_access_token,
    generate_token,
    hash_password,
    hash_token,
    verify_password,
)

auth_bp = Blueprint("auth", __name__)
REFRESH_COOKIE = "sp_refresh_token"


def public_user(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "last_login_at": row.get("last_login_at"),
        "created_at": row.get("created_at"),
        "has_password": bool(row.get("password_set", 1)),
        "google_linked": bool(row.get("google_sub")),
    }


def _cookie_path() -> str:
    return f"{request.path.split('/api/v1')[0] if False else ''}/api/v1/auth"


def _set_refresh_cookie(response, raw_token: str):
    cfg = current_app.config
    response.set_cookie(
        REFRESH_COOKIE,
        raw_token,
        max_age=int(cfg["REFRESH_TOKEN_EXPIRE_DAYS"]) * 86400,
        httponly=True,
        secure=bool(cfg["COOKIE_SECURE"]),
        samesite="Lax",
        path="/api/v1/auth",
    )
    return response


def _clear_refresh_cookie(response):
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    return response


def _check_origin() -> None:
    origin = request.headers.get("Origin")
    if not origin or origin in current_app.config["CORS_ORIGINS"]:
        return
    # In local development the Vite dev server may be opened through a LAN address
    # (for testing on a phone). Allow private-network origins outside production only.
    if current_app.config.get("APP_ENV") != "production":
        import re

        if re.match(
            r"^https?://(localhost|127\.0\.0\.1|\[::1\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$",
            origin,
        ):
            return
    raise ApiError("Request origin is not allowed.", 403)


def _issue_session(db, user: dict[str, Any], response):
    raw_refresh = generate_token()
    session_id = new_id()
    now = utcnow()
    expires = iso_after(days=int(current_app.config["REFRESH_TOKEN_EXPIRE_DAYS"]))
    db.execute(
        """
        INSERT INTO admin_sessions
            (id, user_id, refresh_token_hash, user_agent, ip_address, expires_at, revoked_at, last_used_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)
        """,
        (
            session_id, user["id"], hash_token(raw_refresh),
            (request.headers.get("User-Agent") or "")[:300], client_ip(),
            expires, now, now,
        ),
    )
    access = create_access_token(user["id"], user["role"], session_id)
    _set_refresh_cookie(response, raw_refresh)
    return access, session_id


def _bearer_token() -> str:
    header = request.headers.get("Authorization", "")
    if not header.lower().startswith("bearer "):
        return ""
    return header[7:].strip()


def resolve_admin_from_request() -> dict[str, Any] | None:
    token = _bearer_token()
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise ApiError("Your session has expired. Please sign in again.", 401)
    except jwt.InvalidTokenError:
        raise ApiError("Invalid authentication token.", 401)
    session = fetch_one(
        db := get_db(),
        "SELECT * FROM admin_sessions WHERE id = ? AND user_id = ?",
        (payload.get("sid"), payload.get("sub")),
    )
    if not session or session.get("revoked_at"):
        raise ApiError("Session is no longer valid. Please sign in again.", 401)
    expires = parse_iso(session["expires_at"])
    if not expires or expires <= datetime.now(timezone.utc):
        raise ApiError("Session has expired. Please sign in again.", 401)
    user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (session["user_id"],))
    if not user or not user["is_active"]:
        raise ApiError("This administrator account is inactive.", 401)
    g.admin_session = session
    g.admin_user = user
    return user


def admin_required(fn: Callable):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = resolve_admin_from_request()
        if not user:
            raise ApiError("Authentication required.", 401)
        return fn(*args, **kwargs)

    return wrapper


@auth_bp.post("/login")
def login():
    limit("auth-login", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]), 60)
    _check_origin()
    data = request.get_json(silent=True) or {}
    email = clean_str(data.get("email"), 254).lower()
    password = str(data.get("password") or "")
    if not email or not password:
        raise ApiError("Email and password are required.", 422)
    db = get_db()
    user = fetch_one(db, "SELECT * FROM admin_users WHERE email = ?", (email,))
    if not user or not verify_password(password, user["password_hash"]):
        raise ApiError("Invalid email or password.", 401)
    if not user["is_active"]:
        raise ApiError("This administrator account has been deactivated.", 403)
    response = make_response()
    access, session_id = _issue_session(db, user, response)
    now = utcnow()
    db.execute("UPDATE admin_users SET last_login_at = ?, updated_at = ? WHERE id = ?", (now, now, user["id"]))
    log_activity(
        db,
        user=user,
        action="auth.login",
        entity_type="admin_user",
        entity_id=user["id"],
        summary="Signed in to the admin dashboard",
        ip_address=client_ip(),
    )
    db.commit()
    body = {
        "access_token": access,
        "expires_in": int(current_app.config["ACCESS_TOKEN_EXPIRE_MINUTES"]) * 60,
        "user": public_user({**user, "last_login_at": now}),
    }
    response.set_data(jsonify(body).get_data())
    response.mimetype = "application/json"
    return response


@auth_bp.post("/refresh")
def refresh():
    limit("auth-refresh", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]) * 2, 60)
    _check_origin()
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise ApiError("Refresh token missing.", 401)
    db = get_db()
    session = fetch_one(db, "SELECT * FROM admin_sessions WHERE refresh_token_hash = ?", (hash_token(raw),))
    if not session or session.get("revoked_at"):
        resp = make_response(jsonify({"detail": "Session is invalid or revoked."}), 401)
        return _clear_refresh_cookie(resp)
    expires = parse_iso(session["expires_at"])
    if not expires or expires <= datetime.now(timezone.utc):
        resp = make_response(jsonify({"detail": "Session expired. Please sign in again."}), 401)
        return _clear_refresh_cookie(resp)
    user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (session["user_id"],))
    if not user or not user["is_active"]:
        resp = make_response(jsonify({"detail": "Account unavailable."}), 401)
        return _clear_refresh_cookie(resp)
    new_raw = generate_token()
    db.execute(
        "UPDATE admin_sessions SET refresh_token_hash = ?, last_used_at = ?, expires_at = ? WHERE id = ?",
        (hash_token(new_raw), utcnow(), iso_after(days=int(current_app.config["REFRESH_TOKEN_EXPIRE_DAYS"])), session["id"]),
    )
    db.commit()
    access = create_access_token(user["id"], user["role"], session["id"])
    resp = make_response(
        jsonify(
            {
                "access_token": access,
                "expires_in": int(current_app.config["ACCESS_TOKEN_EXPIRE_MINUTES"]) * 60,
                "user": public_user(user),
            }
        )
    )
    return _set_refresh_cookie(resp, new_raw)


@auth_bp.post("/logout")
def logout():
    _check_origin()
    raw = request.cookies.get(REFRESH_COOKIE)
    db = get_db()
    if raw:
        session = fetch_one(db, "SELECT * FROM admin_sessions WHERE refresh_token_hash = ?", (hash_token(raw),))
        if session and not session.get("revoked_at"):
            db.execute("UPDATE admin_sessions SET revoked_at = ? WHERE id = ?", (utcnow(), session["id"]))
            user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (session["user_id"],))
            log_activity(db, user=user, action="auth.logout", entity_type="admin_user", entity_id=session["user_id"], summary="Signed out")
            db.commit()
    resp = make_response(jsonify({"message": "Signed out successfully."}))
    return _clear_refresh_cookie(resp)


@auth_bp.get("/me")
@admin_required
def me():
    return jsonify({"user": public_user(g.admin_user)})


@auth_bp.patch("/me")
@admin_required
def update_me():
    data = request.get_json(silent=True) or {}
    db = get_db()
    user = g.admin_user
    full_name = clean_str(data.get("full_name", user["full_name"]), 120)
    email = valid_email(data.get("email", user["email"]))
    if not full_name:
        raise ApiError("Full name is required.", 422)
    if not email:
        raise ApiError("Enter a valid email address.", 422)
    if email != user["email"]:
        current_password = str(data.get("current_password") or "")
        if not verify_password(current_password, user["password_hash"]):
            raise ApiError("Enter your current password to change your sign-in email.", 422)
        existing = fetch_one(db, "SELECT id FROM admin_users WHERE email = ? AND id != ?", (email, user["id"]))
        if existing:
            raise ApiError("An administrator with this email already exists.", 409)
    db.execute(
        "UPDATE admin_users SET full_name = ?, email = ?, updated_at = ? WHERE id = ?",
        (full_name, email, utcnow(), user["id"]),
    )
    log_activity(db, user=user, action="auth.profile_update", entity_type="admin_user", entity_id=user["id"], summary="Updated own profile")
    db.commit()
    updated = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (user["id"],))
    return jsonify({"user": public_user(updated)})


@auth_bp.post("/change-password")
@admin_required
def change_password():
    data = request.get_json(silent=True) or {}
    current_password = str(data.get("current_password") or "")
    new_password = str(data.get("new_password") or "")
    if not verify_password(current_password, g.admin_user["password_hash"]):
        raise ApiError("Current password is incorrect.", 422)
    if len(new_password) < 10:
        raise ApiError("New password must be at least 10 characters long.", 422)
    if new_password == current_password:
        raise ApiError("New password must be different from the current password.", 422)
    db = get_db()
    db.execute(
        "UPDATE admin_users SET password_hash = ?, updated_at = ? WHERE id = ?",
        (hash_password(new_password), utcnow(), g.admin_user["id"]),
    )
    # Revoke every other session while keeping the current one alive.
    db.execute(
        "UPDATE admin_sessions SET revoked_at = ? WHERE user_id = ? AND id != ? AND revoked_at IS NULL",
        (utcnow(), g.admin_user["id"], g.admin_session["id"]),
    )
    log_activity(db, user=g.admin_user, action="auth.password_change", entity_type="admin_user", entity_id=g.admin_user["id"], summary="Changed account password")
    db.commit()
    return jsonify({"message": "Password updated. Other sessions have been signed out."})
