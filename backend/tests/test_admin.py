"""Workspace settings on the database (US10)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import AuditLog, BrandKit, Workspace

SETTINGS = "/api/v1/admin/settings"


def patch(client, headers, body):
    return client.patch(SETTINGS, json=body, headers=headers)


def test_settings_need_auth(client, refs):
    """GET /admin/settings without a token is 401."""
    assert client.get(SETTINGS).status_code == 401


def test_any_member_can_read(client, auth):
    """A Creator reads the workspace, the default brand kit and the social accounts."""
    res = client.get(SETTINGS, headers=auth("creator"))
    assert res.status_code == 200
    body = res.json()
    assert body["workspace"] == {"name": "Vibe Studio", "approval_mode": "single", "region": "eu-west", "plan": "pro"}
    assert body["brand"]["name"] == "Vibe Studio" and body["brand"]["banned_words"] == ["synergy", "leverage"]
    assert [s["id"] for s in body["socials"]] == ["linkedin", "instagram", "facebook", "bluesky"]


@pytest.mark.parametrize("who", ["creator", "approver", "platform"])
def test_only_a_manager_can_change_settings(client, auth, who):
    """PATCH by a Creator, an Approver or the platform admin is 403."""
    assert patch(client, auth(who), {"workspace": {"name": "x"}}).status_code == 403


def test_manager_patch_is_saved_and_audited(client, db, auth, refs):
    """A Manager's change to the name, approval mode, hashtags and a social is stored and recorded."""
    body = {"workspace": {"name": "New Name", "approval_mode": "vote"}, "brand": {"hashtags": ["#a"]},
            "socials": [{"id": "facebook", "connected": True}]}
    data = patch(client, auth("manager"), body).json()
    assert data["workspace"]["name"] == "New Name" and data["workspace"]["approval_mode"] == "vote"
    assert data["brand"]["hashtags"] == ["#a"]
    assert next(s for s in data["socials"] if s["id"] == "facebook")["connected"] is True
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    db.refresh(workspace)
    assert workspace.name == "New Name" and workspace.approval_mode == "vote"
    assert db.get(BrandKit, refs.brand_kits["vibe"]).hashtags == ["#a"]
    row = db.scalar(select(AuditLog).where(AuditLog.verb == "updated workspace settings"))
    assert row.comment == "name, approval_mode, brand hashtags, socials"


def test_bad_approval_mode_is_422(client, auth):
    """approval_mode 'chaos' is 422."""
    assert patch(client, auth("manager"), {"workspace": {"approval_mode": "chaos"}}).status_code == 422


def test_unknown_social_is_404_and_changes_nothing(client, auth):
    """An unknown social id is 404, and the name in the same request isn't saved."""
    body = {"workspace": {"name": "Half Saved"}, "socials": [{"id": "myspace", "connected": True}]}
    assert patch(client, auth("manager"), body).status_code == 404
    assert client.get(SETTINGS, headers=auth("manager")).json()["workspace"]["name"] == "Vibe Studio"


def test_palette_and_hashtags_are_validated(client, auth):
    """A colour that isn't #RRGGBB or a hashtag with a space is 422; hashtags are normalised and deduplicated."""
    h = auth("manager")
    assert patch(client, h, {"brand": {"palette": ["#6D4AFF", "purple"]}}).status_code == 422
    assert patch(client, h, {"brand": {"hashtags": ["two words"]}}).status_code == 422
    res = patch(client, h, {"brand": {"hashtags": ["shipit", "#shipit", " #genz "]}})
    assert res.json()["brand"]["hashtags"] == ["#shipit", "#genz"]


def test_settings_are_per_workspace(client, auth):
    """Harbor Coffee reads its own name and brand kit, not Vibe Studio's."""
    data = client.get(SETTINGS, headers=auth("lena")).json()
    assert data["workspace"]["name"] == "Harbor Coffee" and data["brand"]["banned_words"] == ["premium"]


def test_platform_admin_cannot_read_workspace_settings(client, auth):
    """The platform admin gets 403: settings belong to a workspace."""
    assert client.get(SETTINGS, headers=auth("platform")).status_code == 403
