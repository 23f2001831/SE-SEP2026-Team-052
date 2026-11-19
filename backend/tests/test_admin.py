"""Workspace settings on sample data. The brand-kit PR moves them onto the database."""

import pytest

from app.mock import admin as mock


@pytest.fixture(autouse=True)
def _reset():
    mock.reset()
    yield
    mock.reset()


def patch(client, headers, body):
    return client.patch("/api/v1/admin/settings", json=body, headers=headers)


def test_settings_need_auth(client, refs):
    """GET /admin/settings without a token is 401."""
    assert client.get("/api/v1/admin/settings").status_code == 401


def test_any_member_can_read(client, auth):
    """A Creator can read the workspace, brand and socials settings."""
    res = client.get("/api/v1/admin/settings", headers=auth("creator"))
    assert res.status_code == 200 and {"workspace", "brand", "socials"} <= res.json().keys()


@pytest.mark.parametrize("who", ["creator", "approver", "platform"])
def test_only_a_manager_can_change_settings(client, auth, who):
    """PATCH by a Creator, an Approver or the platform admin is 403."""
    assert patch(client, auth(who), {"workspace": {"name": "x"}}).status_code == 403


def test_manager_patch_updates(client, auth):
    """A Manager's PATCH changes the name, approval mode, hashtags and a social connection."""
    body = {"workspace": {"name": "New Name", "approval_mode": "vote"}, "brand": {"hashtags": ["#a"]},
            "socials": [{"id": "facebook", "connected": True}]}
    data = patch(client, auth("manager"), body).json()
    assert data["workspace"]["name"] == "New Name" and data["workspace"]["approval_mode"] == "vote"
    assert data["brand"]["hashtags"] == ["#a"]
    assert next(s for s in data["socials"] if s["id"] == "facebook")["connected"] is True


def test_bad_approval_mode_is_422(client, auth):
    """approval_mode 'chaos' is 422."""
    assert patch(client, auth("manager"), {"workspace": {"approval_mode": "chaos"}}).status_code == 422


def test_unknown_social_is_404_and_changes_nothing(client, auth):
    """An unknown social id is 404, and the workspace name in the same request isn't saved."""
    body = {"workspace": {"name": "Half Saved"}, "socials": [{"id": "myspace", "connected": True}]}
    assert patch(client, auth("manager"), body).status_code == 404
    assert client.get("/api/v1/admin/settings", headers=auth("manager")).json()["workspace"]["name"] == "Vibe Studio"


def test_palette_and_hashtags_are_validated(client, auth):
    """A colour that isn't #RRGGBB or a hashtag with a space is 422; hashtags are normalised and deduplicated."""
    h = auth("manager")
    assert patch(client, h, {"brand": {"palette": ["#6D4AFF", "purple"]}}).status_code == 422
    assert patch(client, h, {"brand": {"hashtags": ["two words"]}}).status_code == 422
    res = patch(client, h, {"brand": {"hashtags": ["shipit", "#shipit", " #genz "]}})
    assert res.json()["brand"]["hashtags"] == ["#shipit", "#genz"]


def test_settings_are_per_workspace(client, auth):
    """Harbor Coffee's settings start blank and with its own name, not Vibe Studio's."""
    data = client.get("/api/v1/admin/settings", headers=auth("lena")).json()
    assert data["workspace"]["name"] == "Harbor Coffee" and data["brand"]["hashtags"] == []
