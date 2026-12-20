"""Where uploaded files live: the uploads folder on a laptop, or a Cloudflare R2 bucket on a server.

Render's free plan wipes its disk on every deploy and restart, so a hosted API keeps files in R2 instead
(10 GB free). R2 is used once R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET are set;
otherwise files go to UPLOAD_DIR as before. Either way a file is (folder, key): the folder says what it is
("logos", "fonts", "post-images", "posts") and the key is the random name the store gave it.

R2 speaks Amazon S3's language. Each request is signed with the secret key (AWS Signature Version 4) so R2
knows it comes from us; that is the _signed_headers function below, done with the standard library.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx2
from fastapi import Response

from app.core.config import settings


class FileStoreError(Exception):
    """R2 couldn't be reached or refused the request."""


def check_key(key: str) -> str:
    """Keys are made by the stores; refuse anything that could step outside its folder."""
    if not key or "/" in key or "\\" in key or key.startswith("."):
        raise ValueError("bad storage key")
    return key


def uses_r2() -> bool:
    return all((settings.r2_account_id, settings.r2_access_key_id, settings.r2_secret_access_key, settings.r2_bucket))


def save(folder: str, key: str, data: bytes, content_type: str) -> None:
    check_key(key)
    if uses_r2():
        _r2("PUT", folder, key, data, content_type)
        return
    path = _disk(folder, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def read(folder: str, key: str) -> bytes | None:
    """The file's bytes, or None if there is no such file (or the key is malformed)."""
    try:
        check_key(key)
    except ValueError:
        return None
    if uses_r2():
        res = _r2("GET", folder, key)
        return res.content if res.status_code == 200 else None
    path = _disk(folder, key)
    return path.read_bytes() if path.is_file() else None


def delete(folder: str, key: str) -> None:
    try:
        check_key(key)
    except ValueError:
        return
    if uses_r2():
        _r2("DELETE", folder, key)
        return
    _disk(folder, key).unlink(missing_ok=True)


def download(data: bytes, media_type: str, *, filename: str | None = None, headers: dict | None = None) -> Response:
    """A stored file as an HTTP response; with a filename the browser offers to save it under that name."""
    extra = dict(headers or {})
    if filename:
        extra["Content-Disposition"] = f'attachment; filename="{filename.replace(chr(34), "")}"'
    return Response(content=data, media_type=media_type, headers=extra)


# ---------- the uploads folder ----------


def _disk(folder: str, key: str) -> Path:
    return Path(settings.upload_dir) / folder / key


# ---------- Cloudflare R2 ----------


def client() -> httpx2.Client:
    return httpx2.Client(timeout=30)


def _r2(method: str, folder: str, key: str, data: bytes = b"", content_type: str = "") -> httpx2.Response:
    host = f"{settings.r2_account_id}.r2.cloudflarestorage.com"
    path = f"/{settings.r2_bucket}/{folder}/{key}"
    headers = _signed_headers(method, host, path, data)
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with client() as http:
            res = http.request(method, f"https://{host}{path}", content=data or None, headers=headers)
    except httpx2.HTTPError as exc:
        raise FileStoreError(f"Couldn't reach Cloudflare R2 ({type(exc).__name__})") from exc
    if res.status_code >= 400 and not (method == "GET" and res.status_code == 404):
        raise FileStoreError(f"Cloudflare R2 refused {method} {folder}/{key} ({res.status_code}{_reason(res.text)})")
    return res


def _reason(body: str) -> str:
    """R2's own reason from its XML error, e.g. ": InvalidArgument, Credential access key has length 40, should
    be 32", so a wrong setting can be found from the message. Empty if there is none."""
    code = re.search(r"<Code>(.*?)</Code>", body)
    message = re.search(r"<Message>(.*?)</Message>", body)
    parts = [m.group(1)[:200] for m in (code, message) if m]
    return f": {', '.join(parts)}" if parts else ""


def _hmac(key: bytes, text: str) -> bytes:
    return hmac.new(key, text.encode(), hashlib.sha256).digest()


def _signed_headers(method: str, host: str, path: str, data: bytes, now: datetime | None = None) -> dict:
    """AWS Signature Version 4: a hash of the request, signed with a key derived from the secret and the day."""
    now = now or datetime.now(timezone.utc)
    stamp, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    body_hash = hashlib.sha256(data).hexdigest()
    signed = "host;x-amz-content-sha256;x-amz-date"
    request = "\n".join([method, path, "", f"host:{host}", f"x-amz-content-sha256:{body_hash}",
                         f"x-amz-date:{stamp}", "", signed, body_hash])
    scope = f"{day}/auto/s3/aws4_request"  # R2 uses the region name "auto"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(request.encode()).hexdigest()])
    key = ("AWS4" + settings.r2_secret_access_key).encode()
    for part in (day, "auto", "s3", "aws4_request"):
        key = _hmac(key, part)
    signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    return {
        "x-amz-date": stamp,
        "x-amz-content-sha256": body_hash,
        "Authorization": f"AWS4-HMAC-SHA256 Credential={settings.r2_access_key_id}/{scope}, "
                         f"SignedHeaders={signed}, Signature={signature}",
    }
