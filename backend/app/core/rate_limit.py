"""Simple in-memory per-connection token-bucket rate limiter."""

from __future__ import annotations

import threading
import time

from app.core.errors import RateLimitedError


class ConnectionRateLimiter:
    """Prevents runaway loops or excessive API calls per connection."""

    def __init__(self, default_per_minute: int = 60) -> None:
        self._default_per_minute = max(1, default_per_minute)
        self._lock = threading.Lock()
        self._buckets: dict[str, list[float]] = {}

    def check(self, connection_id: str, limit_per_minute: int | None = None) -> None:
        limit = max(1, limit_per_minute or self._default_per_minute)
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            timestamps = [t for t in self._buckets.get(connection_id, []) if t > cutoff]
            if len(timestamps) >= limit:
                self._buckets[connection_id] = timestamps
                raise RateLimitedError(
                    f"Rate limit exceeded for connection '{connection_id}' ({limit}/min).",
                    details={"connection_id": connection_id, "limit_per_minute": limit},
                )
            timestamps.append(now)
            self._buckets[connection_id] = timestamps

    def reset(self, connection_id: str | None = None) -> None:
        with self._lock:
            if connection_id is None:
                self._buckets.clear()
            else:
                self._buckets.pop(connection_id, None)
