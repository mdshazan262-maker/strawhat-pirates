from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from flask import Blueprint, current_app, jsonify, make_response, redirect, request

from app.db import fetch_one, get_db, iso_after, new_id, parse_iso, utcnow
from app.errors import ApiError, clean_str, valid_email
from app.rate_limit import client_ip, limit
from app.revisions import log_activity
from app.routes.auth import _check_origin, _issue_session, public_user
from app.security import generate_token, hash_password, hash_token

google_bp = Blueprint("google_auth", __name__)
GOOGLE_STATE_COOKIE = "sp_google_state"
STATE_COOKIE_PATH = "/api/v1/auth/google"
GOOGLE_STATE_TTL_SECONDS = 600
GOOGLE_TICKET_TTL_SECONDS = 600


def _safe_next(raw: Any) -> str:
    value = str(raw or "").strip()
    if not value.startswith("/") or value.startswith("//") or "\\" in value or len(value) > 180:
        return "/admin"
    if any(ch in value for ch in ("\r", "\n")):
        return "/admin"
    return value


def _frontend_url(path: str) -> str:
    return f"{current_app.config['PUBLIC_SITE_URL'].rstrip('/')}{path}"


def _login_error_url(code: str, next_path: str = "/admin") -> str:
    if next_path == "/":
        return _frontend_url(f"/?google_error={quote(code)}")
    return _frontend_url(f"/admin/login?google_error={quote(code)}")


def _google_configured() -> bool:
    cfg = current_app.config
    return bool(
        str(cfg.get("GOOGLE_CLIENT_ID") or "").strip()
        and str(cfg.get("GOOGLE_CLIENT_SECRET") or "").strip()
    )


def _exchange_google_code(code: str) -> dict[str, Any]:
    cfg = current_app.config
    response = httpx.post(
        cfg["GOOGLE_TOKEN_URL"],
        data={
            "code": code,
            "client_id": cfg["GOOGLE_CLIENT_ID"],
            "client_secret": cfg["GOOGLE_CLIENT_SECRET"],
            "redirect_uri": cfg["GOOGLE_REDIRECT_URI"],
            "grant_type": "authorization_code",
        },
        headers={"Accept": "application/json"},
        timeout=15.0,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Invalid Google token response")
    return data


def _fetch_google_user(access_token: str) -> dict[str, Any]:
    response = httpx.get(
        current_app.config["GOOGLE_USERINFO_URL"],
        headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        timeout=15.0,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Invalid Google profile response")
    return data


def _redirect_to_frontend(url: str):
    response = redirect(url)
    response.delete_cookie(GOOGLE_STATE_COOKIE, path=STATE_COOKIE_PATH)
    return response


@google_bp.get("/status")
def status():
    return jsonify({"enabled": _google_configured()})


@google_bp.get("/start")
def start():
    limit("auth-google-start", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]), 60)
    next_path = _safe_next(request.args.get("next"))
    if not _google_configured():
        return _redirect_to_frontend(_login_error_url("not_configured", next_path))

    cfg = current_app.config
    db = get_db()
    state = generate_token()
    now = utcnow()
    db.execute("DELETE FROM google_auth_states WHERE expires_at <= ?", (now,))
    db.execute(
        "INSERT INTO google_auth_states (state, next_path, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (hash_token(state), next_path, now, iso_after(seconds=GOOGLE_STATE_TTL_SECONDS)),
    )
    db.commit()

    params = {
        "client_id": cfg["GOOGLE_CLIENT_ID"],
        "redirect_uri": cfg["GOOGLE_REDIRECT_URI"],
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
        "include_granted_scopes": "true",
    }
    auth_url = cfg["GOOGLE_AUTH_URL"]
    separator = "&" if "?" in auth_url else "?"
    response = redirect(f"{auth_url}{separator}{urlencode(params)}")
    response.set_cookie(
        GOOGLE_STATE_COOKIE,
        state,
        max_age=GOOGLE_STATE_TTL_SECONDS,
        httponly=True,
        secure=bool(cfg["COOKIE_SECURE"]),
        samesite="Lax",
        path=STATE_COOKIE_PATH,
    )
    return response


@google_bp.get("/callback")
def callback():
    limit("auth-google-callback", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]) * 2, 60)
    db = get_db()
    state = clean_str(request.args.get("state"), 512)
    code = clean_str(request.args.get("code"), 4096)
    error = clean_str(request.args.get("error"), 100)
    cookie_state = request.cookies.get(GOOGLE_STATE_COOKIE) or ""
    state_row = (
        fetch_one(db, "SELECT * FROM google_auth_states WHERE state = ?", (hash_token(state),))
        if state
        else None
    )
    next_path = _safe_next(state_row["next_path"]) if state_row else "/admin"

    def fail(error_code: str):
        return _redirect_to_frontend(_login_error_url(error_code, next_path))

    if error:
        if state_row:
            db.execute("DELETE FROM google_auth_states WHERE state = ?", (state_row["state"],))
            db.commit()
        return fail("access_denied" if error == "access_denied" else "google_error")

    if (
        not state
        or not cookie_state
        or not state_row
        or not secrets.compare_digest(cookie_state, state)
    ):
        return fail("invalid_state")

    expires = parse_iso(state_row["expires_at"])
    if not expires or expires <= datetime.now(timezone.utc):
        db.execute("DELETE FROM google_auth_states WHERE state = ?", (state_row["state"],))
        db.commit()
        return fail("invalid_state")

    db.execute("DELETE FROM google_auth_states WHERE state = ?", (state_row["state"],))
    db.commit()

    if not code:
        return fail("google_error")
    if not _google_configured():
        return fail("not_configured")

    try:
        token_data = _exchange_google_code(code)
        access_token = str(token_data.get("access_token") or "")
        if not access_token:
            raise ValueError("Missing access token from Google")
        info = _fetch_google_user(access_token)
    except Exception:
        current_app.logger.exception("Google OAuth exchange failed")
        return fail("exchange_failed")

    sub = clean_str(info.get("sub"), 255)
    email = valid_email(info.get("email"))
    verified = info.get("email_verified")
    if verified is False or str(verified).strip().lower() == "false":
        return fail("email_unverified")
    if not sub or not email:
        return fail("exchange_failed")
    email = email.lower()

    cfg = current_app.config
    allowed_emails = {str(item).strip().lower() for item in (cfg.get("GOOGLE_ALLOWED_EMAILS") or []) if str(item).strip()}
    allowed_domains = {str(item).strip().lower().lstrip("@") for item in (cfg.get("GOOGLE_ALLOWED_DOMAINS") or []) if str(item).strip()}
    if allowed_emails and email not in allowed_emails:
        return fail("not_allowed")
    if allowed_domains and email.rsplit("@", 1)[-1] not in allowed_domains:
        return fail("not_allowed")

    now = utcnow()
    user = fetch_one(db, "SELECT * FROM admin_users WHERE google_sub = ?", (sub,))
    if not user:
        user = fetch_one(db, "SELECT * FROM admin_users WHERE lower(email) = ?", (email,))
    if user:
        if user.get("google_sub") and user["google_sub"] != sub:
            return fail("account_conflict")
        if not user["is_active"]:
            return fail("account_inactive")
        if not user.get("google_sub"):
            db.execute(
                "UPDATE admin_users SET google_sub = ?, updated_at = ? WHERE id = ?",
                (sub, now, user["id"]),
            )
            log_activity(
                db,
                user=user,
                action="auth.google_link",
                entity_type="admin_user",
                entity_id=user["id"],
                summary="Linked Google sign-in to the account",
                ip_address=client_ip(),
            )
            user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (user["id"],))
    else:
        if not bool(cfg.get("GOOGLE_SIGNUP_ENABLED", True)):
            return fail("signup_disabled")
        uid = new_id()
        full_name = clean_str(info.get("name"), 120)
        if len(full_name) < 2:
            full_name = clean_str(email.split("@", 1)[0], 120) or "Google User"
        # Store an unusable random hash until the user chooses their own password.
        db.execute(
            """
            INSERT INTO admin_users
                (id, email, full_name, password_hash, role, is_active, password_set, google_sub, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'admin', 1, 0, ?, ?, ?)
            """,
            (uid, email, full_name, hash_password(generate_token()), sub, now, now),
        )
        user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (uid,))
        log_activity(
            db,
            user=user,
            action="auth.google_register",
            entity_type="admin_user",
            entity_id=uid,
            summary="Created account with Google sign-in",
            ip_address=client_ip(),
        )

    purpose = "login" if int(user.get("password_set", 1) or 0) else "set_password"
    raw_ticket = generate_token()
    db.execute("DELETE FROM google_auth_tickets WHERE expires_at <= ?", (now,))
    db.execute(
        """
        INSERT INTO google_auth_tickets
            (id, user_id, ticket_hash, purpose, next_path, expires_at, used_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, NULL, ?)
        """,
        (
            new_id(),
            user["id"],
            hash_token(raw_ticket),
            purpose,
            next_path,
            iso_after(seconds=GOOGLE_TICKET_TTL_SECONDS),
            now,
        ),
    )
    db.commit()

    return _redirect_to_frontend(_frontend_url(f"/auth/google/callback?ticket={quote(raw_ticket)}"))


def _load_ticket(db, raw_ticket: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str]:
    ticket = fetch_one(
        db,
        "SELECT * FROM google_auth_tickets WHERE ticket_hash = ?",
        (hash_token(raw_ticket),),
    )
    expires = parse_iso(ticket["expires_at"]) if ticket else None
    if not ticket or ticket.get("used_at") or not expires or expires <= datetime.now(timezone.utc):
        return None, None, "This Google sign-in link is invalid or has expired. Please try again."
    user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (ticket["user_id"],))
    if not user or not user["is_active"]:
        return ticket, user, "This account is inactive or unavailable."
    return ticket, user, ""


@google_bp.post("/exchange")
def exchange():
    limit("auth-google-exchange", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]) * 2, 60)
    _check_origin()
    data = request.get_json(silent=True) or {}
    raw_ticket = clean_str(data.get("ticket"), 512)
    if not raw_ticket:
        raise ApiError("Google sign-in ticket is required.", 422)
    db = get_db()
    ticket, user, error = _load_ticket(db, raw_ticket)
    if not ticket or not user:
        raise ApiError(error or "This Google sign-in link is invalid.", 401)
    if not user["is_active"]:
        raise ApiError("This account is inactive or unavailable.", 403)

    if not int(user.get("password_set", 1) or 0):
        return jsonify(
            {
                "status": "set_password",
                "email": user["email"],
                "full_name": user["full_name"],
                "next": ticket["next_path"],
            }
        )

    now = utcnow()
    db.execute("UPDATE google_auth_tickets SET used_at = ? WHERE id = ?", (now, ticket["id"]))
    response = make_response()
    access, _session_id = _issue_session(db, user, response)
    db.execute(
        "UPDATE admin_users SET last_login_at = ?, updated_at = ? WHERE id = ?",
        (now, now, user["id"]),
    )
    log_activity(
        db,
        user=user,
        action="auth.google_login",
        entity_type="admin_user",
        entity_id=user["id"],
        summary="Signed in with Google",
        ip_address=client_ip(),
    )
    db.commit()
    body = {
        "status": "signed_in",
        "access_token": access,
        "expires_in": int(current_app.config["ACCESS_TOKEN_EXPIRE_MINUTES"]) * 60,
        "user": public_user({**user, "last_login_at": now}),
        "next": ticket["next_path"],
    }
    response.set_data(jsonify(body).get_data())
    response.mimetype = "application/json"
    return response


@google_bp.post("/complete")
def complete():
    limit("auth-google-complete", int(current_app.config["RATE_LIMIT_AUTH_PER_MIN"]) * 2, 60)
    _check_origin()
    data = request.get_json(silent=True) or {}
    raw_ticket = clean_str(data.get("ticket"), 512)
    password = str(data.get("password") or "")
    if not raw_ticket:
        raise ApiError("Google sign-in ticket is required.", 422)
    if len(password) < 10:
        raise ApiError("Password must be at least 10 characters long.", 422)
    db = get_db()
    ticket, user, error = _load_ticket(db, raw_ticket)
    if not ticket or not user:
        raise ApiError(error or "This Google sign-in link is invalid.", 401)
    if ticket["purpose"] != "set_password":
        raise ApiError("This account already has a password. Please sign in with Google again.", 409)
    if not user["is_active"]:
        raise ApiError("This account is inactive or unavailable.", 403)

    now = utcnow()
    db.execute(
        "UPDATE admin_users SET password_hash = ?, password_set = 1, updated_at = ? WHERE id = ?",
        (hash_password(password), now, user["id"]),
    )
    db.execute("UPDATE google_auth_tickets SET used_at = ? WHERE id = ?", (now, ticket["id"]))
    response = make_response()
    access, _session_id = _issue_session(db, user, response)
    db.execute(
        "UPDATE admin_users SET last_login_at = ? WHERE id = ?",
        (now, user["id"]),
    )
    log_activity(
        db,
        user=user,
        action="auth.google_password_set",
        entity_type="admin_user",
        entity_id=user["id"],
        summary="Set a password after signing in with Google",
        ip_address=client_ip(),
    )
    db.commit()
    updated = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (user["id"],))
    body = {
        "status": "signed_in",
        "access_token": access,
        "expires_in": int(current_app.config["ACCESS_TOKEN_EXPIRE_MINUTES"]) * 60,
        "user": public_user(updated),
        "next": ticket["next_path"],
    }
    response.set_data(jsonify(body).get_data())
    response.mimetype = "application/json"
    return response
