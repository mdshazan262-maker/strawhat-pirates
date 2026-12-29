from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from flask import current_app, request


class RateLimitError(Exception):
    def __init__(self, retry_after: int = 60) -> None:
        super().__init__("Too many requests. Please slow down and try again.")
        self.retry_after = retry_after


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if not current_app.config.get("RATE_LIMIT_ENABLED", True):
            return
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry = max(1, int(q[0] + window_seconds - now))
                raise RateLimitError(retry)
            q.append(now)
            # Opportunistic cleanup so memory stays bounded.
            if len(self._hits) > 5000:
                for k in list(self._hits.keys()):
                    bucket = self._hits[k]
                    if not bucket or bucket[-1] <= cutoff:
                        self._hits.pop(k, None)


rate_limiter = RateLimiter()


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.remote_addr or "unknown")[:64]


def limit(bucket: str, limit_count: int, window_seconds: int = 60) -> None:
    rate_limiter.check(f"{bucket}:{client_ip()}", limit_count, window_seconds)
