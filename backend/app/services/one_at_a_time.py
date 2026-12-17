"""One AI run at a time for the same campaign or post.

Generating drafts can take a while, so a second click (or a second tab) used to start a second run, and both
runs added posts: a campaign ended up with two drafts per channel. While a run holds its key, the same request
gets 409 at once instead. The keys live in this API process, which is how the app is deployed.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

_running: set[str] = set()
_lock = threading.Lock()


@contextmanager
def one_at_a_time(key: str, busy: str) -> Iterator[None]:
    """Run the block only if nothing else holds ``key``; otherwise 409 with the ``busy`` message."""
    with _lock:
        if key in _running:
            raise HTTPException(409, busy)
        _running.add(key)
    try:
        yield
    finally:
        with _lock:
            _running.discard(key)
