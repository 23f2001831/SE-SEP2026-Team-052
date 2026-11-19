"""Team tab: members, overview and activity from the database; invites in memory until the team PR."""

import pytest

from app.api.v1 import team


@pytest.fixture(autouse=True)
def _reset():
    team.INVITES.clear()
    yield
    team.INVITES.clear()


def invite(client, headers, email, role="creator"):
    return client.post("/api/v1/team/invites", json={"email": email, "role": role}, headers=headers)


def test_team_needs_auth(client, refs):
    """GET /team/members without a token is 401."""
    assert client.get("/api/v1/team/members").status_code == 401


def test_members_are_this_workspace_with_their_work(client, auth):
    """Vibe Studio's five members, each with their role and counts of campaigns, posts and reviews."""
    members = {m["email"]: m for m in client.get("/api/v1/team/members", headers=auth("creator")).json()}
    assert set(members) == {"creator@demo.dev", "approver@demo.dev", "manager@demo.dev", "maya@demo.dev",
                            "dev@demo.dev"}
    assert members["creator@demo.dev"]["role"] == "creator"
    assert members["creator@demo.dev"]["campaigns"] == 2 and members["creator@demo.dev"]["pieces"] == 8
    assert members["approver@demo.dev"]["reviews"] == 5 and members["manager@demo.dev"]["reviews"] == 2


def test_overview_counts(client, auth):
    """The overview counts members by role and posts in review, approved and scheduled."""
    ov = client.get("/api/v1/team/overview", headers=auth("creator")).json()
    assert ov["members"] == 5 and ov["roles"] == {"creator": 2, "approver": 2, "manager": 1}
    assert ov["posts"] == {"in_review": 2, "approved": 1, "scheduled": 2}


def test_activity_is_newest_first(client, auth):
    """Activity comes from the audit log, newest first, at most 12 rows, with who did it."""
    acts = client.get("/api/v1/team/activity", headers=auth("creator")).json()
    assert len(acts) == 12
    assert [a["at"] for a in acts] == sorted((a["at"] for a in acts), reverse=True)
    assert all(a["actor"].endswith("@demo.dev") for a in acts)


def test_only_managers_invite(client, auth):
    """Creators and Approvers get 403; a Manager's invite is 201; inviting the same email again is 409."""
    assert invite(client, auth("creator"), "a@x.dev").status_code == 403
    assert invite(client, auth("approver"), "b@x.dev").status_code == 403
    assert invite(client, auth("manager"), "c@x.dev").status_code == 201
    assert invite(client, auth("manager"), "c@x.dev").status_code == 409
    assert len(client.get("/api/v1/team/invites", headers=auth("creator")).json()) == 1


def test_inviting_an_existing_member_is_409(client, auth):
    """Inviting someone who already has an account is 409."""
    assert invite(client, auth("manager"), "maya@demo.dev").status_code == 409


def test_unknown_invite_role_is_422(client, auth):
    """An invite with role 'owner' is 422."""
    assert invite(client, auth("manager"), "z@x.dev", "owner").status_code == 422
