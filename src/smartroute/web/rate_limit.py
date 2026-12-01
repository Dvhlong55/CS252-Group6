"""Thread-safe in-memory sliding-window rate limiter."""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowRateLimiter:
    """Bounds request counts per (bucket, client_key) over a rolling window."""

    _MAX_BUCKETS = 2048

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._window_by_key: dict[tuple[str, str], float] = {}

    def allow(self, bucket: str, client_key: str, *, limit: int, window_seconds: float) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_key)
        with self._lock:
            if len(self._hits) >= self._MAX_BUCKETS:
                stale = [
                    k for k, dq in self._hits.items()
                    if not dq or dq[-1] <= now - self._window_by_key.get(k, window_seconds)
                ]
                for k in stale:
                    self._hits.pop(k, None)
                    self._window_by_key.pop(k, None)
            q = self._hits.get(key)
            if q is None:
                q = deque()
                self._hits[key] = q
            self._window_by_key[key] = max(self._window_by_key.get(key, 0.0), window_seconds)
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._window_by_key.clear()
