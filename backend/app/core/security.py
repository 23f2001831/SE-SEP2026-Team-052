from datetime import datetime, timedelta, timezone

from jose import jwt
from pwdlib import PasswordHash

from .config import settings

_ALGORITHM = "HS256"

_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return _password_hash.verify(password, hashed)


def _expires_at(minutes: int | None = None, days: int | None = None) -> datetime:
    now = datetime.now(timezone.utc)
    if days is not None:
        return now + timedelta(days=days)
    return now + timedelta(minutes=minutes or 0)


def create_access_token(subject: str) -> str:
    payload = {
        "sub": subject,
        "type": "access",
        "exp": _expires_at(minutes=settings.ACCESS_EXPIRE_MIN),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=_ALGORITHM)


def create_refresh_token(subject: str) -> str:
    payload = {
        "sub": subject,
        "type": "refresh",
        "exp": _expires_at(days=settings.REFRESH_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=_ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.JWT_SECRET, algorithms=[_ALGORITHM])
