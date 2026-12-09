"""Team management edge cases found in review: who can join, who can leave, and invite abuse (US11)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.security import hash_token
from app.models import AuditLog, Invite, Membership, User, Workspace, utcnow

MEMBERS = "/api/v1/team/members"
INVITES = "/api/v1/team/invites"
ACCEPT = "/api/v1/team/invites/accept"


def invite(client, headers, email="new@acme.dev", role="creator"):
    return client.post(INVITES, json={"email": email, "role": role}, headers=headers)


def raw_invite(db, refs, email, token="t" * 43, role="creator"):
    """An invite made straight in the database, for cases the API refuses to create."""
    db.add(Invite(workspace_id=refs.workspaces["vibe"], email=email, role=role, token_hash=hash_token(token),
                  invited_by_id=refs.users["manager"], expires_at=utcnow() + timedelta(days=1)))
    db.commit()
    return token


def test_platform_admin_cant_be_invited(client, auth):
    """Inviting the platform admin's account is 409: it belongs to no workspace."""
    assert invite(client, auth("manager"), "platform@demo.dev").status_code == 409


def test_platform_admin_cant_accept_an_invite(client, db, refs):
    """An invite for the platform admin's email is 409 even with the right password, and adds no membership."""
    token = raw_invite(db, refs, "platform@demo.dev")
    assert client.post(ACCEPT, json={"token": token, "password": "123456"}).status_code == 409
    assert db.scalars(select(Membership).where(Membership.user_id == refs.users["platform"])).all() == []


def test_accept_revoked_invite_is_409(client, auth):
    """A revoked invite can't be accepted: 409."""
    body = invite(client, auth("manager")).json()
    client.delete(f"{INVITES}/{body['id']}", headers=auth("manager"))
    assert client.post(ACCEPT, json={"token": body["token"], "password": "long-enough"}).status_code == 409


def test_accept_when_already_in_the_workspace_is_409(client, db, refs):
    """An invite for someone who is already a member is 409 and doesn't change their role."""
    token = raw_invite(db, refs, "maya@demo.dev", role="manager")
    assert client.post(ACCEPT, json={"token": token, "password": "123456"}).status_code == 409
    assert db.scalar(select(Membership.role).where(Membership.user_id == refs.users["maya"])) == "creator"


def test_accept_into_a_suspended_workspace_is_409(client, db, auth, refs):
    """If the workspace is suspended after the invite was sent, accepting is 409 and creates no account."""
    token = invite(client, auth("manager")).json()["token"]
    db.get(Workspace, refs.workspaces["vibe"]).status = "suspended"
    db.commit()
    assert client.post(ACCEPT, json={"token": token, "password": "long-enough"}).status_code == 409
    assert db.scalar(select(User).where(User.email == "new@acme.dev")) is None


def test_suspended_account_cant_accept(client, db, auth, refs):
    """A suspended account that tries to join through an invite gets 409."""
    token = invite(client, auth("manager"), "lena@harbor.dev").json()["token"]
    db.get(User, refs.users["lena"]).status = "suspended"
    db.commit()
    assert client.post(ACCEPT, json={"token": token, "password": "123456"}).status_code == 409


def test_expired_invites_leave_the_list_and_the_count(client, db, auth):
    """An invite past its expiry is no longer listed or counted as pending."""
    body = invite(client, auth("manager")).json()
    db.get(Invite, body["id"]).expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    assert "new@acme.dev" not in {i["email"] for i in client.get(INVITES, headers=auth("manager")).json()}
    assert client.get("/api/v1/team/overview", headers=auth("manager")).json()["pending_invites"] == 1


def test_wrong_passwords_on_one_invite_are_limited(client, auth):
    """After 5 wrong passwords for one invite, even the right password is 429 with Retry-After."""
    token = invite(client, auth("manager"), "lena@harbor.dev").json()["token"]
    for _ in range(5):
        assert client.post(ACCEPT, json={"token": token, "password": "wrong-pass"}).status_code == 401
    res = client.post(ACCEPT, json={"token": token, "password": "123456"})
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_remove_members(client, auth, refs, who):
    """Removing a member as a Creator or an Approver is 403."""
    assert client.delete(f"{MEMBERS}/{refs.users['maya']}", headers=auth(who)).status_code == 403


def test_remove_another_workspaces_member_is_404(client, auth, refs):
    """Removing Omar from Vibe Studio is 404: he isn't in this workspace."""
    assert client.delete(f"{MEMBERS}/{refs.users['omar']}", headers=auth("manager")).status_code == 404


def test_a_second_manager_can_be_removed(client, auth, refs):
    """With two Managers, removing one is 204 and the other stays."""
    assert client.patch(f"{MEMBERS}/{refs.users['dev']}", json={"role": "manager"},
                        headers=auth("manager")).status_code == 200
    assert client.delete(f"{MEMBERS}/{refs.users['dev']}", headers=auth("manager")).status_code == 204
    emails = {m["email"] for m in client.get(MEMBERS, headers=auth("manager")).json()}
    assert "manager@demo.dev" in emails and "dev@demo.dev" not in emails


def test_setting_the_same_role_changes_nothing(client, db, auth, refs):
    """Giving Maya the role she already has is 200 and writes no audit row."""
    res = client.patch(f"{MEMBERS}/{refs.users['maya']}", json={"role": "creator"}, headers=auth("manager"))
    assert res.status_code == 200
    assert db.scalar(select(AuditLog.id).where(AuditLog.verb == "changed role to creator")) is None


def test_platform_admin_has_no_team_access(client, auth):
    """The platform admin belongs to no workspace: team routes and invites are 403."""
    assert client.get(MEMBERS, headers=auth("platform")).status_code == 403
    assert invite(client, auth("platform")).status_code == 403


def test_invites_and_removals_are_audited(client, db, auth, refs):
    """Inviting, revoking and removing each leave an audit row naming the person."""
    invite_id = invite(client, auth("manager")).json()["id"]
    client.delete(f"{INVITES}/{invite_id}", headers=auth("manager"))
    client.delete(f"{MEMBERS}/{refs.users['maya']}", headers=auth("manager"))
    rows = {(r.verb, r.target) for r in db.scalars(select(AuditLog))}
    assert ("invited creator", "new@acme.dev") in rows
    assert ("revoked invite", "new@acme.dev") in rows
    assert ("removed member", "maya@demo.dev") in rows


@pytest.mark.parametrize("method", ["DELETE", "OPTIONS"])
def test_accept_invite_path_does_not_match_invite_id_route(client, method):
    """DELETE or OPTIONS on /invites/accept is 405 (POST only), not the revoke route's 422."""
    response = client.request(method, ACCEPT)
    assert response.status_code == 405
    assert response.headers.get("allow", "").upper() == "POST"
