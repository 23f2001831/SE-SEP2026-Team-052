import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.mock import admin as mock

client = TestClient(app)


def auth(role: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": f"rishav+{role}@demo.dev", "password": "123456"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _reset():
    mock.reset()
    yield
    mock.reset()


def test_settings_need_auth():
    assert client.get("/api/v1/admin/settings").status_code == 401


def test_any_member_can_read():
    res = client.get("/api/v1/admin/settings", headers=auth("creator"))
    assert res.status_code == 200
    assert {"workspace", "brand", "socials"} <= res.json().keys()


@pytest.mark.parametrize("role", ["creator", "approver", "platform"])
def test_non_manager_patch_forbidden(role):
    res = client.patch("/api/v1/admin/settings", json={"workspace": {"name": "x"}}, headers=auth(role))
    assert res.status_code == 403


def test_manager_patch_updates():
    body = {
        "workspace": {"name": "New Name", "approval_mode": "vote"},
        "brand": {"hashtags": ["#a"]},
        "socials": [{"id": "facebook", "connected": True}],
    }
    res = client.patch("/api/v1/admin/settings", json=body, headers=auth("manager"))
    assert res.status_code == 200
    data = res.json()
    assert data["workspace"]["name"] == "New Name"
    assert data["workspace"]["approval_mode"] == "vote"
    assert data["workspace"]["plan"] == "pro"
    assert data["brand"]["hashtags"] == ["#a"]
    assert next(s for s in data["socials"] if s["id"] == "facebook")["connected"] is True


def test_bad_approval_mode_rejected():
    res = client.patch("/api/v1/admin/settings", json={"workspace": {"approval_mode": "chaos"}}, headers=auth("manager"))
    assert res.status_code == 422


def test_unknown_social_404():
    res = client.patch("/api/v1/admin/settings", json={"socials": [{"id": "myspace", "connected": True}]}, headers=auth("manager"))
    assert res.status_code == 404


def test_failed_patch_changes_nothing():
    body = {"workspace": {"name": "Half Saved"}, "socials": [{"id": "myspace", "connected": True}]}
    assert client.patch("/api/v1/admin/settings", json=body, headers=auth("manager")).status_code == 404
    assert client.get("/api/v1/admin/settings", headers=auth("manager")).json()["workspace"]["name"] == "Vibe Studio"


def test_brand_palette_and_hashtags_validated():
    h = auth("manager")
    bad_colour = {"brand": {"palette": ["#6D4AFF", "purple"]}}
    assert client.patch("/api/v1/admin/settings", json=bad_colour, headers=h).status_code == 422
    bad_tag = {"brand": {"hashtags": ["two words"]}}
    assert client.patch("/api/v1/admin/settings", json=bad_tag, headers=h).status_code == 422
    res = client.patch("/api/v1/admin/settings", json={"brand": {"hashtags": ["shipit", "#shipit", " #genz "]}}, headers=h)
    assert res.status_code == 200
    assert res.json()["brand"]["hashtags"] == ["#shipit", "#genz"]


def test_platform_admin_cannot_read_workspace_settings():
    assert client.get("/api/v1/admin/settings", headers=auth("platform")).status_code == 403
