"""Sign in with Google, for existing accounts only, with Google's tokeninfo answered by a fake."""

from __future__ import annotations

from dataclasses import replace

import httpx2
import pytest

from app.core import config
from app.models import User
from app.services import google_auth

GOOGLE = "/api/v1/auth/google"
CLIENT_ID = "123-vibe.apps.googleusercontent.com"


@pytest.fixture
def google(monkeypatch):
    """Google sign-in is set up; the test says what Google's tokeninfo answers. Returns the requests it got."""
    monkeypatch.setattr(google_auth, "settings", replace(config.settings, google_client_id=CLIENT_ID))
    seen: list[httpx2.Request] = []

    def answer(status: int = 200, **claims):
        body = {"aud": CLIENT_ID, "iss": "https://accounts.google.com", "email_verified": "true", **claims}
        monkeypatch.setattr(google_auth, "client", lambda: httpx2.Client(transport=httpx2.MockTransport(
            lambda r: seen.append(r) or httpx2.Response(status, json=body if status == 200 else {"error": "invalid_token"}))))
        return seen

    return answer


def test_an_existing_account_signs_in_with_its_google_email(client, refs, google):
    """Google's verified email matches an account (any letter case): tokens come back for that person."""
    seen = google(email="Creator@Demo.dev")
    res = client.post(GOOGLE, json={"credential": "google-id-token"})
    assert res.status_code == 200
    assert res.json()["user"]["email"] == "creator@demo.dev" and res.json()["access_token"]
    assert seen[0].url.params["id_token"] == "google-id-token"


def test_a_google_email_with_no_account_is_turned_away(client, db, refs, google):
    """Google never creates an account: an unknown email gets 403 saying to sign up or ask for an invite."""
    google(email="stranger@gmail.com")
    res = client.post(GOOGLE, json={"credential": "t"})
    assert res.status_code == 403 and "ask a Manager to invite you" in res.json()["detail"]
    assert db.query(User).filter_by(email="stranger@gmail.com").count() == 0


@pytest.mark.parametrize("status,claims,reason", [
    (400, {}, "didn't accept"),
    (200, {"email": "creator@demo.dev", "aud": "someone-elses-app"}, "different app"),
    (200, {"email": "creator@demo.dev", "iss": "evil.example"}, "different app"),
    (200, {"email": "creator@demo.dev", "email_verified": "false"}, "hasn't verified"),
])
def test_a_token_that_isnt_ours_or_verified_is_401(client, google, status, claims, reason):
    """A forged or expired token, one made for another app or issuer, or an unverified email is refused."""
    google(status, **claims)
    res = client.post(GOOGLE, json={"credential": "t"})
    assert res.status_code == 401 and reason in res.json()["detail"]


def test_a_suspended_account_cannot_sign_in_with_google(client, db, refs, google):
    """Google sign-in follows the same rules as a password: a suspended account gets 403."""
    db.get(User, refs.users["creator"]).status = "suspended"
    db.commit()
    google(email="creator@demo.dev")
    assert client.post(GOOGLE, json={"credential": "t"}).status_code == 403


def test_without_a_client_id_google_sign_in_is_off(client):
    """With GOOGLE_CLIENT_ID empty the route says Google sign-in isn't set up, and never calls Google."""
    res = client.post(GOOGLE, json={"credential": "t"})
    assert res.status_code == 401 and "isn't set up" in res.json()["detail"]
