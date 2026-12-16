"""Password hashing with Argon2id. Plain passwords are never stored or logged."""

from __future__ import annotations

from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


@lru_cache(maxsize=1)
def _decoy_hash() -> str:
    return _hasher.hash("a decoy that matches no account")


def verify_decoy(password: str) -> bool:
    """Spend the time a real check takes, then fail: an unknown email is refused as slowly as a wrong password."""
    verify_password(password, _decoy_hash())
    return False


def needs_rehash(hashed: str) -> bool:
    """True when the hash was made with weaker settings than today's."""
    return _hasher.check_needs_rehash(hashed)
