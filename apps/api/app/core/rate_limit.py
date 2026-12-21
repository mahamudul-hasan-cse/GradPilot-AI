"""Simple in-process rate limiting for public write endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

_LOCK = threading.Lock()
_HITS: dict[str, deque[float]] = defaultdict(deque)


def client_key(request: Request, *, prefix: str) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    host = forwarded or (request.client.host if request.client else "unknown")
    return f"{prefix}:{host}"


def enforce_rate_limit(request: Request, *, prefix: str, max_requests: int, window_seconds: int) -> None:
    key = client_key(request, prefix=prefix)
    now = time.monotonic()
    cutoff = now - window_seconds
    with _LOCK:
        bucket = _HITS[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
            )
        bucket.append(now)


def reset_rate_limits_for_tests() -> None:
    with _LOCK:
        _HITS.clear()