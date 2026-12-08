"""Signed access tokens and opaque refresh tokens.

An access token is a short-lived JWT (HS256, SECRET_KEY) that names the user.
A refresh token is a random string; only its SHA-256 hash is stored, so a
database leak can't be replayed. Each refresh replaces the token it used.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta

import jwt

from app.core.config import settings
from app.models import utcnow

ALGORITHM = "HS256"


class InvalidToken(Exception):
    """The token is missing, malformed, expired, signed with another key or of the wrong type."""


def create_access_token(user_id: int, now: datetime | None = None) -> str:
    now = now or utcnow()
    payload = {
        "sub": str(user_id),
        "typ": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """The user id inside a valid access token, or InvalidToken."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]})
    except jwt.ExpiredSignatureError as exc:
        raise InvalidToken("Your session has expired; sign in again, or swap your refresh_token for new tokens "
                           "at /api/v1/auth/refresh") from exc
    except jwt.PyJWTError as exc:
        raise InvalidToken("That token isn't valid (it may be from before the API restarted with a new "
                           "SECRET_KEY, or cut short when pasting); sign in again and send the whole "
                           "access_token") from exc
    if payload.get("typ") != "access":
        raise InvalidToken("That isn't an access token; send the access_token, not the refresh_token")
    try:
        return int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise InvalidToken("That token isn't valid; sign in again") from exc


def new_secret_token() -> str:
    """A random, URL-safe token for refresh tokens and invite links."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def refresh_expiry(now: datetime | None = None) -> datetime:
    return (now or utcnow()) + timedelta(days=settings.refresh_token_days)
