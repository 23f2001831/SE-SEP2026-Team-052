"""Brand-kit font files on disk, kept exactly as uploaded.

Like logos, the type is decided from the file's first bytes (every font format starts with its own
signature), and the stored name is random, so an upload can't choose a path.
"""

from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings

# content type -> (extension, the signatures a file of that type starts with)
FORMATS = {
    "font/ttf": (".ttf", (b"\x00\x01\x00\x00", b"true")),
    "font/otf": (".otf", (b"OTTO",)),
    "font/woff": (".woff", (b"wOFF",)),
    "font/woff2": (".woff2", (b"wOF2",)),
}


def detect(data: bytes) -> str | None:
    """The font type the bytes really are, or None if they aren't a font."""
    for content_type, (_, signatures) in FORMATS.items():
        if data.startswith(signatures):
            return content_type
    return None


def directory() -> Path:
    path = Path(settings.upload_dir) / "fonts"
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
