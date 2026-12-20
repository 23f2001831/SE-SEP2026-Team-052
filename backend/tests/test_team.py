"""Team management: members, roles, invites, accepting and activity (US10, US11)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Invite, Membership, User, utcnow

MEMBERS = "/api/v1/team/members"
INVITES = "/api/v1/team/invites"
ACCEPT = "/api/v1/team/invites/accept"


def invite(client, headers, email="new@acme.dev", role="creator"):
    return client.post(INVITES, json={"email": email, "role": role}, headers=headers)


def test_team_needs_auth(client, refs):
    """GET /team/members without a token is 401."""
    assert client.get(MEMBERS).status_code == 401


def test_members_are_this_workspace_with_their_work(client, auth):
    """Vibe Studio's five members, each with their role and counts of campaigns, posts and reviews."""
    members = {m["email"]: m for m in client.get(MEMBERS, headers=auth("creator")).json()}
    assert set(members) == {"creator@demo.dev", "approver@demo.dev", "manager@demo.dev", "maya@demo.dev",
                            "dev@demo.dev"}
    assert members["creator@demo.dev"]["role"] == "creator"
    assert members["creator@demo.dev"]["campaigns"] == 2 and members["creator@demo.dev"]["pieces"] == 10
    assert members["approver@demo.dev"]["reviews"] == 6 and members["manager@demo.dev"]["reviews"] == 7


def test_overview_counts(client, auth):
    """Members by role, the seeded pending invite, and posts in review, approved and scheduled."""
    ov = client.get("/api/v1/team/overview", headers=auth("creator")).json()
    assert ov["members"] == 5 and ov["roles"] == {"creator": 2, "approver": 2, "manager": 1}
    assert ov["pending_invites"] == 1
    assert ov["posts"] == {"in_review": 3, "awaiting_signoff": 1, "approved": 1, "scheduled": 2}


def test_activity_is_newest_first(client, auth):
    """At most 12 audit rows from this workspace, newest first, each with who did it."""
    acts = client.get("/api/v1/team/activity", headers=auth("creator")).json()
    assert len(acts) == 12
    assert [a["at"] for a in acts] == sorted((a["at"] for a in acts), reverse=True)
    assert all(a["actor"].endswith("@demo.dev") for a in acts)


# ---------- invites ----------


def test_manager_invites_and_gets_a_one_time_token(client, db, auth):
    """201 with a token shown once; only the token's hash is stored, and the invite is listed as pending."""
    res = invite(client, auth("manager"), "New@Acme.dev", "approver")
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "new@acme.dev" and body["role"] == "approver" and body["status"] == "pending"
    assert body["invited_by"] == "manager@demo.dev" and len(body["token"]) >= 40
    stored = db.get(Invite, body["id"])
    assert stored.token_hash != body["token"] and body["token"] not in stored.token_hash
    listed = client.get(INVITES, headers=auth("creator")).json()
    assert "token" not in listed[0] and {i["email"] for i in listed} == {"sam@demo.dev", "new@acme.dev"}


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_invite(client, auth, who):
    """An invite from a Creator or an Approver is 403."""
    assert invite(client, auth(who)).status_code == 403


@pytest.mark.parametrize("email", ["maya@demo.dev", "sam@demo.dev"])
def test_invite_conflicts(client, auth, email):
    """Inviting a current member, or an email with a pending invite, is 409."""
    assert invite(client, auth("manager"), email).status_code == 409


def test_unknown_invite_role_is_422(client, auth):
    """An invite with role 'owner' is 422."""
    assert invite(client, auth("manager"), role="owner").status_code == 422


def test_revoke_invite(client, auth):
    """A Manager revokes a pending invite (204); it leaves the list, and revoking again is 409."""
    invite_id = invite(client, auth("manager")).json()["id"]
    assert client.delete(f"{INVITES}/{invite_id}", headers=auth("manager")).status_code == 204
    assert "new@acme.dev" not in {i["email"] for i in client.get(INVITES, headers=auth("manager")).json()}
    assert client.delete(f"{INVITES}/{invite_id}", headers=auth("manager")).status_code == 409


def test_revoke_another_workspaces_invite_is_404(client, auth):
    """Lena at Harbor Coffee can't revoke Vibe Studio's invite: 404."""
    invite_id = invite(client, auth("manager")).json()["id"]
    assert client.delete(f"{INVITES}/{invite_id}", headers=auth("lena")).status_code == 404


def test_accept_creates_an_account_with_the_invited_role(client, db, auth):
    """A new email accepts with a password: 200 with tokens, signed in as the invited role in that workspace."""
    token = invite(client, auth("manager"), "new@acme.dev", "approver").json()["token"]
    res = client.post(ACCEPT, json={"token": token, "password": "long-enough", "name": "Nia"})
    assert res.status_code == 200
    user = res.json()["user"]
    assert user["email"] == "new@acme.dev" and user["name"] == "Nia" and user["role"] == "approver"
    assert user["workspace_name"] == "Vibe Studio"
    assert db.scalar(select(AuditLog.verb).where(AuditLog.target == "new@acme.dev").order_by(AuditLog.id.desc())) \
        == "joined as approver"


def test_new_account_needs_an_8_character_password(client, auth):
    """Accepting with a new account and a 6-character password is 422, and the invite stays usable."""
    token = invite(client, auth("manager")).json()["token"]
    assert client.post(ACCEPT, json={"token": token, "password": "short1"}).status_code == 422
    assert client.post(ACCEPT, json={"token": token, "password": "long-enough"}).status_code == 200


def test_accept_twice_is_409(client, auth):
    """An invite works once; accepting it again is 409."""
    token = invite(client, auth("manager")).json()["token"]
    assert client.post(ACCEPT, json={"token": token, "password": "long-enough"}).status_code == 200
    assert client.post(ACCEPT, json={"token": token, "password": "long-enough"}).status_code == 409


def test_accept_unknown_token_is_404(client, refs):
    """A token that was never issued is 404."""
    assert client.post(ACCEPT, json={"token": "x" * 43, "password": "long-enough"}).status_code == 404


def test_accept_expired_invite_is_409(client, db, auth):
    """An invite past its expiry is 409 and no account is created."""
    body = invite(client, auth("manager")).json()
    db.get(Invite, body["id"]).expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert client.post(ACCEPT, json={"token": body["token"], "password": "long-enough"}).status_code == 409
    assert db.scalar(select(User).where(User.email == "new@acme.dev")) is None


def test_existing_account_joins_with_its_own_password(client, db, auth, refs):
    """Lena from Harbor accepts a Vibe invite with her own password (200); a wrong password is 401."""
    token = invite(client, auth("manager"), "lena@harbor.dev", "creator").json()["token"]
    assert client.post(ACCEPT, json={"token": token, "password": "not-hers-123"}).status_code == 401
    assert client.post(ACCEPT, json={"token": token, "password": "123456"}).status_code == 200
    roles = {m.workspace_id: m.role for m in db.scalars(select(Membership).where(Membership.user_id == refs.users["lena"]))}
    assert roles == {refs.workspaces["harbor"]: "manager", refs.workspaces["vibe"]: "creator"}


# ---------- roles and removal ----------


def test_manager_changes_a_role(client, db, auth, refs):
    """A Manager makes Maya an Approver: 200 with the new role, and the change is in the audit log."""
    res = client.patch(f"{MEMBERS}/{refs.users['maya']}", json={"role": "approver"}, headers=auth("manager"))
    assert res.status_code == 200 and res.json()["role"] == "approver"
    row = db.scalar(select(AuditLog).where(AuditLog.verb == "changed role to approver"))
    assert row.from_status == "creator" and row.target == "maya@demo.dev"


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_change_roles(client, auth, refs, who):
    """A role change by a Creator or an Approver is 403."""
    res = client.patch(f"{MEMBERS}/{refs.users['maya']}", json={"role": "manager"}, headers=auth(who))
    assert res.status_code == 403


def test_last_manager_cant_be_demoted_or_removed(client, auth, refs):
    """The only Manager demoting or removing themselves is 409."""
    me = refs.users["manager"]
    assert client.patch(f"{MEMBERS}/{me}", json={"role": "creator"}, headers=auth("manager")).status_code == 409
    assert client.delete(f"{MEMBERS}/{me}", headers=auth("manager")).status_code == 409


def test_with_two_managers_one_can_step_down(client, auth, refs):
    """After promoting Dev, the first Manager can become a Creator (200)."""
    assert client.patch(f"{MEMBERS}/{refs.users['dev']}", json={"role": "manager"},
                        headers=auth("manager")).status_code == 200
    res = client.patch(f"{MEMBERS}/{refs.users['manager']}", json={"role": "creator"}, headers=auth("manager"))
    assert res.status_code == 200 and res.json()["role"] == "creator"


def test_remove_member_keeps_their_account_and_work(client, db, auth, refs):
    """Removing Maya is 204: she leaves the team and loses access, but her account and campaign remain."""
    assert client.delete(f"{MEMBERS}/{refs.users['maya']}", headers=auth("manager")).status_code == 204
    assert "maya@demo.dev" not in {m["email"] for m in client.get(MEMBERS, headers=auth("manager")).json()}
    assert db.get(User, refs.users["maya"]) is not None
    assert client.get("/api/v1/campaigns", headers=auth("maya")).status_code == 403
    titles = {c["title"] for c in client.get("/api/v1/campaigns", headers=auth("manager")).json()}
    assert "Back-to-campus" in titles


def test_member_of_another_workspace_is_404(client, auth, refs):
    """Changing Omar's role from Vibe Studio is 404: he isn't in this workspace."""
    res = client.patch(f"{MEMBERS}/{refs.users['omar']}", json={"role": "approver"}, headers=auth("manager"))
    assert res.status_code == 404
