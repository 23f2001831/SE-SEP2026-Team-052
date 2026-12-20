"""Uploaded files: the uploads folder on a laptop, a Cloudflare R2 bucket on a server (through a fake R2 here)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import httpx2
import pytest

from app.core import config
from app.services import file_store

PNG = b"\x89PNG\r\n\x1a\n-fake-image-bytes"


def test_files_round_trip_through_the_uploads_folder(uploads_folder):
    """Without R2 settings a file is saved under UPLOAD_DIR/folder/key, read back, and deleted."""
    file_store.save("logos", "abc.png", PNG, "image/png")
    assert (uploads_folder / "logos" / "abc.png").read_bytes() == PNG
    assert file_store.read("logos", "abc.png") == PNG
    file_store.delete("logos", "abc.png")
    assert file_store.read("logos", "abc.png") is None


def test_a_key_that_could_leave_its_folder_is_refused():
    """Keys come from the stores; anything with a slash or a leading dot is refused on save and treated as missing."""
    with pytest.raises(ValueError):
        file_store.save("logos", "../secret.png", PNG, "image/png")
    assert file_store.read("logos", "..\\secret.png") is None
    file_store.delete("logos", ".env")  # does nothing, raises nothing


class FakeR2:
    """A bucket in a dict, answering PUT, GET and DELETE like R2 does; keeps every request it got."""

    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        path = request.url.path
        if request.method == "PUT":
            self.objects[path] = request.content
            return httpx2.Response(200)
        if request.method == "GET":
            return httpx2.Response(200, content=self.objects[path]) if path in self.objects else httpx2.Response(404)
        self.objects.pop(path, None)
        return httpx2.Response(204)


@pytest.fixture
def r2(monkeypatch):
    """R2 settings filled in, and every R2 call answered by a FakeR2."""
    fake = FakeR2()
    with_r2 = replace(config.settings, r2_account_id="acct", r2_access_key_id="KEYID",
                      r2_secret_access_key="secret", r2_bucket="vibe-files")
    monkeypatch.setattr(file_store, "settings", with_r2)
    monkeypatch.setattr(file_store, "client", lambda: httpx2.Client(transport=httpx2.MockTransport(fake)))
    return fake


def test_with_r2_settings_files_go_to_the_bucket_with_signed_requests(r2, uploads_folder):
    """With R2 set, a file is PUT to /bucket/folder/key with a signed Authorization header, read back and deleted."""
    file_store.save("post-images", "abc.png", PNG, "image/png")

    put = r2.requests[0]
    assert str(put.url) == "https://acct.r2.cloudflarestorage.com/vibe-files/post-images/abc.png"
    assert put.headers["Content-Type"] == "image/png"
    assert put.headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=KEYID/")
    assert "/auto/s3/aws4_request" in put.headers["Authorization"]
    assert not (uploads_folder / "post-images").exists()  # nothing written to the disk
    assert file_store.read("post-images", "abc.png") == PNG
    file_store.delete("post-images", "abc.png")
    assert file_store.read("post-images", "abc.png") is None


def test_the_signature_depends_on_the_body_and_the_secret(r2, monkeypatch):
    """The same request signs the same way; a changed body or secret gives a different signature."""
    when = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)

    def sign(data: bytes) -> str:
        return file_store._signed_headers("PUT", "acct.r2.cloudflarestorage.com", "/vibe-files/logos/a.png",
                                          data, when)["Authorization"]

    first = sign(PNG)
    assert sign(PNG) == first and "20261220/auto/s3/aws4_request" in first
    assert sign(PNG + b"!") != first
    monkeypatch.setattr(file_store, "settings", replace(file_store.settings, r2_secret_access_key="other"))
    assert sign(PNG) != first


def test_an_r2_refusal_is_a_plain_error(r2, monkeypatch):
    """If R2 refuses a save, the error says so instead of failing silently."""
    monkeypatch.setattr(file_store, "client",
                        lambda: httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(403))))
    with pytest.raises(file_store.FileStoreError, match="refused PUT logos/a.png"):
        file_store.save("logos", "a.png", PNG, "image/png")


def test_an_r2_refusal_names_r2s_own_reason(r2, monkeypatch):
    """R2's error code and message are in the error, so a wrong key or bucket setting can be spotted."""
    xml = ("<?xml version=\"1.0\" encoding=\"UTF-8\"?><Error><Code>InvalidArgument</Code>"
           "<Message>Credential access key has length 40, should be 32</Message></Error>")
    monkeypatch.setattr(file_store, "client",
                        lambda: httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(400, text=xml))))
    with pytest.raises(file_store.FileStoreError,
                       match=r"\(400: InvalidArgument, Credential access key has length 40, should be 32\)"):
        file_store.save("post-images", "a.jpg", PNG, "image/jpeg")
