from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from conftest import ADMIN_1, PASSWORD, login


def configure_google(app):
    app.config.update(
        {
            "GOOGLE_CLIENT_ID": "test-google-client-id",
            "GOOGLE_CLIENT_SECRET": "test-google-client-secret",
            "GOOGLE_REDIRECT_URI": "http://localhost:5173/api/v1/auth/google/callback",
            "GOOGLE_SIGNUP_ENABLED": True,
            "GOOGLE_ALLOWED_EMAILS": [],
            "GOOGLE_ALLOWED_DOMAINS": [],
        }
    )


def google_callback(client, monkeypatch, *, email="newuser@example.com", sub="google-sub-1", name="New User", verified=True):
    monkeypatch.setattr("app.routes.google_auth._exchange_google_code", lambda code: {"access_token": "google-access-token"})
    monkeypatch.setattr(
        "app.routes.google_auth._fetch_google_user",
        lambda token: {"sub": sub, "email": email, "email_verified": verified, "name": name},
    )
    start = client.get("/api/v1/auth/google/start?next=/admin")
    assert start.status_code == 302
    auth_location = start.headers["Location"]
    assert auth_location.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    query = parse_qs(urlparse(auth_location).query)
    assert query["client_id"] == ["test-google-client-id"]
    assert query["redirect_uri"] == ["http://localhost:5173/api/v1/auth/google/callback"]
    assert query["prompt"] == ["select_account"]
    state = query["state"][0]
    callback = client.get(f"/api/v1/auth/google/callback?code=test-code&state={state}")
    assert callback.status_code == 302
    callback_url = urlparse(callback.headers["Location"])
    assert callback_url.path == "/auth/google/callback"
    ticket = parse_qs(callback_url.query)["ticket"][0]
    return ticket


def test_google_start_not_configured_redirects_with_error(client):
    response = client.get("/api/v1/auth/google/start?next=/admin")
    assert response.status_code == 302
    assert response.headers["Location"] == "http://localhost:5173/admin/login?google_error=not_configured"
    welcome = client.get("/api/v1/auth/google/start?next=/")
    assert welcome.headers["Location"] == "http://localhost:5173/?google_error=not_configured"


def test_google_new_user_sets_password_and_can_login_later(app, client, monkeypatch):
    configure_google(app)
    ticket = google_callback(client, monkeypatch, email="new@example.com", sub="sub-abc", name="Google Person")

    exchange = client.post("/api/v1/auth/google/exchange", json={"ticket": ticket})
    assert exchange.status_code == 200
    data = exchange.get_json()
    assert data["status"] == "set_password"
    assert data["email"] == "new@example.com"
    assert data["full_name"] == "Google Person"

    # Password too short is rejected, and the ticket still works afterwards.
    weak = client.post("/api/v1/auth/google/complete", json={"ticket": ticket, "password": "short"})
    assert weak.status_code == 422

    complete = client.post(
        "/api/v1/auth/google/complete",
        json={"ticket": ticket, "password": "ChosenPass@2026!"},
    )
    assert complete.status_code == 200
    session = complete.get_json()
    assert session["status"] == "signed_in"
    assert session["access_token"]
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers).get_json()["user"]
    assert me["email"] == "new@example.com"
    assert me["has_password"] is True
    assert me["google_linked"] is True

    # Ticket is single-use after setting the password.
    replay = client.post("/api/v1/auth/google/complete", json={"ticket": ticket, "password": "AnotherPass@2026!"})
    assert replay.status_code == 401

    # Sign out and sign back in with the password chosen in the Google flow.
    client.post("/api/v1/auth/logout")
    login_response = client.post("/api/v1/auth/login", json={"email": "new@example.com", "password": "ChosenPass@2026!"})
    assert login_response.status_code == 200

    # A later Google sign-in logs straight in, no password prompt.
    client.post("/api/v1/auth/logout")
    second_ticket = google_callback(client, monkeypatch, email="new@example.com", sub="sub-abc", name="Google Person")
    second = client.post("/api/v1/auth/google/exchange", json={"ticket": second_ticket})
    assert second.status_code == 200
    assert second.get_json()["status"] == "signed_in"
    assert second.get_json()["user"]["email"] == "new@example.com"


def test_google_links_existing_admin_by_verified_email(app, client, monkeypatch):
    configure_google(app)
    ticket = google_callback(client, monkeypatch, email=ADMIN_1, sub="sub-existing", name="Existing Admin")
    exchange = client.post("/api/v1/auth/google/exchange", json={"ticket": ticket})
    assert exchange.status_code == 200
    data = exchange.get_json()
    assert data["status"] == "signed_in"
    assert data["user"]["email"] == ADMIN_1

    # Existing password still works after linking Google.
    client.post("/api/v1/auth/logout")
    assert login(client, ADMIN_1, PASSWORD)


def test_google_rejects_unverified_email_and_bad_state(app, client, monkeypatch):
    configure_google(app)
    monkeypatch.setattr("app.routes.google_auth._exchange_google_code", lambda code: {"access_token": "tok"})
    monkeypatch.setattr(
        "app.routes.google_auth._fetch_google_user",
        lambda token: {"sub": "sub-unverified", "email": "unverified@example.com", "email_verified": False},
    )
    start = client.get("/api/v1/auth/google/start?next=/admin")
    state = parse_qs(urlparse(start.headers["Location"]).query)["state"][0]
    callback = client.get(f"/api/v1/auth/google/callback?code=c&state={state}")
    assert callback.status_code == 302
    assert "google_error=email_unverified" in callback.headers["Location"]

    # State from another browser/session is rejected.
    other = app.test_client()
    start2 = other.get("/api/v1/auth/google/start?next=/admin")
    state2 = parse_qs(urlparse(start2.headers["Location"]).query)["state"][0]
    mismatch = client.get(f"/api/v1/auth/google/callback?code=c&state={state2}")
    assert mismatch.status_code == 302
    assert "google_error=invalid_state" in mismatch.headers["Location"]


def test_google_allowlist_and_signup_toggle(app, client, monkeypatch):
    configure_google(app)
    app.config["GOOGLE_ALLOWED_DOMAINS"] = ["allowed.example"]
    monkeypatch.setattr("app.routes.google_auth._exchange_google_code", lambda code: {"access_token": "tok"})
    monkeypatch.setattr(
        "app.routes.google_auth._fetch_google_user",
        lambda token: {"sub": "s", "email": "person@blocked.example", "email_verified": True, "name": "Blocked"},
    )
    start = client.get("/api/v1/auth/google/start?next=/admin")
    state = parse_qs(urlparse(start.headers["Location"]).query)["state"][0]
    callback = client.get(f"/api/v1/auth/google/callback?code=c&state={state}")
    assert "google_error=not_allowed" in callback.headers["Location"]

    app.config["GOOGLE_ALLOWED_DOMAINS"] = []
    app.config["GOOGLE_SIGNUP_ENABLED"] = False
    monkeypatch.setattr(
        "app.routes.google_auth._fetch_google_user",
        lambda token: {"sub": "sub-new", "email": "new@allowed.example", "email_verified": True, "name": "New"},
    )
    start2 = client.get("/api/v1/auth/google/start?next=/admin")
    state2 = parse_qs(urlparse(start2.headers["Location"]).query)["state"][0]
    callback2 = client.get(f"/api/v1/auth/google/callback?code=c&state={state2}")
    assert "google_error=signup_disabled" in callback2.headers["Location"]
