"""Security headers on every response, and a cap on request size.

Both are plain ASGI middleware, so they also cover errors FastAPI answers itself (401, 404, 422) and
streamed responses such as logo downloads. A header a route sets itself (the logo's own CSP) is kept.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from starlette.exceptions import HTTPException

from app.core.config import settings

Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]

# The API only returns JSON and files, so nothing may load, run or frame it.
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
# Swagger UI and ReDoc load their scripts and styles from jsDelivr, ReDoc its fonts from Google, and
# both run an inline bootstrap script; "Try it out" calls this API.
DOCS_CSP = (
    "default-src 'none'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src 'self' data: https://fastapi.tiangolo.com https://cdn.redoc.ly; "
    "connect-src 'self'; worker-src blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
)
DOCS_PATHS = ("/docs", "/redoc")

HEADERS = {
    "x-content-type-options": "nosniff",  # never guess a response's type (uploaded images, JSON)
    "x-frame-options": "DENY",  # older browsers' version of frame-ancestors 'none'
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()",
}
HSTS = "max-age=31536000; includeSubDomains"


def security_headers(path: str, production: bool) -> dict[str, str]:
    """The headers a response to ``path`` gets unless the route already set them."""
    headers = dict(HEADERS)
    headers["content-security-policy"] = DOCS_CSP if path.startswith(DOCS_PATHS) else API_CSP
    if path.startswith("/api/"):
        # Signed-in data: never kept by the browser's or a proxy's cache.
        headers["cache-control"] = "no-store"
    if production:
        headers["strict-transport-security"] = HSTS
    return headers


class SecurityHeaders:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        extra = security_headers(scope["path"], settings.is_production)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", [])}
                message["headers"] = list(message.get("headers", [])) + [
                    (name.encode(), value.encode()) for name, value in extra.items() if name.encode() not in present
                ]
            await send(message)

        await self.app(scope, receive, send_with_headers)


def body_limit(content_type: str) -> int:
    """The largest body accepted: a logo plus form fields for uploads, otherwise MAX_REQUEST_BYTES."""
    if content_type.startswith("multipart/form-data"):
        return settings.max_logo_bytes + 64 * 1024
    return settings.max_request_bytes


class BodySizeLimit:
    """Answers 413 before the app reads a body that is too large, declared or not (chunked uploads)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = {name.lower(): value for name, value in scope.get("headers", [])}
        limit = body_limit(headers.get(b"content-type", b"").decode("latin-1").lower())
        declared = headers.get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await _too_large(send, limit)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    # Raised while the route reads its body; FastAPI passes HTTPException through as is.
                    raise HTTPException(413, _too_large_detail(limit))
            return message

        await self.app(scope, limited_receive, send)


def _too_large_detail(limit: int) -> str:
    return f"The request is too large; the limit is {limit // 1024} KB"


async def _too_large(send: Send, limit: int) -> None:
    body = json.dumps({"detail": _too_large_detail(limit)}).encode()
    await send({"type": "http.response.start", "status": 413,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
    await send({"type": "http.response.body", "body": body})
