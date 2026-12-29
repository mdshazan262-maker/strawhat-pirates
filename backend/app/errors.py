from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, errors: list[dict[str, str]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or []


def clean_str(value: Any, max_len: int = 5000) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    value = value.replace("\x00", "").strip()
    return value[:max_len]


def clean_multiline(value: Any, max_len: int = 20000) -> str:
    text = clean_str(value, max_len)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\n{4,}", "\n\n\n", text).strip()


def clean_list(value: Any, *, max_items: int = 60, max_len: int = 400) -> list[str]:
    if isinstance(value, str):
        raw_items = value.replace("\r", "").split("\n")
    elif isinstance(value, list):
        raw_items = value
    else:
        raw_items = []
    items: list[str] = []
    seen: set[str] = set()
    for raw in raw_items:
        if isinstance(raw, dict):
            raw = raw.get("title") or raw.get("name") or raw.get("label") or ""
        item = clean_str(raw, max_len)
        if item and item not in seen:
            seen.add(item)
            items.append(item)
        if len(items) >= max_items:
            break
    return items


def clean_faqs(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    out: list[dict[str, str]] = []
    for item in value[:40]:
        if not isinstance(item, dict):
            continue
        q = clean_str(item.get("question"), 300)
        a = clean_str(item.get("answer"), 3000)
        if q and a:
            out.append({"question": q, "answer": a})
    return out


def clean_features(value: Any) -> list[dict[str, str]]:
    if isinstance(value, str):
        items = [{"title": line.strip()} for line in value.split("\n") if line.strip()]
    elif isinstance(value, list):
        items = value
    else:
        items = []
    out: list[dict[str, str]] = []
    for item in items[:60]:
        if isinstance(item, dict):
            title = clean_str(item.get("title") or item.get("name"), 200)
            desc = clean_str(item.get("description") or item.get("desc"), 2000)
        else:
            title = clean_str(item, 200)
            desc = ""
        if title:
            out.append({"title": title, "description": desc})
    return out


def clean_id_list(value: Any, *, max_items: int = 200) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        text = clean_str(item, 64)
        if text and text not in out:
            out.append(text)
        if len(out) >= max_items:
            break
    return out


def clean_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def clean_int(value: Any, default: int | None = None, *, minimum: int | None = None, maximum: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    if minimum is not None and number < minimum:
        number = minimum
    if maximum is not None and number > maximum:
        number = maximum
    return number


def clean_float(value: Any, *, minimum: float | None = None, maximum: float | None = None) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    if minimum is not None and number < minimum:
        return None
    if maximum is not None and number > maximum:
        return None
    return round(number, 2)


def valid_email(value: Any) -> str | None:
    email = clean_str(value, 254).lower()
    if not email:
        return None
    try:
        result = validate_email(email, check_deliverability=False)
        return result.normalized.lower()
    except EmailNotValidError:
        return None


def valid_url(value: Any, *, allow_relative: bool = False, max_len: int = 1200) -> str | None:
    url = clean_str(value, max_len)
    if not url:
        return ""
    if allow_relative and url.startswith("/") and not url.startswith("//"):
        return url
    try:
        parsed = urlparse(url)
        if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
            return url
    except Exception:
        return None
    return None


def is_safe_external_url(url: str | None) -> bool:
    if not url:
        return False
    try:
        parsed = urlparse(url)
        return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def pagination_args(args, default_limit: int = 24, max_limit: int = 100) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        limit = int(args.get("limit", default_limit))
    except (TypeError, ValueError):
        limit = default_limit
    limit = max(1, min(limit, max_limit))
    return page, limit
