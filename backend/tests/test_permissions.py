from conftest import auth_headers, make_campaign, register_user


async def _generate_one_piece(client, token):
    campaign = await make_campaign(client, token)
    resp = await client.post(
        f"/api/v1/campaigns/{campaign['id']}/generate",
        json={"channels": ["blog"]},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["pieces"][0]


async def test_creator_cannot_approve(client):
    creator = await register_user(client, "creator@example.com", role="creator")
    token = creator["access_token"]
    piece = await _generate_one_piece(client, token)

    # submit as creator (draft -> in_review)
    resp = await client.post(
        f"/api/v1/review/{piece['id']}/submit", headers=auth_headers(token)
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "in_review"

    # approve as creator -> 403
    resp = await client.post(
        f"/api/v1/review/{piece['id']}/approve", headers=auth_headers(token)
    )
    assert resp.status_code == 403, resp.text


async def test_reviewer_can_approve(client):
    creator = await register_user(client, "c2@example.com", role="creator")
    reviewer = await register_user(client, "r2@example.com", role="reviewer")
    piece = await _generate_one_piece(client, creator["access_token"])

    resp = await client.post(
        f"/api/v1/review/{piece['id']}/submit",
        headers=auth_headers(creator["access_token"]),
    )
    assert resp.status_code == 200, resp.text

    resp = await client.post(
        f"/api/v1/review/{piece['id']}/approve",
        headers=auth_headers(reviewer["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "approved"


async def test_reviewer_cannot_create_brandkit_forbidden_roles(client):
    reviewer = await register_user(client, "r3@example.com", role="reviewer")
    resp = await client.post(
        "/api/v1/brandkits",
        json={"name": "X"},
        headers=auth_headers(reviewer["access_token"]),
    )
    assert resp.status_code == 403, resp.text
