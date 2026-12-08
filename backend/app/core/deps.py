"""Who is calling, and what they may touch: the AccessPolicy from the M2 design.

Every route depends on one of these. The checks run on the server for every
request, so hiding a button in the frontend is never the only protection.

    CurrentUser   any signed-in, active account (401 if not signed in, 403 if suspended)
    Member        a member of an active workspace; carries their role there
    require_roles("manager", ...)   a Member holding one of those roles
    PlatformAdmin the platform operator, who belongs to no workspace

Workspace data is always looked up through the caller's workspace, so an id
from another workspace answers 404, exactly like an id that doesn't exist.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.rate_limit import RequestLimiter
from app.core.security import InvalidToken, decode_access_token
from app.db import get_db
from app.models import Campaign, ContentPiece, Membership, User, Workspace

_bearer = HTTPBearer(auto_error=False, description="The access_token from /auth/login, /auth/register or /auth/refresh")

DB = Annotated[Session, Depends(get_db)]


def _bare(token: str) -> str:
    """The token itself, also when it was pasted with quotes or with "Bearer " (Swagger adds its own)."""
    token = token.strip().strip('"').strip()
    while token[:7].lower() == "bearer ":
        token = token[7:].strip()
    return token


def get_current_user(
    db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> User:
    if credentials is None:
        raise HTTPException(401, "Not authenticated: send the access_token from /api/v1/auth/login as "
                                 "`Authorization: Bearer <token>`", headers={"WWW-Authenticate": "Bearer"})
    try:
        user_id = decode_access_token(_bare(credentials.credentials))
    except InvalidToken as exc:
        raise HTTPException(401, str(exc), headers={"WWW-Authenticate": "Bearer"}) from None
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(401, "This account no longer exists (was the database seeded again?); sign in again",
                            headers={"WWW-Authenticate": "Bearer"})
    if user.status != "active":
        raise HTTPException(403, "This account is suspended")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True)
class Actor:
    """The signed-in user plus their membership in the workspace they're working in."""

    user: User
    membership: Membership

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def email(self) -> str:
        return self.user.email

    @property
    def role(self) -> str:
        return self.membership.role

    @property
    def workspace_id(self) -> int:
        return self.membership.workspace_id

    @property
    def workspace(self) -> Workspace:
        return self.membership.workspace


def get_member(
    user: CurrentUser,
    db: DB,
    x_workspace_id: Annotated[
        int | None, Header(description="Which workspace to act in, for people in more than one")
    ] = None,
) -> Actor:
    query = select(Membership).where(Membership.user_id == user.id).order_by(Membership.id)
    if x_workspace_id is not None:
        query = query.where(Membership.workspace_id == x_workspace_id)
    membership = db.scalars(query).first()
    if membership is None:
        raise HTTPException(403, "Only workspace members can access workspace content")
    if membership.workspace.status != "active":
        raise HTTPException(403, "This workspace is suspended")
    return Actor(user=user, membership=membership)


Member = Annotated[Actor, Depends(get_member)]


def require_roles(*roles: str):
    """A dependency that admits members holding one of ``roles`` and answers 403 to the rest."""

    def check(actor: Member) -> Actor:
        if actor.role not in roles:
            raise HTTPException(403, "Your role can't do this")
        return actor

    return Depends(check)


def get_platform_admin(user: CurrentUser) -> User:
    if not user.is_platform_admin:
        raise HTTPException(403, "Only the platform admin can do this")
    return user


PlatformAdmin = Annotated[User, Depends(get_platform_admin)]


# ---------- looking things up inside the caller's workspace ----------


def campaign_in_workspace(db: Session, actor: Actor, campaign_id: int) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Campaign not found")
    return campaign


def piece_in_workspace(db: Session, actor: Actor, piece_id: int) -> ContentPiece:
    piece = db.get(ContentPiece, piece_id)
    if piece is None or piece.campaign.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Post not found")
    return piece


def can_edit_campaign(actor: Actor, campaign: Campaign) -> bool:
    """Managers edit every campaign in their workspace; creators edit their own."""
    return actor.role == "manager" or (actor.role == "creator" and campaign.owner_id == actor.id)


# ---------- AI requests ----------

ai_requests = RequestLimiter(settings.ai_requests_per_minute, window=60)


def limit_ai_requests(user: CurrentUser) -> None:
    """429 with Retry-After when this person has made AI_REQUESTS_PER_MINUTE AI requests in the last minute."""
    wait = ai_requests.hit(f"user:{user.id}")
    if wait:
        raise HTTPException(429, f"Too many AI requests; try again in {wait} seconds",
                            headers={"Retry-After": str(wait)})


AILimit = Depends(limit_ai_requests)
