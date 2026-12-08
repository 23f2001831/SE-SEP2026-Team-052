"""The error body every endpoint returns, and helpers to document it in OpenAPI.

Errors are ``{"detail": "A sentence saying what went wrong"}`` with the HTTP
status that says what kind of error it is. Validation errors (422) keep
FastAPI's own body, which lists each invalid field.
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
    413: "The upload is larger than allowed.",
    415: "The upload's file type isn't allowed.",
    429: "Too many attempts or the workspace's quota is used up; try again later.",
    502: "The AI provider failed and no fallback could answer.",
    503: "A service this needs is not set up on the server (for example, no image generation keys).",
}


class ErrorOut(BaseModel):
    detail: str


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI ``responses`` for the error statuses an endpoint can return."""
    return {code: {"model": ErrorOut, "description": ERROR_MEANINGS[code]} for code in codes}
