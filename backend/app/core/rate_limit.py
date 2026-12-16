"""Small in-memory limiters for sign-in and sign-up.

After ``limit`` recorded attempts for a key within ``window`` seconds, further
attempts get 429 until the oldest one ages out. State lives in this process
only, which is enough for one API server; several servers would need a shared
store. Behind a reverse proxy, run uvicorn with --proxy-headers so the address
is the client's, not the proxy's.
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


# Failed sign-ins for one email from one address.
login_failures = FailureLimiter()
# Failed sign-ins from one address across every email, so one address can't try many accounts.
login_address_failures = FailureLimiter(limit=30)
# Every sign-up from one address, successful or not: each makes an account and a workspace.
signup_attempts = FailureLimiter(limit=10, window=60 * 60)

LIMITERS = (login_failures, login_address_failures, signup_attempts)
