"""Brand-kit logo files, kept by file_store (the uploads folder, or Cloudflare R2).

Logos are stored exactly as uploaded and never regenerated (M1, C3). The type
is decided from the file's first bytes, not from its name or the browser's
claim, and the stored name is random, so an upload can't choose a path.
"""

from __future__ import annotations

import re
import uuid
from app.services import file_store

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


# An SVG is XML and can carry script. Besides the headers sent on download, an upload is refused if anything
# in the WHOLE file could run code or fetch something from outside the file.
_SVG_BANNED = (b"<script", b"<foreignobject", b"<iframe", b"<embed", b"<object", b"<!entity",
               b"javascript", b"vbscript", b"data:text", b"@import", b"<set", b"<animate")
_SVG_EVENT_HANDLER = re.compile(rb"[\s\"'/]on[a-z]+\s*=")
_SVG_HREF = re.compile(rb"href\s*=\s*[\"']?([^\"'>\s]*)")
_SVG_URL = re.compile(rb"url\(\s*[\"']?([^)\"']*)")


def svg_is_safe(data: bytes) -> bool:
    """False if the SVG has script, event handlers, embedded objects or links to anything outside the file."""
    text = data.lower()
    if any(word in text for word in _SVG_BANNED) or _SVG_EVENT_HANDLER.search(text):
        return False
    for pattern in (_SVG_HREF, _SVG_URL):
        for match in pattern.finditer(text):
            if not match.group(1).strip().startswith((b"#", b"data:image/")):
                return False
    return True


FOLDER = "logos"


def save(data: bytes, content_type: str) -> str:
    """Store the file and return its storage key (a random file name)."""
    key = uuid.uuid4().hex + FORMATS[content_type][0]
    file_store.save(FOLDER, key, data, content_type)
    return key


def read(key: str) -> bytes | None:
    return file_store.read(FOLDER, key)


def delete(key: str) -> None:
    file_store.delete(FOLDER, key)
