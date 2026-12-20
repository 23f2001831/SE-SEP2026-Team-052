"""Sign in with Google: check the ID token the Google button gave the browser, and return its email.

The browser's Google button (Google Identity Services) hands the website a signed ID token. We ask Google's
tokeninfo endpoint whether it is genuine, then check it was made for our app (its audience is our client id),
by Google (its issuer) and for an email Google has verified. Only then is the email trusted. Accounts are
matched by that email; Google never creates an account here.

Setup: a Google Cloud OAuth client of type "Web application", with the website's address as an authorised
JavaScript origin. Its client id goes in GOOGLE_CLIENT_ID (API) and VITE_GOOGLE_CLIENT_ID (website).
"""

from __future__ import annotations

import httpx2

from app.core.config import settings

TOKENINFO = "https://oauth2.googleapis.com/tokeninfo"
ISSUERS = ("accounts.google.com", "https://accounts.google.com")


class GoogleError(Exception):
    """The token isn't a valid Google sign-in for this app; the message says why, in plain words."""


def client() -> httpx2.Client:
    return httpx2.Client(timeout=10)


def verified_email(credential: str) -> str:
    """The verified email inside a Google ID token made for this app; raises GoogleError otherwise."""
    if not settings.google_client_id:
        raise GoogleError("Google sign-in isn't set up on this server")
    try:
        with client() as http:
            res = http.get(TOKENINFO, params={"id_token": credential})
    except httpx2.HTTPError as exc:
        raise GoogleError("Couldn't reach Google to check the sign-in; try again") from exc
    if res.status_code != 200:  # Google answers 400 for a forged, broken or expired token
        raise GoogleError("Google didn't accept that sign-in; try again")
    info = res.json()
    if info.get("aud") != settings.google_client_id or info.get("iss") not in ISSUERS:
        raise GoogleError("That Google sign-in was made for a different app")
    if str(info.get("email_verified")).lower() != "true" or not info.get("email"):
        raise GoogleError("Google hasn't verified that email address")
    return info["email"].lower()
