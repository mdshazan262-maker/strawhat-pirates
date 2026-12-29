from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from flask import Blueprint, current_app, g, jsonify, redirect, request

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, iso_after, new_id, parse_iso, utcnow
from app.errors import ApiError, clean_bool, clean_id_list, clean_str, valid_url
from app.revisions import record_revision, snapshot_entity
from app.routes.admin_common import audit, json_body
from app.routes.auth import admin_required
from app.security import decrypt_secret, encrypt_secret

platforms_bp = Blueprint("platforms", __name__)

KNOWN_PLATFORMS = {"github", "linkedin", "instagram", "youtube", "x", "website", "other"}


def _oauth_configured() -> bool:
    cfg = current_app.config
    return bool(cfg.get("GITHUB_CLIENT_ID") and cfg.get("GITHUB_CLIENT_SECRET") and cfg.get("GITHUB_REDIRECT_URI"))


def _redirect_error(provider: str, message: str):
    base = current_app.config["FRONTEND_ADMIN_URL"].rstrip("/") + "/platforms"
    query = urlencode({"oauth": "error", "provider": provider, "message": message[:200]})
    return redirect(f"{base}?{query}")


def _redirect_success(provider: str, platform_id: str):
    base = current_app.config["FRONTEND_ADMIN_URL"].rstrip("/") + "/platforms"
    query = urlencode({"oauth": "success", "provider": provider, "platform": platform_id})
    return redirect(f"{base}?{query}")


@platforms_bp.get("/admin/platforms")
@admin_required
def list_platforms():
    db = get_db()
    rows = fetch_all(db, "SELECT * FROM social_platforms ORDER BY sort_order, platform")
    return jsonify(
        {
            "platforms": [S.serialize_platform(r) for r in rows],
            "oauth_providers": {
                "github": {
                    "available": _oauth_configured(),
                    "authorize_url": "/api/v1/admin/platforms/oauth/github/start",
                    "scopes": "read:user user:email",
                    "requirement": "Set GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET and GITHUB_REDIRECT_URI on the server to enable GitHub OAuth.",
                }
            },
        }
    )


def _clean_platform_fields(data: dict[str, Any], row: dict[str, Any] | None = None) -> tuple[dict[str, Any], list[dict[str, str]]]:
    def gv(key, default=None):
        return data[key] if key in data else (row.get(key) if row else default)

    errors: list[dict[str, str]] = []
    platform = clean_str(gv("platform", ""), 40).lower()
    if not platform or len(platform) < 2:
        errors.append({"field": "platform", "message": "Choose or enter a platform name."})
    display_name = clean_str(gv("display_name", ""), 140)
    if len(display_name) < 2:
        errors.append({"field": "display_name", "message": "Profile display name is required."})
    profile_url = valid_url(gv("profile_url", ""))
    if profile_url is None:
        errors.append({"field": "profile_url", "message": "Enter a valid http(s) profile URL."})
        profile_url = ""
    if not profile_url:
        errors.append({"field": "profile_url", "message": "A verified profile URL is required."})
    icon = clean_str(gv("icon", ""), 60) or ("globe" if platform == "other" else platform)
    is_public = clean_bool(gv("is_public", False))
    is_approved = clean_bool(gv("is_approved", False))
    if is_public and not is_approved:
        errors.append({"field": "is_approved", "message": "Approve the profile before making it publicly visible."})
    verification = clean_str(gv("verification_status", "unverified"), 30)
    if row and row.get("connection_method") == "oauth" and verification == "verified":
        verification = "verified"
    elif verification not in ("unverified", "admin_reviewed"):
        errors.append({"field": "verification_status", "message": "Manual profiles can be unverified or admin reviewed."})
    return {
        "platform": platform,
        "display_name": display_name,
        "profile_url": profile_url,
        "icon": icon,
        "is_public": is_public,
        "is_approved": is_approved,
        "verification_status": verification,
        "sort_order": gv("sort_order", 0),
    }, errors


@platforms_bp.post("/admin/platforms")
@admin_required
def create_platform():
    data = json_body()
    db = get_db()
    fields, errors = _clean_platform_fields(data)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    pid = new_id()
    now = utcnow()
    db.execute(
        """INSERT INTO social_platforms
           (id, platform, display_name, profile_url, icon, connection_method, connection_status, verification_status,
            is_public, is_approved, sort_order, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, 'manual', 'manual', ?, ?, ?, ?, ?, ?)""",
        (
            pid, fields["platform"], fields["display_name"], fields["profile_url"], fields["icon"],
            fields["verification_status"], 1 if fields["is_public"] else 0, 1 if fields["is_approved"] else 0,
            int(fields["sort_order"] or 0), now, now,
        ),
    )
    after = snapshot_entity(db, "social_platform", pid)
    record_revision(db, entity_type="social_platform", entity_id=pid, change_type="create", previous=None, current=after, user=g.admin_user, summary=f"Added {fields['platform']} profile for {fields['display_name']}")
    audit(db, "platform.create", entity_type="social_platform", entity_id=pid, summary=f"Added {fields['platform']} profile for {fields['display_name']}")
    db.commit()
    return jsonify({"platform": S.serialize_platform(fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (pid,)))}), 201


@platforms_bp.patch("/admin/platforms/<platform_id>")
@admin_required
def update_platform(platform_id: str):
    data = json_body()
    db = get_db()
    row = fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,))
    if not row:
        raise ApiError("Platform profile not found.", 404)
    fields, errors = _clean_platform_fields(data, row)
    if errors:
        raise ApiError("Please review the highlighted fields.", 422, errors)
    before = snapshot_entity(db, "social_platform", platform_id)
    db.execute(
        """UPDATE social_platforms SET platform=?, display_name=?, profile_url=?, icon=?, verification_status=?,
           is_public=?, is_approved=?, sort_order=?, updated_at=? WHERE id=?""",
        (
            fields["platform"], fields["display_name"], fields["profile_url"], fields["icon"],
            fields["verification_status"], 1 if fields["is_public"] else 0, 1 if fields["is_approved"] else 0,
            int(fields["sort_order"] or 0), utcnow(), platform_id,
        ),
    )
    after = snapshot_entity(db, "social_platform", platform_id)
    record_revision(db, entity_type="social_platform", entity_id=platform_id, change_type="update", previous=before, current=after, user=g.admin_user, summary=f"Updated {fields['platform']} profile for {fields['display_name']}")
    audit(db, "platform.update", entity_type="social_platform", entity_id=platform_id, summary=f"Updated {fields['platform']} profile for {fields['display_name']}")
    db.commit()
    return jsonify({"platform": S.serialize_platform(fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,)))})


@platforms_bp.delete("/admin/platforms/<platform_id>")
@admin_required
def delete_platform(platform_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,))
    if not row:
        raise ApiError("Platform profile not found.", 404)
    before = snapshot_entity(db, "social_platform", platform_id)
    db.execute("DELETE FROM social_platforms WHERE id = ?", (platform_id,))
    record_revision(db, entity_type="social_platform", entity_id=platform_id, change_type="delete", previous=before, current=None, user=g.admin_user, summary=f"Removed {row['platform']} profile “{row['display_name']}”", label=row["display_name"])
    audit(db, "platform.delete", entity_type="social_platform", entity_id=platform_id, summary=f"Removed {row['platform']} profile “{row['display_name']}”")
    db.commit()
    return jsonify({"message": "Platform profile removed."})


@platforms_bp.post("/admin/platforms/reorder")
@admin_required
def reorder_platforms():
    data = json_body()
    ids = clean_id_list(data.get("ids"))
    if not ids:
        raise ApiError("Provide an ordered list of platform ids.", 422)
    db = get_db()
    now = utcnow()
    for index, pid in enumerate(ids):
        db.execute("UPDATE social_platforms SET sort_order = ?, updated_at = ? WHERE id = ?", (index, now, pid))
    audit(db, "platform.reorder", entity_type="social_platform", summary="Reordered public platform profiles")
    db.commit()
    return jsonify({"message": "Order saved."})


@platforms_bp.post("/admin/platforms/oauth/github/start")
@admin_required
def github_oauth_start():
    if not _oauth_configured():
        raise ApiError(
            "GitHub OAuth is not configured on this server. Add GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET and GITHUB_REDIRECT_URI, or add the profile manually.",
            503,
        )
    db = get_db()
    state = secrets.token_urlsafe(32)
    now = utcnow()
    db.execute("DELETE FROM oauth_states WHERE expires_at < ?", (now,))
    db.execute(
        "INSERT INTO oauth_states (state, user_id, provider, created_at, expires_at) VALUES (?, ?, 'github', ?, ?)",
        (state, g.admin_user["id"], now, iso_after(seconds=600)),
    )
    db.commit()
    cfg = current_app.config
    query = urlencode(
        {
            "client_id": cfg["GITHUB_CLIENT_ID"],
            "redirect_uri": cfg["GITHUB_REDIRECT_URI"],
            "scope": "read:user user:email",
            "state": state,
            "allow_signup": "false",
        }
    )
    return jsonify({"authorize_url": f"https://github.com/login/oauth/authorize?{query}"})


@platforms_bp.get("/oauth/github/callback")
def github_oauth_callback():
    provider = "github"
    if request.args.get("error"):
        return _redirect_error(provider, request.args.get("error_description") or request.args.get("error") or "Authorization was cancelled.")
    state = clean_str(request.args.get("state"), 200)
    code = clean_str(request.args.get("code"), 400)
    if not state or not code:
        return _redirect_error(provider, "GitHub did not return the required authorization code.")
    db = get_db()
    state_row = fetch_one(db, "SELECT * FROM oauth_states WHERE state = ? AND provider = 'github'", (state,))
    if state_row:
        db.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
        db.commit()
    expires = parse_iso(state_row["expires_at"]) if state_row else None
    if not state_row or not expires or expires <= datetime.now(timezone.utc):
        return _redirect_error(provider, "The authorization request expired or could not be verified. Please try again.")
    user = fetch_one(db, "SELECT * FROM admin_users WHERE id = ?", (state_row["user_id"],))
    if not user or not user["is_active"]:
        return _redirect_error(provider, "The administrator account for this connection is no longer active.")
    if not _oauth_configured():
        return _redirect_error(provider, "GitHub OAuth configuration is incomplete on the server.")
    cfg = current_app.config
    try:
        with httpx.Client(timeout=20.0) as client:
            token_resp = client.post(
                "https://github.com/login/oauth/access_token",
                data={
                    "client_id": cfg["GITHUB_CLIENT_ID"],
                    "client_secret": cfg["GITHUB_CLIENT_SECRET"],
                    "code": code,
                    "redirect_uri": cfg["GITHUB_REDIRECT_URI"],
                },
                headers={"Accept": "application/json"},
            )
            token_data = token_resp.json() if token_resp.status_code < 500 else {}
            access_token = clean_str(token_data.get("access_token"), 500) if isinstance(token_data, dict) else ""
            scopes = clean_str(token_data.get("scope"), 300) if isinstance(token_data, dict) else ""
            if not access_token:
                return _redirect_error(provider, "GitHub did not return an access token. Check the OAuth app configuration and try again.")
            api_headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "StrawhatPirates-Portfolio-CMS",
            }
            profile_resp = client.get("https://api.github.com/user", headers=api_headers)
            if profile_resp.status_code != 200:
                return _redirect_error(provider, "GitHub profile information could not be retrieved. Check the authorized scopes and try again.")
            github_user = profile_resp.json()
            external_id = clean_str(github_user.get("id"), 80)
            login = clean_str(github_user.get("login"), 120)
            html_url = clean_str(github_user.get("html_url"), 500)
            display = clean_str(github_user.get("name"), 140) or login
            if not external_id or not login or not html_url.startswith("https://github.com/"):
                return _redirect_error(provider, "GitHub returned incomplete profile information.")
    except (httpx.HTTPError, ValueError):
        return _redirect_error(provider, "GitHub could not be reached while completing the connection. Please try again.")

    now = utcnow()
    existing = fetch_one(
        db,
        "SELECT * FROM social_platforms WHERE platform = 'github' AND connection_method = 'oauth' AND external_account_id = ?",
        (external_id,),
    )
    encrypted = encrypt_secret(access_token)
    if existing:
        pid = existing["id"]
        before = snapshot_entity(db, "social_platform", pid)
        db.execute(
            """UPDATE social_platforms SET display_name=?, profile_url=?, external_username=?, access_token_encrypted=?,
               connection_status='connected', verification_status='verified', token_expires_at=NULL,
               oauth_scopes=?, last_synced_at=?, updated_at=? WHERE id=?""",
            (display, html_url, login, encrypted, scopes, now, now, pid),
        )
        after = snapshot_entity(db, "social_platform", pid)
        record_revision(db, entity_type="social_platform", entity_id=pid, change_type="oauth_sync", previous=before, current=after, user=user, summary="Reconnected GitHub OAuth profile and refreshed permitted public details")
        summary = "Reconnected GitHub OAuth profile"
    else:
        pid = new_id()
        db.execute(
            """INSERT INTO social_platforms
               (id, platform, display_name, profile_url, icon, connection_method, connection_status, verification_status,
                is_public, is_approved, sort_order, external_account_id, external_username, access_token_encrypted,
                token_expires_at, oauth_scopes, last_synced_at, created_at, updated_at)
               VALUES (?, 'github', ?, ?, 'github', 'oauth', 'connected', 'verified', 0, 0, 0, ?, ?, ?, NULL, ?, ?, ?, ?)""",
            (pid, display, html_url, external_id, login, encrypted, scopes, now, now, now),
        )
        after = snapshot_entity(db, "social_platform", pid)
        record_revision(db, entity_type="social_platform", entity_id=pid, change_type="create", previous=None, current=after, user=user, summary="Connected GitHub OAuth profile (awaiting admin approval)")
        summary = "Connected GitHub OAuth profile"
    from app.revisions import log_activity

    log_activity(db, user=user, action="platform.oauth_connect", entity_type="social_platform", entity_id=pid, summary=summary, metadata={"provider": "github"}, ip_address=request.remote_addr or "")
    db.commit()
    return _redirect_success(provider, pid)


@platforms_bp.post("/admin/platforms/<platform_id>/sync")
@admin_required
def sync_oauth_platform(platform_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,))
    if not row:
        raise ApiError("Platform profile not found.", 404)
    if row["connection_method"] != "oauth" or row["platform"] != "github":
        raise ApiError("Only connected GitHub OAuth profiles can be synced.", 400)
    token = decrypt_secret(row.get("access_token_encrypted") or "")
    if not token:
        raise ApiError("No stored access token is available. Reconnect the GitHub account.", 409)
    if not _oauth_configured():
        raise ApiError("GitHub OAuth is not configured on this server.", 503)
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "StrawhatPirates-Portfolio-CMS",
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.get("https://api.github.com/user", headers=headers)
    except httpx.HTTPError:
        raise ApiError("GitHub could not be reached. The stored connection was left unchanged.", 502)
    now = utcnow()
    if resp.status_code in (401, 403):
        db.execute("UPDATE social_platforms SET connection_status='error', is_public=0, is_approved=0, updated_at=? WHERE id=?", (now, platform_id))
        audit(db, "platform.oauth_sync_failed", entity_type="social_platform", entity_id=platform_id, summary="GitHub sync failed: authorization was rejected. Reconnect is required.")
        db.commit()
        raise ApiError("GitHub rejected the stored authorization. Reconnect the account to continue.", 409)
    if resp.status_code != 200:
        raise ApiError("GitHub did not return profile information. The stored connection was left unchanged.", 502)
    try:
        gh = resp.json()
    except ValueError:
        raise ApiError("GitHub returned an unreadable response.", 502)
    login = clean_str(gh.get("login"), 120)
    url = clean_str(gh.get("html_url"), 500)
    display = clean_str(gh.get("name"), 140) or login
    if not login or not url.startswith("https://github.com/"):
        raise ApiError("GitHub returned incomplete profile information.", 502)
    before = snapshot_entity(db, "social_platform", platform_id)
    db.execute(
        "UPDATE social_platforms SET display_name=?, profile_url=?, external_username=?, connection_status='connected', last_synced_at=?, updated_at=? WHERE id=?",
        (display, url, login, now, now, platform_id),
    )
    after = snapshot_entity(db, "social_platform", platform_id)
    record_revision(db, entity_type="social_platform", entity_id=platform_id, change_type="oauth_sync", previous=before, current=after, user=g.admin_user, summary="Synced permitted GitHub profile information")
    audit(db, "platform.oauth_sync", entity_type="social_platform", entity_id=platform_id, summary="Synced GitHub profile information")
    db.commit()
    return jsonify({"platform": S.serialize_platform(fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,)))})


@platforms_bp.post("/admin/platforms/<platform_id>/disconnect")
@admin_required
def disconnect_oauth_platform(platform_id: str):
    db = get_db()
    row = fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,))
    if not row:
        raise ApiError("Platform profile not found.", 404)
    if row["connection_method"] != "oauth":
        raise ApiError("This profile uses manual entry, not an OAuth connection.", 400)
    before = snapshot_entity(db, "social_platform", platform_id)
    db.execute(
        """UPDATE social_platforms SET connection_status='revoked', access_token_encrypted='', token_expires_at=NULL,
           is_public=0, is_approved=0, updated_at=? WHERE id=?""",
        (utcnow(), platform_id),
    )
    after = snapshot_entity(db, "social_platform", platform_id)
    record_revision(db, entity_type="social_platform", entity_id=platform_id, change_type="oauth_disconnect", previous=before, current=after, user=g.admin_user, summary="Disconnected OAuth authorization and cleared stored token")
    audit(db, "platform.oauth_disconnect", entity_type="social_platform", entity_id=platform_id, summary="Disconnected OAuth profile and cleared stored token")
    db.commit()
    return jsonify({"platform": S.serialize_platform(fetch_one(db, "SELECT * FROM social_platforms WHERE id = ?", (platform_id,)))})
