"""Brand-kit font files, kept exactly as uploaded by file_store (the uploads folder, or Cloudflare R2).

Like logos, the type is decided from the file's first bytes (every font format starts with its own
signature), and the stored name is random, so an upload can't choose a path.
"""

from __future__ import annotations

import uuid
from app.services import file_store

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


FOLDER = "fonts"


def save(data: bytes, content_type: str) -> str:
    """Store the file and return its storage key (a random file name)."""
    key = uuid.uuid4().hex + FORMATS[content_type][0]
    file_store.save(FOLDER, key, data, content_type)
    return key


def read(key: str) -> bytes | None:
    return file_store.read(FOLDER, key)


def delete(key: str) -> None:
    file_store.delete(FOLDER, key)
