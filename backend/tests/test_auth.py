from conftest import auth_headers, register_user


async def test_register_login_me_refresh(client):
    reg = await register_user(client, "alice@example.com", role="creator")
    assert reg["access_token"]
    assert reg["refresh_token"]
    assert reg["user"]["email"] == "alice@example.com"
    assert reg["user"]["role"] == "creator"

    # JSON login
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "pass1234"},
    )
    assert resp.status_code == 200, resp.text
    tokens = resp.json()
    assert tokens["access_token"]

    # OAuth2 form login
    resp = await client.post(
        "/api/v1/auth/login",
        data={"username": "alice@example.com", "password": "pass1234"},
    )
    assert resp.status_code == 200, resp.text

    # me
    resp = await client.get(
        "/api/v1/auth/me", headers=auth_headers(tokens["access_token"])
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["email"] == "alice@example.com"

    # refresh
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["access_token"]


async def test_register_duplicate_email(client):
    await register_user(client, "bob@example.com")
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "password": "pass1234"},
    )
    assert resp.status_code == 400


async def test_login_wrong_password(client):
    await register_user(client, "carol@example.com")
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "wrongpass"},
    )
    assert resp.status_code == 401


async def test_me_requires_auth(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401
