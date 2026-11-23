"""Brand-kit logo files on disk.

Logos are stored exactly as uploaded and never regenerated (M1, C3). The type
is decided from the file's first bytes, not from its name or the browser's
claim, and the stored name is random, so an upload can't choose a path.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings

# content type -> (extension, check on the first bytes)
FORMATS = {
    "image/png": (".png", lambda head: head.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/jpeg": (".jpg", lambda head: head.startswith(b"\xff\xd8\xff")),
    "image/webp": (".webp", lambda head: head[:4] == b"RIFF" and head[8:12] == b"WEBP"),
    "image/svg+xml": (".svg", lambda head: b"<svg" in head[:1024].lower()),
}


def detect(data: bytes) -> str | None:
    """The content type the bytes really are, or None if they aren't an allowed image."""
    for content_type, (_, matches) in FORMATS.items():
        if matches(data[:1024]):
            return content_type
    return None


def directory() -> Path:
    path = Path(settings.upload_dir) / "logos"
    path.mkdir(parents=True, exist_ok=True)
    return path


def save(data: bytes, content_type: str) -> str:
    """Write the file and return its storage key (a random file name)."""
    key = uuid.uuid4().hex + FORMATS[content_type][0]
    (directory() / key).write_bytes(data)
    return key


def path_for(key: str) -> Path:
    # Keys are made by save(); refuse anything that could step outside the folder.
    if "/" in key or "\\" in key or key.startswith("."):
        raise ValueError("bad storage key")
    return directory() / key


def delete(key: str) -> None:
    path_for(key).unlink(missing_ok=True)
