from conftest import auth_headers, make_campaign, register_user


async def _piece(client, token):
    camp = await make_campaign(client, token, channels=["blog"])
    resp = await client.post(
        f"/api/v1/campaigns/{camp['id']}/generate", json={}, headers=auth_headers(token)
    )
    return camp, resp.json()["pieces"][0]


async def test_creators_cannot_see_each_others_work(client):
    a = await register_user(client, "a@x.io")
    b = await register_user(client, "b@x.io")
    camp, piece = await _piece(client, a["access_token"])
    hb = auth_headers(b["access_token"])
    assert (await client.get(f"/api/v1/campaigns/{camp['id']}", headers=hb)).status_code == 404
    assert (await client.get(f"/api/v1/content/{piece['id']}", headers=hb)).status_code == 404
    assert (await client.post(f"/api/v1/review/{piece['id']}/submit", headers=hb)).status_code == 404
    assert (await client.get("/api/v1/campaigns", headers=hb)).json() == []
    assert (await client.get("/api/v1/content", headers=hb)).json() == []


async def test_reviewer_reads_but_cannot_edit(client):
    a = await register_user(client, "a2@x.io")
    r = await register_user(client, "r2@x.io", role="reviewer")
    camp, piece = await _piece(client, a["access_token"])
    hr = auth_headers(r["access_token"])
    assert (await client.get(f"/api/v1/content/{piece['id']}", headers=hr)).status_code == 200
    resp = await client.post(f"/api/v1/campaigns/{camp['id']}/generate", json={}, headers=hr)
    assert resp.status_code == 403


async def test_no_self_approval(client):
    admin = await register_user(client, "boss@x.io", role="admin")
    h = auth_headers(admin["access_token"])
    _, piece = await _piece(client, admin["access_token"])
    await client.post(f"/api/v1/review/{piece['id']}/submit", headers=h)
    resp = await client.post(f"/api/v1/review/{piece['id']}/approve", headers=h)
    assert resp.status_code == 403
    assert "own" in resp.json()["detail"]


async def test_role_escalation_blocked(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "OPEN_ROLE_SIGNUP", False)
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": "sneaky@x.io", "password": "pass1234", "role": "admin"},
    )
    assert resp.json()["user"]["role"] == "creator"
    h = auth_headers(resp.json()["access_token"])
    resp = await client.post(
        "/api/v1/team/members", json={"email": "evil@x.io", "role": "admin"}, headers=h
    )
    assert resp.status_code == 403
