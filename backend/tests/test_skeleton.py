from fastapi.testclient import TestClient

from app import store
from app.main import app

client = TestClient(app)


def login(email="rishav+creator@demo.dev", password="123456"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_login_and_me():
    res = login()
    assert res.status_code == 200
    token = res.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["role"] == "creator"


def test_bad_password_rejected():
    assert login(password="wrong").status_code == 401


def test_register_creates_workspace_as_manager():
    res = client.post("/api/v1/auth/register", json={"email": "new@demo.dev", "password": "abcdef"})
    assert res.status_code == 201
    user = res.json()["user"]
    assert user["role"] == "manager"
    assert user["workspace_id"] not in (None, "w_1")
    h = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/v1/campaigns", headers=h).json() == []


def test_campaigns_need_auth():
    assert client.get("/api/v1/campaigns").status_code == 401
    token = login().json()["access_token"]
    res = client.get("/api/v1/campaigns", headers={"Authorization": f"Bearer {token}"})
    assert len(res.json()) == 2


def test_inactive_user_blocked():
    token = login().json()["access_token"]
    user = store.find_by_email("rishav+creator@demo.dev")
    user["is_active"] = False
    try:
        assert login().status_code == 403
        assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    finally:
        user["is_active"] = True


def test_refresh_token_is_not_an_access_token():
    refresh = login().json()["refresh_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh}"}).status_code == 401


def test_platform_admin_cannot_read_workspace_content():
    token = login("rishav+platform@demo.dev").json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/auth/me", headers=h).json()["is_platform_admin"] is True
    assert client.get("/api/v1/campaigns", headers=h).status_code == 403
    assert client.get("/api/v1/content", headers=h).status_code == 403
