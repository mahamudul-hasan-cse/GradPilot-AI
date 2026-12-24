"""Redis-backed rate limiting with an in-process fallback."""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from dataclasses import dataclass

import redis.asyncio as redis

from app.core.config import settings

_MEMORY_LOCK = asyncio.Lock()
_MEMORY_BUCKETS: dict[str, list[float]] = defaultdict(list)


@dataclass
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after_seconds: int = 0


class RateLimiter:
    def __init__(self) -> None:
        self._client: redis.Redis | None = None
        self._enabled = settings.redis_enabled

    async def _get_client(self) -> redis.Redis | None:
        if not self._enabled:
            return None
        if self._client is None:
            try:
                self._client = redis.from_url(settings.redis_url, encoding="utf-8", decode_responses=True)
                await self._client.ping()
            except Exception:
                self._client = None
        return self._client

    async def consume(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        """Record one use and return whether the limit allows it."""

        if limit <= 0:
            return RateLimitResult(allowed=True, remaining=limit)

        client = await self._get_client()
        if client is not None:
            return await self._consume_redis(client, key, limit=limit, window_seconds=window_seconds)
        return await self._consume_memory(key, limit=limit, window_seconds=window_seconds)

    async def reset(self, key: str) -> None:
        client = await self._get_client()
        if client is not None:
            await client.delete(key)
            return
        async with _MEMORY_LOCK:
            _MEMORY_BUCKETS.pop(key, None)

    async def _consume_redis(
        self, client: redis.Redis, key: str, *, limit: int, window_seconds: int
    ) -> RateLimitResult:
        now = int(time.time())
        window_key = f"rl:{key}:{now // window_seconds}"
        count = await client.incr(window_key)
        if count == 1:
            await client.expire(window_key, window_seconds + 1)
        if count > limit:
            ttl = await client.ttl(window_key)
            return RateLimitResult(
                allowed=False,
                remaining=0,
                retry_after_seconds=max(int(ttl), 1),
            )
        return RateLimitResult(allowed=True, remaining=max(limit - count, 0))

    async def _consume_memory(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        now = time.monotonic()
        cutoff = now - window_seconds
        async with _MEMORY_LOCK:
            bucket = _MEMORY_BUCKETS[key]
            _MEMORY_BUCKETS[key] = [t for t in bucket if t >= cutoff]
            if len(_MEMORY_BUCKETS[key]) >= limit:
                oldest = min(_MEMORY_BUCKETS[key]) if _MEMORY_BUCKETS[key] else now
                retry_after = max(int(window_seconds - (now - oldest)), 1)
                return RateLimitResult(allowed=False, remaining=0, retry_after_seconds=retry_after)
            _MEMORY_BUCKETS[key].append(now)
            return RateLimitResult(allowed=True, remaining=max(limit - len(_MEMORY_BUCKETS[key]), 0))


_limiter_singleton: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    global _limiter_singleton
    if _limiter_singleton is None:
        _limiter_singleton = RateLimiter()
    return _limiter_singleton