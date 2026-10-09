import pytest
from conftest import auth_headers, make_campaign, register_user


async def test_team_overview_and_members(client):
    admin = await register_user(client, "admin_user@demo.dev", role="admin")
    creator = await register_user(client, "creator_user@demo.dev", role="creator")

    headers = auth_headers(admin["access_token"])

    # Test overview
    res = await client.get("/api/v1/team/overview", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["organisation_name"] == "SE Studio Organisation"
    assert data["total_members"] >= 2
    assert "admin" in data["roles"]
    assert "creator" in data["roles"]

    # Test members list
    res_members = await client.get("/api/v1/team/members", headers=headers)
    assert res_members.status_code == 200, res_members.text
    members = res_members.json()
    emails = [m["email"] for m in members]
    assert "admin_user@demo.dev" in emails
    assert "creator_user@demo.dev" in emails

    # Test adding a teammate
    res_add = await client.post(
        "/api/v1/team/members",
        json={"email": "new_reviewer@demo.dev", "role": "reviewer", "password": "password123"},
        headers=headers,
    )
    assert res_add.status_code == 201, res_add.text
    assert res_add.json()["email"] == "new_reviewer@demo.dev"
    assert res_add.json()["role"] == "reviewer"


async def test_team_posts_to_review(client):
    creator = await register_user(client, "c_team@demo.dev", role="creator")
    campaign = await make_campaign(client, creator["access_token"], title="Camp X")

    # Generate content (creates draft pieces)
    gen_res = await client.post(
        f"/api/v1/campaigns/{campaign['id']}/generate",
        json={"channels": ["linkedin"]},
        headers=auth_headers(creator["access_token"]),
    )
    assert gen_res.status_code == 200, gen_res.text
    piece_id = gen_res.json()["pieces"][0]["id"]

    # Submit piece for review
    sub_res = await client.post(
        f"/api/v1/review/{piece_id}/submit",
        headers=auth_headers(creator["access_token"]),
    )
    assert sub_res.status_code == 200, sub_res.text

    # Query team posts-to-review
    res_ptr = await client.get(
        "/api/v1/team/posts-to-review",
        headers=auth_headers(creator["access_token"]),
    )
    assert res_ptr.status_code == 200, res_ptr.text
    review_items = res_ptr.json()
    assert any(p["id"] == piece_id and p["status"] == "in_review" for p in review_items)

    # Activity stream
    act_res = await client.get(
        "/api/v1/team/activity",
        headers=auth_headers(creator["access_token"]),
    )
    assert act_res.status_code == 200, act_res.text
    assert len(act_res.json()) >= 1
