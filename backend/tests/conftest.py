from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402

ADMIN_1 = "admin1@test.example"
ADMIN_2 = "admin2@test.example"
PASSWORD = "TestPass@2026!"
PASSWORD_2 = "SecondPass@2026!"


def make_image_bytes(color: tuple[int, int, int] = (120, 80, 255), size: tuple[int, int] = (640, 480), fmt: str = "PNG") -> bytes:
    img = Image.new("RGB", size, color)
    buffer = io.BytesIO()
    img.save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.fixture()
def app(tmp_path):
    instance = create_app(
        {
            "APP_ENV": "test",
            "DEBUG": False,
            "SECRET_KEY": "test-secret-key-for-pytest-only-0123456789",
            "ENCRYPTION_KEY": "test-encryption-key-for-pytest-only-0123456789",
            "DATABASE_PATH": tmp_path / "test.db",
            "UPLOAD_DIR": tmp_path / "uploads",
            "BACKUP_DIR": tmp_path / "backups",
            "RATE_LIMIT_ENABLED": False,
            "SEED_DEFAULT_ADMINS": True,
            "ADMIN_EMAILS": [],
            "ADMIN_PASSWORD": "",
            "DEFAULT_ADMIN_EMAILS": [ADMIN_1],
            "DEFAULT_ADMIN_PASSWORD": PASSWORD,
            "COOKIE_SECURE": False,
            "GITHUB_CLIENT_ID": "",
            "GITHUB_CLIENT_SECRET": "",
            "GITHUB_REDIRECT_URI": "http://localhost:8000/api/v1/oauth/github/callback",
            "FRONTEND_ADMIN_URL": "http://localhost:5173/admin",
            "PUBLIC_SITE_URL": "http://localhost:5173",
            "PUBLIC_API_URL": "http://localhost:8000",
        }
    )
    instance.config["TESTING"] = True
    yield instance


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, email: str = ADMIN_1, password: str = PASSWORD) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.get_data(as_text=True)
    data = response.get_json()
    return {"Authorization": f"Bearer {data['access_token']}"}


@pytest.fixture()
def admin_headers(client) -> dict[str, str]:
    return login(client)


@pytest.fixture()
def admin2_headers(client) -> dict[str, str]:
    return login(client, ADMIN_2, PASSWORD_2)


@pytest.fixture()
def second_admin(app, client):
    """Create a second admin with a distinct password and return login headers."""
    from app.db import connect, new_id, utcnow
    from app.security import hash_password

    conn = connect(app.config["DATABASE_PATH"])
    now = utcnow()
    conn.execute(
        "INSERT OR IGNORE INTO admin_users (id, email, full_name, password_hash, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, 'admin', 1, ?, ?)",
        (new_id(), ADMIN_2, "Second Partner", hash_password(PASSWORD_2), now, now),
    )
    conn.commit()
    conn.close()
    return login(client, ADMIN_2, PASSWORD_2)


def upload_image(client, headers, *, title: str = "Test image", filename: str = "test.png", data: bytes | None = None):
    payload = data if data is not None else make_image_bytes()
    response = client.post(
        "/api/v1/admin/media",
        headers=headers,
        data={
            "file": (io.BytesIO(payload), filename),
            "title": title,
            "alt_text": "A test image",
            "tags": "qa, sample",
        },
        content_type="multipart/form-data",
    )
    return response


def sample_project_payload(category_id: str, **overrides) -> dict:
    payload = {
        "title": "QA Sample Project",
        "category_id": category_id,
        "status": "completed",
        "publication_state": "draft",
        "short_description": "A sample project created during automated QA testing to verify the publishing flow.",
        "overview": "This overview is long enough to pass publication validation checks in the backend test suite.",
        "objectives": ["Verify project creation", "Verify publication gating"],
        "challenge": "The team needed a reliable way to validate every CMS workflow before release.",
        "solution": "We implemented and tested each publishing step with automated checks against a temporary database.",
        "features": [
            {"title": "Draft workflow", "description": "Projects stay private until explicitly published."},
            {"title": "Validation", "description": "Publishing requires complete case study content."},
        ],
        "outcome": "All workflows behaved as expected during the automated test run.",
        "development_notes": "Internal QA notes.",
        "is_featured": False,
        "working_hours": 26.5,
        "hours_type": "recorded",
        "calendar_days": 9,
        "start_date": "2026-01-05",
        "completion_date": "2026-01-14",
        "gallery": [],
        "technology_ids": [],
        "links": [],
    }
    payload.update(overrides)
    return payload


def first_project_category_id(client) -> str:
    response = client.get("/api/v1/public/portfolio")
    assert response.status_code == 200
    return response.get_json()["categories"][0]["id"]
