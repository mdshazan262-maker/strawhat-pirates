from __future__ import annotations

import logging
import time
import uuid
from types import SimpleNamespace
from typing import Any

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from app.config import get_config
from app.db import close_db, connect, run_migrations
from app.errors import ApiError
from app.rate_limit import RateLimitError, client_ip, limit
from app.routes.admin_content import admin_content_bp
from app.routes.admin_core import admin_core_bp
from app.routes.admin_media import admin_media_bp
from app.routes.auth import auth_bp
from app.routes.backups import backups_bp
from app.routes.google_auth import google_bp
from app.routes.platforms import platforms_bp
from app.routes.public import public_bp
from app.routes.site import ensure_default_og_image, site_bp
from app.seed import seed_database


def create_app(overrides: dict[str, Any] | None = None) -> Flask:
    cfg = get_config(overrides)
    cfg_dict = cfg.as_dict()
    for key in ("UPLOAD_DIR", "BACKUP_DIR"):
        path = cfg_dict[key]
        path.mkdir(parents=True, exist_ok=True)
    cfg_dict["DATABASE_PATH"].parent.mkdir(parents=True, exist_ok=True)
    (cfg_dict["UPLOAD_DIR"] / "thumbs").mkdir(parents=True, exist_ok=True)

    app = Flask(__name__)
    app.config.update(cfg_dict)
    app.config["MAX_CONTENT_LENGTH"] = (
        max(int(cfg.MAX_VIDEO_MB), int(cfg.MAX_IMAGE_MB)) * 1024 * 1024 + 12 * 1024 * 1024
    )
    app.config["PROPAGATE_EXCEPTIONS"] = False
    app.json.sort_keys = False
    app.json.ensure_ascii = False

    run_migrations(cfg.DATABASE_PATH)
    conn = connect(cfg.DATABASE_PATH)
    try:
        seed_database(conn, SimpleNamespace(**cfg_dict))
    finally:
        conn.close()
    ensure_default_og_image(cfg_dict)

    app.teardown_appcontext(close_db)

    app.register_blueprint(public_bp, url_prefix="/api/v1/public")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(google_bp, url_prefix="/api/v1/auth/google")
    app.register_blueprint(admin_core_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(admin_content_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(admin_media_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(platforms_bp, url_prefix="/api/v1")
    app.register_blueprint(backups_bp, url_prefix="/api/v1")
    app.register_blueprint(site_bp)

    allowed_origins = set(app.config["CORS_ORIGINS"])

    @app.before_request
    def _before():
        request.state_start = time.perf_counter()
        request.request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        if request.method == "OPTIONS":
            return ("", 204)
        if request.path.startswith("/api/v1/") and request.path != "/api/v1/health":
            limit("global", int(app.config["RATE_LIMIT_DEFAULT_PER_MIN"]), 60)
        return None

    @app.after_request
    def _after(response):
        origin = request.headers.get("Origin")
        if origin and origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-Request-ID"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            response.headers["Access-Control-Expose-Headers"] = "X-Request-ID, X-Response-Time-Ms"
            vary = response.headers.get("Vary", "")
            response.headers["Vary"] = f"{vary}, Origin".strip(", ")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers["X-Request-ID"] = getattr(request, "request_id", "")
        start = getattr(request, "state_start", None)
        if start is not None:
            response.headers["X-Response-Time-Ms"] = str(int((time.perf_counter() - start) * 1000))
        return response

    @app.errorhandler(ApiError)
    def _api_error(exc: ApiError):
        payload: dict[str, Any] = {"detail": exc.message}
        if exc.errors:
            payload["errors"] = exc.errors
        return jsonify(payload), exc.status

    @app.errorhandler(RateLimitError)
    def _rate_error(exc: RateLimitError):
        response = jsonify({"detail": str(exc)})
        response.status_code = 429
        response.headers["Retry-After"] = str(exc.retry_after)
        return response

    @app.errorhandler(413)
    def _too_large(_exc):
        limit_mb = max(int(app.config["MAX_VIDEO_MB"]), int(app.config["MAX_IMAGE_MB"]))
        return jsonify({"detail": f"Uploaded file is too large. The maximum size is {limit_mb} MB."}), 413

    @app.errorhandler(HTTPException)
    def _http_error(exc: HTTPException):
        if request.path.startswith("/api/") or request.path.startswith("/uploads/"):
            messages = {
                400: "The request could not be understood.",
                401: "Authentication required.",
                403: "You do not have permission to perform this action.",
                404: "Resource not found.",
                405: "Method not allowed.",
                409: "The request conflicts with the current state.",
                413: "Uploaded content is too large.",
                415: "Unsupported media type.",
            }
            detail = messages.get(exc.code, exc.description or "Request failed.")
            return jsonify({"detail": detail}), exc.code or 500
        return exc

    @app.errorhandler(Exception)
    def _unexpected(exc: Exception):
        app.logger.exception("Unhandled error request_id=%s path=%s", getattr(request, "request_id", ""), request.path)
        return jsonify({"detail": "An internal server error occurred.", "request_id": getattr(request, "request_id", "")}), 500

    @app.get("/health")
    def health():
        return jsonify(
            {
                "status": "ok",
                "service": "Strawhat Pirates Portfolio API",
                "version": "1.0.0",
                "database": "sqlite",
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )

    app.logger.setLevel(logging.INFO)
    return app
