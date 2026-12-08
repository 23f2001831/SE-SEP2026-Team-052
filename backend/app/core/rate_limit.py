"""Small in-memory limiters: failed sign-ins, and AI requests per person.

After ``limit`` failures for the same email from the same address within
``window`` seconds, further attempts get 429 until the oldest failure ages out.
A successful sign-in clears the count. State lives in this process only, which
is enough for one API server; several servers would need a shared store.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock


class FailureLimiter:
    def __init__(self, limit: int = 5, window: float = 15 * 60):
        self.limit, self.window = limit, window
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def retry_after(self, key: str, now: float | None = None) -> int:
        """Seconds until ``key`` may try again; 0 when it may try now."""
        now = time.monotonic() if now is None else now
        with self._lock:
            failures = self._prune(key, now)
            if len(failures) < self.limit:
                return 0
            return max(1, int(failures[0] + self.window - now) + 1)

    def fail(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            self._prune(key, now).append(now)

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)

    def _prune(self, key: str, now: float) -> deque[float]:
        failures = self._failures[key]
        while failures and failures[0] <= now - self.window:
            failures.popleft()
        return failures


login_failures = FailureLimiter()


class RequestLimiter:
    """At most ``limit`` requests per ``window`` seconds for each key; the next one waits for the oldest to age out."""

    def __init__(self, limit: int, window: float = 60):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def hit(self, key: str, now: float | None = None) -> int:
        """Count a request; 0 when it may go ahead, else the seconds until it may (and it isn't counted)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(1, int(hits[0] + self.window - now) + 1)
            hits.append(now)
            return 0

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()
