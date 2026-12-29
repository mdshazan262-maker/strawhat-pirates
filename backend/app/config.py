from __future__ import annotations

import os
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent


def load_env_file(path: Path) -> None:
    """Small, dependency-free .env loader (existing environment values win)."""
    if not path.is_file():
        return
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            os.environ.setdefault(key, value)
    except OSError:
        pass


load_env_file(ROOT_DIR / ".env")
load_env_file(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _env_list(name: str, default: str = "") -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


class Config:
    def __init__(self, overrides: dict[str, Any] | None = None) -> None:
        env = os.getenv("APP_ENV", "development").strip().lower()
        self.APP_ENV = env
        self.DEBUG = _env_bool("DEBUG", env != "production")
        self.SECRET_KEY = os.getenv(
            "SECRET_KEY", "dev-only-change-this-secret-key-before-production-2026"
        )
        self.ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY", "")
        self.DATABASE_PATH = Path(
            os.getenv("DATABASE_PATH", str(BASE_DIR / "storage" / "strawhat.db"))
        ).expanduser()
        self.UPLOAD_DIR = Path(
            os.getenv("UPLOAD_DIR", str(BASE_DIR / "storage" / "uploads"))
        ).expanduser()
        self.BACKUP_DIR = Path(
            os.getenv("BACKUP_DIR", str(BASE_DIR / "storage" / "backups"))
        ).expanduser()
        self.MAX_IMAGE_MB = _env_int("MAX_IMAGE_MB", 12)
        self.MAX_VIDEO_MB = _env_int("MAX_VIDEO_MB", 80)
        self.ACCESS_TOKEN_EXPIRE_MINUTES = _env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 30)
        self.REFRESH_TOKEN_EXPIRE_DAYS = _env_int("REFRESH_TOKEN_EXPIRE_DAYS", 7)
        self.COOKIE_SECURE = _env_bool("COOKIE_SECURE", env == "production")
        self.RATE_LIMIT_ENABLED = _env_bool("RATE_LIMIT_ENABLED", True)
        self.RATE_LIMIT_DEFAULT_PER_MIN = _env_int("RATE_LIMIT_DEFAULT_PER_MIN", 240)
        self.RATE_LIMIT_AUTH_PER_MIN = _env_int("RATE_LIMIT_AUTH_PER_MIN", 15)
        self.RATE_LIMIT_CONTACT_PER_HOUR = _env_int("RATE_LIMIT_CONTACT_PER_HOUR", 8)
        self.CORS_ORIGINS = _env_list(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
        self.PUBLIC_SITE_URL = os.getenv("PUBLIC_SITE_URL", "http://localhost:5173").rstrip("/")
        self.PUBLIC_API_URL = os.getenv("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
        self.ADMIN_EMAILS = _env_list("ADMIN_EMAILS")
        self.ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
        self.SEED_DEFAULT_ADMINS = _env_bool("SEED_DEFAULT_ADMINS", env != "production")
        self.DEFAULT_ADMIN_EMAILS = _env_list(
            "DEFAULT_ADMIN_EMAILS",
            "admin1@strawhatpirates.example,admin2@strawhatpirates.example",
        )
        self.DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "Strawhat@2026!")
        self.FRONTEND_ADMIN_URL = os.getenv(
            "FRONTEND_ADMIN_URL", f"{self.PUBLIC_SITE_URL}/admin"
        ).rstrip("/")
        self.GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
        self.GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
        self.GITHUB_REDIRECT_URI = os.getenv(
            "GITHUB_REDIRECT_URI", f"{self.PUBLIC_API_URL}/api/v1/oauth/github/callback"
        )
        # "Continue with Google" sign-in. New Google users choose their own password
        # after the OAuth callback and can then sign in with email + password later.
        self.GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
        self.GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
        self.GOOGLE_REDIRECT_URI = os.getenv(
            "GOOGLE_REDIRECT_URI", f"{self.PUBLIC_SITE_URL}/api/v1/auth/google/callback"
        )
        self.GOOGLE_AUTH_URL = os.getenv(
            "GOOGLE_AUTH_URL", "https://accounts.google.com/o/oauth2/v2/auth"
        )
        self.GOOGLE_TOKEN_URL = os.getenv(
            "GOOGLE_TOKEN_URL", "https://oauth2.googleapis.com/token"
        )
        self.GOOGLE_USERINFO_URL = os.getenv(
            "GOOGLE_USERINFO_URL", "https://openidconnect.googleapis.com/v1/userinfo"
        )
        self.GOOGLE_ALLOWED_EMAILS = [
            item.lower() for item in _env_list("GOOGLE_ALLOWED_EMAILS")
        ]
        self.GOOGLE_ALLOWED_DOMAINS = [
            item.lower().lstrip("@") for item in _env_list("GOOGLE_ALLOWED_DOMAINS")
        ]
        self.GOOGLE_SIGNUP_ENABLED = _env_bool("GOOGLE_SIGNUP_ENABLED", True)
        self.ALLOWED_ORIGINS = self.CORS_ORIGINS
        if overrides:
            for key, value in overrides.items():
                if key in ("DATABASE_PATH", "UPLOAD_DIR", "BACKUP_DIR") and value is not None:
                    value = Path(value).expanduser()
                setattr(self, key, value)

    def as_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def get_config(overrides: dict[str, Any] | None = None) -> Config:
    return Config(overrides)
