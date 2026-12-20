"""Turns a crash inside a route into a JSON error the browser can read.

Without this, an unexpected error leaves the app as a bare 500 from the outermost layer, which has no CORS
headers, so the website can't read it and shows only "Network Error". Added inside CORS, this answers
instead: 503 when the file store (Cloudflare R2) failed, saying so, and 500 for anything else. The full
error still goes to the server log.
"""

from __future__ import annotations

import json
import logging

from app.core.hardening import ASGIApp, Message, Receive, Scope, Send
from app.services.file_store import FileStoreError

log = logging.getLogger("uvicorn.error")

CRASHED = "Something went wrong on the server; the details are in the server log. Try again in a moment"


def error_for(exc: Exception) -> tuple[int, str]:
    """The status and message the browser gets for an error no route handled."""
    if isinstance(exc, FileStoreError):
        return 503, f"The file couldn't be stored: {exc}"
    return 500, CRASHED


class ReadableErrors:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def watch(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except Exception as exc:
            log.exception("%s %s failed", scope.get("method"), scope.get("path"))
            if started:  # part of the answer is already sent; nothing better can be done
                raise
            status, detail = error_for(exc)
            body = json.dumps({"detail": detail}).encode()
            await send({"type": "http.response.start", "status": status,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
