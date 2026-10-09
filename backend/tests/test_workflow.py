from conftest import auth_headers, make_campaign, register_user


async def _setup_piece(client):
    creator = await register_user(client, "w@example.com", role="creator")
    reviewer = await register_user(client, "wr@example.com", role="reviewer")
    campaign = await make_campaign(client, creator["access_token"])
    resp = await client.post(
        f"/api/v1/campaigns/{campaign['id']}/generate",
        json={"channels": ["linkedin"]},
        headers=auth_headers(creator["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    piece = resp.json()["pieces"][0]
    return creator, reviewer, piece


async def test_illegal_transition_returns_400(client):
    creator, reviewer, piece = await _setup_piece(client)
    # draft -> approved directly is illegal
    resp = await client.post(
        f"/api/v1/review/{piece['id']}/approve",
        headers=auth_headers(reviewer["access_token"]),
    )
    assert resp.status_code == 400, resp.text


async def test_full_review_cycle_with_audit(client):
    creator, reviewer, piece = await _setup_piece(client)
    ct, rt = auth_headers(creator["access_token"]), auth_headers(
        reviewer["access_token"]
    )

    resp = await client.post(f"/api/v1/review/{piece['id']}/submit", headers=ct)
    assert resp.status_code == 200

    resp = await client.post(
        f"/api/v1/review/{piece['id']}/request-changes",
        json={"comment": "Needs a stronger hook"},
        headers=rt,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "changes_requested"

    # regenerate: changes_requested -> regenerating -> in_review, new version
    resp = await client.post(
        f"/api/v1/content/{piece['id']}/regenerate",
        json={"feedback": "Stronger hook please"},
        headers=ct,
    )
    assert resp.status_code == 200, resp.text
    detail = resp.json()
    assert detail["status"] == "in_review"
    assert len(detail["versions"]) == 2
    assert detail["versions"][1]["version_number"] == 2

    # second submit from in_review is illegal (already in_review)
    resp = await client.post(f"/api/v1/review/{piece['id']}/submit", headers=ct)
    assert resp.status_code == 400

    # audit trail recorded
    resp = await client.get(
        f"/api/v1/audit?piece_id={piece['id']}", headers=ct
    )
    assert resp.status_code == 200, resp.text
    transitions = {(a["from_status"], a["to_status"]) for a in resp.json()}
    assert ("draft", "in_review") in transitions
    assert ("in_review", "changes_requested") in transitions


async def test_reject_and_comment(client):
    creator, reviewer, piece = await _setup_piece(client)
    ct, rt = auth_headers(creator["access_token"]), auth_headers(
        reviewer["access_token"]
    )
    await client.post(f"/api/v1/review/{piece['id']}/submit", headers=ct)
    resp = await client.post(f"/api/v1/review/{piece['id']}/reject", headers=rt)
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"

    resp = await client.post(
        f"/api/v1/review/{piece['id']}/comments",
        json={"body": "Looks good overall"},
        headers=rt,
    )
    assert resp.status_code == 201, resp.text
