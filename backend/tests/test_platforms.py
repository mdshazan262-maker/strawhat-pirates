from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from conftest import login


def _platform_payload(**overrides):
    payload = {
        "platform": "github",
        "display_name": "Strawhat Pirates",
        "profile_url": "https://github.com/example-team",
        "icon": "github",
        "verification_status": "admin_reviewed",
        "is_approved": False,
        "is_public": False,
        "sort_order": 0,
    }
    payload.update(overrides)
    return payload


def test_manual_platform_visibility_rules(client, admin_headers):
    bad_url = client.post("/api/v1/admin/platforms", headers=admin_headers, json=_platform_payload(profile_url="javascript:alert(1)"))
    assert bad_url.status_code == 422
    unapproved_public = client.post("/api/v1/admin/platforms", headers=admin_headers, json=_platform_payload(is_public=True, is_approved=False))
    assert unapproved_public.status_code == 422

    created = client.post("/api/v1/admin/platforms", headers=admin_headers, json=_platform_payload())
    assert created.status_code == 201, created.get_data(as_text=True)
    platform = created.get_json()["platform"]
    assert platform["connection_method"] == "manual"
    assert platform["connection_status"] == "manual"
    assert "access_token_encrypted" not in platform
    assert client.get("/api/v1/public/site").get_json()["socials"] == []

    approved = client.patch(
        f"/api/v1/admin/platforms/{platform['id']}",
        headers=admin_headers,
        json={"is_approved": True, "is_public": True},
    )
    assert approved.status_code == 200
    public = client.get("/api/v1/public/site").get_json()["socials"]
    assert [s["platform"] for s in public] == ["github"]
    assert public[0]["profile_url"] == "https://github.com/example-team"
    assert "access_token_encrypted" not in public[0]
    assert "external_account_id" not in public[0]

    # Unapproving while public is rejected; unpublishing first works.
    conflict = client.patch(f"/api/v1/admin/platforms/{platform['id']}", headers=admin_headers, json={"is_approved": False})
    assert conflict.status_code == 422
    hidden = client.patch(f"/api/v1/admin/platforms/{platform['id']}", headers=admin_headers, json={"is_public": False, "is_approved": False})
    assert hidden.status_code == 200
    assert client.get("/api/v1/public/site").get_json()["socials"] == []

    assert client.post("/api/v1/admin/platforms/reorder", headers=admin_headers, json={"ids": [platform["id"]]}).status_code == 200
    assert client.delete(f"/api/v1/admin/platforms/{platform['id']}", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()["platforms"] == []


def test_oauth_start_unavailable_when_not_configured(client, admin_headers):
    listing = client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()
    assert listing["oauth_providers"]["github"]["available"] is False
    response = client.post("/api/v1/admin/platforms/oauth/github/start", headers=admin_headers)
    assert response.status_code == 503
    assert "GITHUB_CLIENT_ID" in response.get_json()["detail"]


def test_oauth_state_and_callback_flow_with_mocked_github(app, client, admin_headers, monkeypatch):
    app.config["GITHUB_CLIENT_ID"] = "client-id-123"
    app.config["GITHUB_CLIENT_SECRET"] = "client-secret-456"
    app.config["GITHUB_REDIRECT_URI"] = "http://localhost:8000/api/v1/oauth/github/callback"

    listing = client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()
    assert listing["oauth_providers"]["github"]["available"] is True

    start = client.post("/api/v1/admin/platforms/oauth/github/start", headers=admin_headers)
    assert start.status_code == 200
    authorize = start.get_json()["authorize_url"]
    parsed = urlparse(authorize)
    query = parse_qs(parsed.query)
    assert parsed.netloc == "github.com"
    assert query["client_id"] == ["client-id-123"]
    assert query["redirect_uri"] == ["http://localhost:8000/api/v1/oauth/github/callback"]
    state = query["state"][0]
    assert len(state) > 30
    assert "client-secret-456" not in authorize

    # Callback with unknown state redirects to the admin error page and does not call GitHub.
    bad_state = client.get(f"/api/v1/oauth/github/callback?code=abc&state=unknown-state")
    assert bad_state.status_code == 302
    assert "oauth=error" in bad_state.headers["Location"]
    assert "oauth=error" in bad_state.headers["Location"]
    cancelled = client.get("/api/v1/oauth/github/callback?error=access_denied&error_description=User+denied")
    assert cancelled.status_code == 302
    assert "oauth=error" in cancelled.headers["Location"]

    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    class FakeClient:
        calls = []

        def __init__(self, timeout=None):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, data=None, headers=None):
            FakeClient.calls.append(("POST", url, data))
            return FakeResponse(200, {"access_token": "gho_secret_token_value", "scope": "read:user,user:email"})

        def get(self, url, headers=None):
            FakeClient.calls.append(("GET", url, headers))
            assert headers["Authorization"] == "Bearer gho_secret_token_value"
            return FakeResponse(
                200,
                {
                    "id": 987654,
                    "login": "strawhat-demo",
                    "html_url": "https://github.com/strawhat-demo",
                    "name": "Strawhat Demo",
                    "email": "demo@example.com",
                },
            )

    import app.routes.platforms as platforms_module

    monkeypatch.setattr(platforms_module.httpx, "Client", FakeClient)

    callback = client.get(f"/api/v1/oauth/github/callback?code=valid-code&state={state}")
    assert callback.status_code == 302
    location = callback.headers["Location"]
    assert "oauth=success" in location and "provider=github" in location
    assert "platform=" in location

    listing = client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()
    assert len(listing["platforms"]) == 1
    platform = listing["platforms"][0]
    assert platform["connection_method"] == "oauth"
    assert platform["connection_status"] == "connected"
    assert platform["verification_status"] == "verified"
    assert platform["has_access_token"] is True
    assert platform["external_username"] == "strawhat-demo"
    assert platform["is_public"] is False and platform["is_approved"] is False
    serialized_text = str(platform)
    assert "gho_secret_token_value" not in serialized_text

    # Token is encrypted at rest, not stored in plaintext.
    import sqlite3

    conn = sqlite3.connect(app.config["DATABASE_PATH"])
    row = conn.execute("SELECT access_token_encrypted FROM social_platforms").fetchone()
    conn.close()
    assert row[0] and "gho_secret_token_value" not in row[0]
    assert row[0].startswith("v1$")

    # The state cannot be replayed.
    replay = client.get(f"/api/v1/oauth/github/callback?code=valid-code&state={state}")
    assert replay.status_code == 302
    assert "oauth=error" in replay.headers["Location"]
    assert len([p for p in client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()["platforms"]]) == 1

    # Approve & publish.
    approved = client.patch(
        f"/api/v1/admin/platforms/{platform['id']}",
        headers=admin_headers,
        json={"is_approved": True, "is_public": True, "verification_status": "verified"},
    )
    assert approved.status_code == 200, approved.get_data(as_text=True)
    public = client.get("/api/v1/public/site").get_json()["socials"]
    assert len(public) == 1 and public[0]["platform"] == "github"
    assert "gho_secret_token_value" not in str(public)

    # Sync refreshes permitted public details.
    class SyncClient(FakeClient):
        def post(self, url, data=None, headers=None):  # pragma: no cover - not used in sync
            raise AssertionError("sync should not exchange codes")

        def get(self, url, headers=None):
            FakeClient.calls.append(("GET", url, headers))
            return FakeResponse(
                200,
                {"id": 987654, "login": "strawhat-renamed", "html_url": "https://github.com/strawhat-renamed", "name": "Strawhat Renamed"},
            )

    monkeypatch.setattr(platforms_module.httpx, "Client", SyncClient)
    sync = client.post(f"/api/v1/admin/platforms/{platform['id']}/sync", headers=admin_headers)
    assert sync.status_code == 200
    assert sync.get_json()["platform"]["display_name"] == "Strawhat Renamed"

    # A rejected token marks the connection as error and hides it publicly.
    class UnauthorizedClient(FakeClient):
        def post(self, url, data=None, headers=None):
            raise AssertionError("sync should not exchange codes")

        def get(self, url, headers=None):
            return FakeResponse(401, {"message": "Bad credentials"})

    monkeypatch.setattr(platforms_module.httpx, "Client", UnauthorizedClient)
    failed = client.post(f"/api/v1/admin/platforms/{platform['id']}/sync", headers=admin_headers)
    assert failed.status_code == 409
    after_fail = client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()["platforms"][0]
    assert after_fail["connection_status"] == "error"
    assert after_fail["is_public"] is False
    assert client.get("/api/v1/public/site").get_json()["socials"] == []

    # Disconnect clears the stored token.
    disconnect = client.post(f"/api/v1/admin/platforms/{platform['id']}/disconnect", headers=admin_headers)
    assert disconnect.status_code == 200
    disconnected = disconnect.get_json()["platform"]
    assert disconnected["connection_status"] == "revoked"
    assert disconnected["has_access_token"] is False
    conn = sqlite3.connect(app.config["DATABASE_PATH"])
    row = conn.execute("SELECT access_token_encrypted FROM social_platforms").fetchone()
    conn.close()
    assert row[0] == ""


def test_oauth_reconnect_same_account_updates_existing_row(app, client, admin_headers, monkeypatch):
    app.config["GITHUB_CLIENT_ID"] = "client-id-123"
    app.config["GITHUB_CLIENT_SECRET"] = "client-secret-456"
    import app.routes.platforms as platforms_module

    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, data=None, headers=None):
            return FakeResponse(200, {"access_token": "tok-1", "scope": "read:user"})

        def get(self, url, headers=None):
            return FakeResponse(200, {"id": 42, "login": "same-user", "html_url": "https://github.com/same-user", "name": "Same User"})

    monkeypatch.setattr(platforms_module.httpx, "Client", FakeClient)
    for token_value in ("tok-1", "tok-2"):
        start = client.post("/api/v1/admin/platforms/oauth/github/start", headers=admin_headers)
        state = parse_qs(urlparse(start.get_json()["authorize_url"]).query)["state"][0]
        callback = client.get(f"/api/v1/oauth/github/callback?code=c&state={state}")
        assert callback.status_code == 302 and "oauth=success" in callback.headers["Location"]
    platforms = client.get("/api/v1/admin/platforms", headers=admin_headers).get_json()["platforms"]
    assert len(platforms) == 1
    assert platforms[0]["external_username"] == "same-user"


def test_platform_endpoints_require_auth(client):
    assert client.get("/api/v1/admin/platforms").status_code == 401
    assert client.post("/api/v1/admin/platforms", json={}).status_code == 401
    assert client.post("/api/v1/admin/platforms/oauth/github/start").status_code == 401
    assert client.get("/api/v1/admin/backups").status_code == 401
    assert client.post("/api/v1/admin/backups", json={}).status_code == 401
