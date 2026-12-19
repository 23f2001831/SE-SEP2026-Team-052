"""Sign-up, sign-in, refresh, sign-out and the current user (US11)."""

from __future__ import annotations

from datetime import timedelta

import jwt
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import ALGORITHM, create_access_token
from app.models import BrandKit, Membership, RefreshToken, User, Workspace, utcnow

LOGIN = "/api/v1/auth/login"


def login(client, email="creator@demo.dev", password="123456"):
    return client.post(LOGIN, json={"email": email, "password": password})


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    """GET /health answers 200 {"status": "ok"} without signing in."""
    assert client.get("/health").json() == {"status": "ok"}


def test_login_returns_tokens_and_the_user(client, refs):
    """200 with an access token, a refresh token, expires_in and the user with their role and workspace."""
    res = login(client)
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == settings.access_token_minutes * 60
    assert body["user"]["role"] == "creator"
    assert body["user"]["workspace_id"] == refs.workspaces["vibe"]
    assert body["user"]["workspace_name"] == "Vibe Studio"


def test_login_email_is_case_insensitive(client, refs):
    """Signing in as CREATOR@Demo.dev works like creator@demo.dev."""
    assert login(client, "CREATOR@Demo.dev").status_code == 200


@pytest.mark.parametrize("email,password", [("creator@demo.dev", "wrong"), ("nobody@demo.dev", "123456")])
def test_bad_credentials_are_401(client, refs, email, password):
    """401 "Invalid email or password", the same for a wrong password and an unknown email."""
    res = login(client, email, password)
    assert res.status_code == 401 and res.json() == {"detail": "Invalid email or password"}


def test_login_is_limited_after_five_failures(client, refs):
    """The sixth wrong password within 15 minutes gets 429 with Retry-After, even with the right password."""
    for _ in range(5):
        assert login(client, password="wrong").status_code == 401
    res = login(client)
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0


def test_access_token_works_for_me(client, refs):
    """GET /auth/me with the access token returns the signed-in user."""
    token = login(client).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers=bearer(token))
    assert me.status_code == 200 and me.json()["email"] == "creator@demo.dev"


def test_me_needs_a_token(client, refs):
    """GET /auth/me without a token is 401 with a WWW-Authenticate header."""
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401 and res.headers["WWW-Authenticate"] == "Bearer"


def test_expired_access_token_is_401(client, refs):
    """An access token past its expiry is rejected with 401."""
    token = create_access_token(refs.users["creator"], now=utcnow() - timedelta(hours=2))
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


def test_token_signed_with_another_key_is_401(client, refs):
    """A token signed with a different secret is rejected with 401."""
    forged = jwt.encode({"sub": str(refs.users["manager"]), "typ": "access", "exp": utcnow() + timedelta(minutes=5)},
                        "not-the-real-secret-key-0123456789abcdef", algorithm=ALGORITHM)
    assert client.get("/api/v1/auth/me", headers=bearer(forged)).status_code == 401


def test_refresh_token_is_not_an_access_token(client, refs):
    """Sending the refresh token as a bearer token is 401."""
    refresh = login(client).json()["refresh_token"]
    assert client.get("/api/v1/auth/me", headers=bearer(refresh)).status_code == 401


def test_register_creates_a_workspace_with_you_as_manager(client, db, refs):
    """201: a new workspace, a Manager membership and an empty brand kit; the new workspace sees no campaigns."""
    res = client.post("/api/v1/auth/register",
                      json={"email": "Ana@Acme.dev", "password": "long-enough", "workspace_name": "Acme"})
    assert res.status_code == 201
    user = res.json()["user"]
    assert user["email"] == "ana@acme.dev" and user["name"] == "ana" and user["role"] == "manager"
    assert user["workspace_name"] == "Acme" and user["workspace_id"] != refs.workspaces["vibe"]
    workspace = db.get(Workspace, user["workspace_id"])
    assert [k.name for k in db.scalars(select(BrandKit).where(BrandKit.workspace_id == workspace.id))] == ["Acme"]
    stored = db.scalar(select(User).where(User.email == "ana@acme.dev"))
    assert stored.hashed_password.startswith("$argon2id$") and "long-enough" not in stored.hashed_password
    assert client.get("/api/v1/campaigns", headers=bearer(res.json()["access_token"])).json() == []


def test_register_duplicate_email_is_409(client, refs):
    """Registering an email that already has an account is 409, whatever its case."""
    res = client.post("/api/v1/auth/register", json={"email": "Creator@demo.dev", "password": "long-enough"})
    assert res.status_code == 409


@pytest.mark.parametrize("body", [
    {"email": "x@acme.dev", "password": "short"},
    {"email": "not-an-email", "password": "long-enough"},
    {"email": "x@acme.dev", "password": "long-enough", "workspace_name": "   "},
])
def test_register_validates_input(client, refs, body):
    """422 for a password under 8 characters, an invalid email or a blank workspace name."""
    assert client.post("/api/v1/auth/register", json=body).status_code == 422


def test_refresh_rotates_the_token(client, refs):
    """200 with new tokens; the old refresh token can't be used again."""
    first = login(client).json()["refresh_token"]
    res = client.post("/api/v1/auth/refresh", json={"refresh_token": first})
    assert res.status_code == 200
    second = res.json()["refresh_token"]
    assert second != first
    assert client.get("/api/v1/auth/me", headers=bearer(res.json()["access_token"])).status_code == 200


def test_reusing_a_refresh_token_signs_out_everywhere(client, db, refs):
    """Using a spent refresh token is 401 and revokes every other session of that user."""
    first = login(client).json()["refresh_token"]
    second = client.post("/api/v1/auth/refresh", json={"refresh_token": first}).json()["refresh_token"]
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": first}).status_code == 401
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": second}).status_code == 401
    active = db.scalars(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))).all()
    assert active == []


def test_unknown_refresh_token_is_401(client, refs):
    """A refresh token the server never issued is 401."""
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": "made-up"}).status_code == 401


def test_logout_revokes_the_refresh_token(client, refs):
    """204, and the refresh token no longer works; logging out twice is still 204."""
    refresh = login(client).json()["refresh_token"]
    assert client.post("/api/v1/auth/logout", json={"refresh_token": refresh}).status_code == 204
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401
    assert client.post("/api/v1/auth/logout", json={"refresh_token": refresh}).status_code == 204


def test_suspended_account_cannot_sign_in_or_use_its_token(client, db, refs):
    """A suspended user gets 403 at sign-in, and their existing token stops working with 403."""
    token = login(client).json()["access_token"]
    db.get(User, refs.users["creator"]).status = "suspended"
    db.commit()
    assert login(client).status_code == 403
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 403


def test_member_of_a_suspended_workspace_cannot_sign_in(client, db, refs):
    """403 "This workspace is suspended" when the user's only workspace is suspended."""
    db.get(Workspace, refs.workspaces["vibe"]).status = "suspended"
    db.commit()
    res = login(client, "manager@demo.dev")
    assert res.status_code == 403 and res.json()["detail"] == "This workspace is suspended"


def test_platform_admin_has_no_workspace(client, refs):
    """The platform admin signs in with role platform_admin and no workspace."""
    user = login(client, "platform@demo.dev").json()["user"]
    assert user["role"] == "platform_admin" and user["workspace_id"] is None and user["is_platform_admin"]


def test_workspace_shows_the_quota(client, auth, refs):
    """GET /workspace returns the caller's workspace with its generation quota and use."""
    res = client.get("/api/v1/workspace", headers=auth("manager"))
    assert res.status_code == 200
    assert res.json() | {"id": 0} == {"id": 0, "name": "Vibe Studio", "plan": "pro", "status": "active",
                                     "generation_quota": 500, "generations_used": 184}


def test_membership_in_two_workspaces_picks_one_with_a_header(client, db, auth, refs):
    """With X-Workspace-Id the caller acts in that workspace; without it, in their first one."""
    db.add(Membership(user_id=refs.users["manager"], workspace_id=refs.workspaces["harbor"], role="approver"))
    db.commit()
    headers = auth("manager")
    titles = {c["title"] for c in client.get("/api/v1/campaigns", headers=headers).json()}
    assert "Winter blend" not in titles
    headers["X-Workspace-Id"] = str(refs.workspaces["harbor"])
    titles = {c["title"] for c in client.get("/api/v1/campaigns", headers=headers).json()}
    assert titles == {"Winter blend"}


# ---------- pasting tokens (the API reference's Authorize box, Postman, curl) ----------


@pytest.mark.parametrize("value", ["Bearer {t}", "Bearer Bearer {t}", 'Bearer "{t}"', "Bearer  bearer {t} "])
def test_token_pasted_with_a_prefix_or_quotes_still_works(client, refs, value):
    """Swagger adds "Bearer " itself, so a pasted "Bearer <token>" (or quotes) must not turn into a 401."""
    token = create_access_token(refs.users["creator"])
    res = client.get("/api/v1/auth/me", headers={"Authorization": value.format(t=token)})
    assert res.status_code == 200 and res.json()["email"] == "creator@demo.dev"


def test_401_messages_say_what_went_wrong(client, refs):
    """No token, an expired token and a refresh token each get their own explanation."""
    assert "Authorization: Bearer" in client.get("/api/v1/auth/me").json()["detail"]
    old = create_access_token(refs.users["creator"], now=utcnow() - timedelta(hours=2))
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old}"})
    assert res.status_code == 401 and "expired" in res.json()["detail"]
    login = client.post("/api/v1/auth/login", json={"email": "creator@demo.dev", "password": "123456"}).json()
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login['refresh_token']}"})
    assert res.status_code == 401 and "isn't valid" in res.json()["detail"]


# ---------- the welcome guide ----------

GUIDE_SEEN = "/api/v1/auth/me/guide-seen"


def test_a_first_sign_in_has_not_seen_the_guide(client, refs):
    """Signing in for the first time returns guide_seen false, so the app greets them with the guide."""
    assert login(client).json()["user"]["guide_seen"] is False


def test_marking_the_guide_seen_sticks(client, db, auth, refs):
    """200 with guide_seen true; /auth/me and the next sign-in say so too."""
    res = client.post(GUIDE_SEEN, headers=auth("creator"))
    assert res.status_code == 200 and res.json()["guide_seen"] is True
    assert client.get("/api/v1/auth/me", headers=auth("creator")).json()["guide_seen"] is True
    assert login(client).json()["user"]["guide_seen"] is True


def test_marking_it_again_keeps_the_first_date(client, db, auth, refs):
    """A second call changes nothing: the date the guide was first seen stays."""
    client.post(GUIDE_SEEN, headers=auth("creator"))
    first = db.get(User, refs.users["creator"]).guide_seen_at
    client.post(GUIDE_SEEN, headers=auth("creator"))
    db.expire_all()
    assert db.get(User, refs.users["creator"]).guide_seen_at == first


def test_marking_the_guide_seen_needs_a_token(client, refs):
    """401 without signing in."""
    assert client.post(GUIDE_SEEN).status_code == 401
