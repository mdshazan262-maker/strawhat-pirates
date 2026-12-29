from __future__ import annotations

from conftest import ADMIN_1, PASSWORD, PASSWORD_2, login


def test_health_and_bootstrap_admins(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    headers = login(client)
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    user = me.get_json()["user"]
    assert user["email"] == ADMIN_1
    assert user["role"] == "admin"
    assert "password_hash" not in user


def test_login_rejects_bad_credentials(client):
    bad_pw = client.post("/api/v1/auth/login", json={"email": ADMIN_1, "password": "wrong-password"})
    assert bad_pw.status_code == 401
    assert bad_pw.get_json()["detail"] == "Invalid email or password."
    unknown = client.post("/api/v1/auth/login", json={"email": "nobody@test.example", "password": PASSWORD})
    assert unknown.status_code == 401
    missing = client.post("/api/v1/auth/login", json={"email": "", "password": ""})
    assert missing.status_code == 422


def test_admin_endpoints_require_authentication(client):
    for method, path in [
        ("get", "/api/v1/admin/overview"),
        ("get", "/api/v1/admin/site"),
        ("put", "/api/v1/admin/site"),
        ("get", "/api/v1/admin/projects"),
        ("post", "/api/v1/admin/projects"),
        ("get", "/api/v1/admin/media"),
        ("post", "/api/v1/admin/media"),
        ("get", "/api/v1/admin/backups"),
        ("get", "/api/v1/admin/platforms"),
        ("get", "/api/v1/admin/users"),
        ("get", "/api/v1/admin/revisions"),
        ("get", "/api/v1/admin/activity"),
    ]:
        response = getattr(client, method)(path, json={}) if method in ("put", "post") else getattr(client, method)(path)
        assert response.status_code == 401, f"{method.upper()} {path} returned {response.status_code}"

    forged = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.real.token"})
    assert forged.status_code == 401


def test_refresh_cookie_flow_rotates_and_blocks_reuse(client):
    login_response = client.post("/api/v1/auth/login", json={"email": ADMIN_1, "password": PASSWORD})
    assert login_response.status_code == 200
    set_cookie = login_response.headers.get("Set-Cookie", "")
    assert "sp_refresh_token=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "Path=/api/v1/auth" in set_cookie

    first_refresh = client.post("/api/v1/auth/refresh")
    assert first_refresh.status_code == 200
    token_a = first_refresh.get_json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_a}"}).status_code == 200

    # Rotate: the second refresh replaces the cookie; replaying the old cookie must fail.
    old_cookie = client.get_cookie("sp_refresh_token", path="/api/v1/auth")
    assert old_cookie is not None
    old_value = old_cookie.value
    second_refresh = client.post("/api/v1/auth/refresh")
    assert second_refresh.status_code == 200
    new_cookie = client.get_cookie("sp_refresh_token", path="/api/v1/auth")
    assert new_cookie is not None and new_cookie.value != old_value

    client.set_cookie("sp_refresh_token", old_value, path="/api/v1/auth")
    replay = client.post("/api/v1/auth/refresh")
    assert replay.status_code == 401


def test_logout_revokes_session(client):
    headers = login(client)
    refresh = client.post("/api/v1/auth/refresh")
    assert refresh.status_code == 200
    access = refresh.get_json()["access_token"]
    out = client.post("/api/v1/auth/logout")
    assert out.status_code == 200
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"}).status_code == 401


def test_change_password_and_profile_update(client):
    headers = login(client)
    weak = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": "short"},
    )
    assert weak.status_code == 422
    wrong_current = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": "not-it", "new_password": "BrandNewPass@2026!"},
    )
    assert wrong_current.status_code == 422
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": "BrandNewPass@2026!"},
    )
    assert ok.status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": ADMIN_1, "password": PASSWORD}).status_code == 401
    new_headers = login(client, ADMIN_1, "BrandNewPass@2026!")

    no_pw = client.patch("/api/v1/auth/me", headers=new_headers, json={"full_name": "Renamed", "email": "new1@test.example"})
    assert no_pw.status_code == 422
    bad_email = client.patch("/api/v1/auth/me", headers=new_headers, json={"full_name": "Renamed", "email": "not-an-email"})
    assert bad_email.status_code == 422
    updated = client.patch(
        "/api/v1/auth/me",
        headers=new_headers,
        json={"full_name": "Renamed Partner", "email": "new1@test.example", "current_password": "BrandNewPass@2026!"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["user"]["email"] == "new1@test.example"
    assert updated.get_json()["user"]["full_name"] == "Renamed Partner"


def test_origin_check_blocks_unknown_origin(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_1, "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    allowed = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_1, "password": PASSWORD},
        headers={"Origin": "http://localhost:5173"},
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"


def test_deactivated_admin_cannot_login_or_use_session(client, second_admin):
    first = login(client)
    me = client.get("/api/v1/auth/me", headers=second_admin).get_json()["user"]
    deactivate = client.patch(f"/api/v1/admin/users/{me['id']}", headers=first, json={"is_active": False})
    assert deactivate.status_code == 200
    assert client.get("/api/v1/auth/me", headers=second_admin).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "admin2@test.example", "password": PASSWORD_2}).status_code == 403


def test_login_rate_limit(app, client):
    app.config["RATE_LIMIT_ENABLED"] = True
    app.config["RATE_LIMIT_AUTH_PER_MIN"] = 3
    statuses = []
    for _ in range(5):
        response = client.post("/api/v1/auth/login", json={"email": ADMIN_1, "password": "wrong"})
        statuses.append(response.status_code)
    assert 429 in statuses
    limited = client.post("/api/v1/auth/login", json={"email": ADMIN_1, "password": PASSWORD})
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers
