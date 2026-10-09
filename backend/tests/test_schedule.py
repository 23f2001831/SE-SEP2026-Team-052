from datetime import datetime, timedelta, timezone

from conftest import auth_headers, make_campaign, register_user


async def _approved_piece(client):
    creator = await register_user(client, "s@example.com", role="creator")
    reviewer = await register_user(client, "sr@example.com", role="reviewer")
    campaign = await make_campaign(client, creator["access_token"])
    resp = await client.post(
        f"/api/v1/campaigns/{campaign['id']}/generate",
        json={"channels": ["instagram"]},
        headers=auth_headers(creator["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    piece = resp.json()["pieces"][0]
    ct, rt = auth_headers(creator["access_token"]), auth_headers(
        reviewer["access_token"]
    )
    return creator, reviewer, piece, ct, rt


async def test_schedule_unapproved_returns_409(client):
    creator, reviewer, piece, ct, rt = await _approved_piece(client)
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    resp = await client.post(
        f"/api/v1/schedule/{piece['id']}",
        json={"scheduled_at": future},
        headers=ct,
    )
    assert resp.status_code == 409, resp.text


async def test_schedule_approved_piece(client):
    creator, reviewer, piece, ct, rt = await _approved_piece(client)
    await client.post(f"/api/v1/review/{piece['id']}/submit", headers=ct)
    resp = await client.post(
        f"/api/v1/review/{piece['id']}/approve", headers=rt
    )
    assert resp.status_code == 200

    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    resp = await client.post(
        f"/api/v1/schedule/{piece['id']}",
        json={"scheduled_at": future},
        headers=ct,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "scheduled"

    resp = await client.get("/api/v1/schedule", headers=ct)
    assert resp.status_code == 200, resp.text
    assert any(p["id"] == piece["id"] for p in resp.json())
