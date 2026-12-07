"""Post images from Cloudflare Workers AI (FLUX.1 schnell), without the network."""

from __future__ import annotations

import base64
import json
from dataclasses import replace

import httpx2
import pytest
from sqlalchemy import select

from app.core import config
from app.main import app
from app.models import LLMCall, Workspace
from app.services import image_gen
from app.services.image_gen import CloudflareImageProvider, ImageGenerator, get_image_generator

PIECES = "/api/v1/pieces"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


@pytest.fixture(autouse=True)
def uploads(tmp_path, monkeypatch):
    """Images go to a temporary folder; by default the server has no Cloudflare keys."""
    monkeypatch.setattr(image_gen, "settings", replace(config.settings, upload_dir=tmp_path))
    app.dependency_overrides[get_image_generator] = lambda: ImageGenerator(None)
    yield tmp_path
    app.dependency_overrides.pop(get_image_generator, None)


def use_cloudflare(status=200, body=None, calls: list | None = None):
    """Make Cloudflare answer with this status and JSON body (a JPEG by default)."""
    body = body if body is not None else {"result": {"image": base64.b64encode(JPEG).decode()}, "success": True}

    def handler(request):
        if calls is not None:
            calls.append({"url": str(request.url), "json": json.loads(request.content),
                          "auth": request.headers.get("authorization")})
        return httpx2.Response(status, json=body)

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    provider = CloudflareImageProvider("acct", "token", "@cf/black-forest-labs/flux-1-schnell", client)
    app.dependency_overrides[get_image_generator] = lambda: ImageGenerator(provider)


def make_image(client, auth, piece_id, who="creator", style=""):
    return client.post(f"{PIECES}/{piece_id}/image", json={"style": style}, headers=auth(who))


def test_an_image_is_generated_stored_and_served(client, db, auth, refs):
    """200: the post gets an image_url, the file downloads as JPEG, one generation is used and logged."""
    calls: list = []
    use_cloudflare(calls=calls)
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    res = make_image(client, auth, refs.pieces["blog_draft"], style="flat illustration")
    assert res.status_code == 200
    url = res.json()["image_url"]
    assert url == f"{PIECES}/{refs.pieces['blog_draft']}/image"
    assert calls[0]["url"].endswith("/accounts/acct/ai/run/@cf/black-forest-labs/flux-1-schnell")
    assert calls[0]["auth"] == "Bearer token" and "flat illustration" in calls[0]["json"]["prompt"]
    image = client.get(url, headers=auth("approver"))
    assert image.status_code == 200 and image.headers["content-type"] == "image/jpeg" and image.content == JPEG
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    db.refresh(workspace)
    assert workspace.generations_used == used + 1
    log = db.scalars(select(LLMCall).where(LLMCall.purpose == "image")).one()
    assert log.provider == "cloudflare" and log.success


def test_a_new_image_replaces_the_old_file(client, auth, refs, uploads):
    """Generating again keeps one file per post."""
    use_cloudflare()
    make_image(client, auth, refs.pieces["blog_draft"])
    make_image(client, auth, refs.pieces["blog_draft"])
    assert len(list((uploads / "images").iterdir())) == 1


def test_without_keys_the_server_says_so(client, auth, refs):
    """503 naming the settings to add when Cloudflare isn't set up."""
    res = make_image(client, auth, refs.pieces["blog_draft"])
    assert res.status_code == 503 and "CLOUDFLARE_API_TOKEN" in res.json()["detail"]


def test_a_provider_failure_is_a_502_and_is_logged(client, db, auth, refs):
    """502 when Cloudflare errors; the failed attempt is in llm_calls and the post has no image."""
    use_cloudflare(status=500, body={"success": False})
    res = make_image(client, auth, refs.pieces["blog_draft"])
    assert res.status_code == 502
    log = db.scalars(select(LLMCall).where(LLMCall.purpose == "image")).one()
    assert not log.success and "500" in log.error
    assert client.get(f"{PIECES}/{refs.pieces['blog_draft']}/image", headers=auth("creator")).status_code == 404


def test_only_editable_posts_get_images(client, auth, refs):
    """409 for a post in review; 403 for the Approver; 404 from another workspace."""
    use_cloudflare()
    assert make_image(client, auth, refs.pieces["linkedin_review"]).status_code == 409
    assert make_image(client, auth, refs.pieces["blog_draft"], "approver").status_code == 403
    assert make_image(client, auth, refs.pieces["blog_draft"], "omar").status_code == 404


def test_images_stop_when_the_quota_is_used_up(client, db, auth, refs):
    """429 when the workspace has no generations left."""
    use_cloudflare()
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota
    db.commit()
    assert make_image(client, auth, refs.pieces["blog_draft"]).status_code == 429
