"""The error body every endpoint returns, and helpers to document it in OpenAPI.

Errors are ``{"detail": "A sentence saying what went wrong"}`` with the HTTP
status that says what kind of error it is. Validation errors (422) come in two
shapes: FastAPI's own body, which lists each invalid field, or this sentence
when a route rejects the input itself. ``app.core.openapi`` documents both.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

ERROR_MEANINGS = {
    400: "The request can't be processed as sent.",
    401: "Not signed in, or the token is missing, invalid or expired.",
    403: "Signed in, but this account or role isn't allowed to do this, or the account or workspace is suspended.",
    404: "Not found, or not in your workspace.",
    409: "Conflicts with the current state, for example a duplicate or a post in the wrong status.",
    413: "The request or upload is larger than allowed.",
    415: "The upload's file type isn't allowed.",
    422: "The request failed input validation or a domain-level validation rule.",
    429: "Too many attempts or the workspace's quota is used up; try again later.",
    502: "The AI provider failed and no fallback could answer.",
    503: "An external integration or image service is not configured or unavailable.",
}


class ErrorOut(BaseModel):
    detail: str


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI ``responses`` for the error statuses an endpoint can return."""
    unknown = [code for code in codes if code not in ERROR_MEANINGS]
    if unknown:
        raise ValueError(f"No error description registered for HTTP {unknown}")
    return {code: {"model": ErrorOut, "description": ERROR_MEANINGS[code]} for code in codes}
