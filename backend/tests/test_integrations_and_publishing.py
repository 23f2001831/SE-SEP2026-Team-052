"""Post images, social integrations, timer scheduling, and auto-publishing."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import select

from app.models import AuditLog, ContentPiece, PublishAttempt
from app.services import image_gen, publishing


def test_post_image_generate_upload_serve_and_delete(client, db, auth, refs, tmp_path, monkeypatch):
    """Creators/Managers can generate, upload, download, and delete a post image; bad files are rejected."""
    monkeypatch.setattr(image_gen, "directory", lambda: tmp_path)
    piece_id = refs.pieces["blog_draft"]
    h = auth("creator")

    # Generate offline brand-canvas PNG
    gen = client.post(f"/api/v1/pieces/{piece_id}/image", json={}, headers=h)
    assert gen.status_code == 200
    assert gen.json()["image_url"]
    assert gen.json()["ai_notice"]

    # Download image
    dl = client.get(f"/api/v1/pieces/{piece_id}/image", headers=auth("approver"))
    assert dl.status_code == 200
    assert dl.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Upload invalid bytes -> 415
    bad = client.put(
        f"/api/v1/pieces/{piece_id}/image",
        files={"file": ("evil.svg", b"<svg></svg>", "image/svg+xml")},
        headers=h,
    )
    assert bad.status_code == 415

    # Upload valid PNG -> 200
    png_bytes = dl.content
    up = client.put(
        f"/api/v1/pieces/{piece_id}/image",
        files={"file": ("visual.png", png_bytes, "image/png")},
        headers=h,
    )
    assert up.status_code == 200 and up.json()["image_url"]

    # Delete image -> 200 and subsequent GET -> 404
    deleted = client.delete(f"/api/v1/pieces/{piece_id}/image", headers=h)
    assert deleted.status_code == 200 and deleted.json()["image_url"] is None
    assert client.get(f"/api/v1/pieces/{piece_id}/image", headers=h).status_code == 404

    # AI background without Cloudflare keys -> 503
    assert client.post(f"/api/v1/pieces/{piece_id}/image/background", json={}, headers=h).status_code == 503


def test_integrations_crud_permissions_and_test_connection(client, auth, monkeypatch):
    """Members can read integrations (with masked keys); only Managers can edit or test them."""
    items = client.get("/api/v1/integrations", headers=auth("creator")).json()
    iv = next(i for i in items if i["platform"] == "instavibe")
    ig = next(i for i in items if i["platform"] == "instagram")
    assert iv["connected"] is True and iv["has_api_key"] is True
    assert iv["endpoint_url"] == "http://localhost:3000"
    assert ig["connected"] is True and ig["endpoint_url"] == ""
    assert "vibe-ig-dev-key" not in iv["api_key_hint"]

    assert client.put(
        "/api/v1/integrations/instavibe",
        json={"endpoint_url": "https://evil.example"},
        headers=auth("creator"),
    ).status_code == 403
    assert client.post("/api/v1/integrations/instavibe/test", headers=auth("approver")).status_code == 403

    # Bad URL scheme -> 422
    assert client.put(
        "/api/v1/integrations/instavibe",
        json={"endpoint_url": "ftp://bad"},
        headers=auth("manager"),
    ).status_code == 422

    # Update endpoint and key
    updated = client.put(
        "/api/v1/integrations/instavibe",
        json={"endpoint_url": "https://ig-clone.vercel.app/", "api_key": "secret-1234", "handle": "@curvo.demo"},
        headers=auth("manager"),
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["endpoint_url"] == "https://ig-clone.vercel.app"
    assert body["api_key_hint"] == "••••1234"

    # Mock /api/health check
    monkeypatch.setattr("app.api.v1.integrations.httpx2.get", lambda *a, **kw: SimpleNamespace(status_code=200))
    tested = client.post("/api/v1/integrations/instavibe/test", headers=auth("manager"))
    assert tested.status_code == 200
    assert tested.json()["ok"] is True

    # Mock /api/posts for send-test-post
    sent_test: list[dict] = []

    def fake_test_post(url, json=None, headers=None, timeout=None):
        sent_test.append({"url": url, "json": json, "headers": headers})
        return SimpleNamespace(
            status_code=201,
            text='{"id":"ig_test","url":"https://ig-clone.vercel.app/?post=ig_test"}',
            json=lambda: {"id": "ig_test", "url": "https://ig-clone.vercel.app/?post=ig_test"},
        )

    monkeypatch.setattr("app.api.v1.integrations.httpx2.post", fake_test_post)
    tp = client.post(
        "/api/v1/integrations/instavibe/test-post",
        json={"caption": "Hello Lumen!"},
        headers=auth("manager"),
    )
    assert tp.status_code == 200
    assert tp.json()["ok"] is True
    assert tp.json()["url"] == "https://ig-clone.vercel.app/?post=ig_test"
    assert sent_test[0]["json"]["username"] == "curvo.demo"
    assert sent_test[0]["json"]["caption"] == "Hello Lumen!"
    assert sent_test[0]["json"]["image_data_url"].startswith("data:image/png;base64,")


def test_manager_timer_scheduling_unschedule_and_publish_now(client, db, auth, refs, monkeypatch):
    """Manager can schedule via delay_minutes or publish immediately to Instavibe and all connected socials."""
    piece_id = refs.pieces["stories_linkedin_approved"]
    mgr = auth("manager")

    # Creator cannot publish now or unschedule -> 403
    assert client.post("/api/v1/calendar/publish-now", json={"post_id": piece_id}, headers=auth("creator")).status_code == 403

    # Schedule in 15 minutes across all connected socials
    sched = client.post(
        "/api/v1/calendar/schedule",
        json={"post_id": piece_id, "delay_minutes": 15, "all_socials": True},
        headers=mgr,
    )
    assert sched.status_code == 200
    assert sched.json()["status"] == "scheduled"
    assert set(sched.json()["publish_targets"]) == {"instavibe", "instagram", "linkedin"}

    # Unschedule back to approved
    unsched = client.delete(f"/api/v1/calendar/schedule/{piece_id}", headers=mgr)
    assert unsched.status_code == 200 and unsched.json()["status"] == "approved"

    # Mock HTTP dispatch to Instavibe and publish now to all connected socials
    sent: list[dict] = []

    def fake_post(url, json=None, headers=None, timeout=None):
        sent.append({"url": url, "json": json, "headers": headers})
        return SimpleNamespace(
            status_code=201,
            text='{"id":"ig_1","url":"http://localhost:3000/?post=ig_1"}',
            json=lambda: {"id": "ig_1", "url": "http://localhost:3000/?post=ig_1"},
        )

    monkeypatch.setattr("app.services.publishing.httpx2.post", fake_post)
    pub = client.post(
        "/api/v1/calendar/publish-now",
        json={"post_id": piece_id, "all_socials": True},
        headers=mgr,
    )
    assert pub.status_code == 200
    data = pub.json()
    assert data["success"] is True
    assert data["post"]["status"] == "published"
    assert data["published_urls"] == ["http://localhost:3000/?post=ig_1"]
    assert len(sent) == 1
    assert sent[0]["url"] == "http://localhost:3000/api/posts"
    assert sent[0]["json"]["image_data_url"].startswith("data:image/png;base64,")
    assert sent[0]["headers"]["Authorization"] == "Bearer vibe-ig-dev-key"

    attempts = client.get(f"/api/v1/calendar/posts/{piece_id}/attempts", headers=auth("creator"))
    assert attempts.status_code == 200 and len(attempts.json()) == 3


def test_due_scheduler_publishes_due_posts_and_skips_future_ones(db, session_factory, refs):
    """run_due_publications publishes posts whose scheduled_at <= now and leaves future scheduled posts alone."""
    due_id = refs.pieces["spring_linkedin_scheduled"]
    due_piece = db.get(ContentPiece, due_id)
    due_piece.scheduled_at = datetime.now(timezone.utc) - timedelta(seconds=30)
    due_piece.publish_targets = ["linkedin"]
    db.commit()

    count = publishing.run_due_publications(session_factory)
    assert count == 1

    db.expire_all()
    refreshed = db.get(ContentPiece, due_id)
    assert refreshed.status == "published"
    assert db.scalar(select(PublishAttempt).where(PublishAttempt.piece_id == due_id, PublishAttempt.success.is_(True)))
    assert db.scalar(select(AuditLog).where(AuditLog.piece_id == due_id, AuditLog.verb == "scheduler published"))
