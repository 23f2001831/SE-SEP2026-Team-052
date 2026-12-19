"""Who is calling, and what they may touch: the AccessPolicy from the M2 design.

Every route depends on one of these. The checks run on the server for every
request, so hiding a button in the frontend is never the only protection.

    CurrentUser   any signed-in, active account (401 if not signed in, 403 if suspended)
    Member        a member of an active workspace; carries their role there
    require_roles("manager", ...)   a Member holding one of those roles
    PlatformAdmin the platform operator, who belongs to no workspace

Workspace data is always looked up through the caller's workspace, so an id
from another workspace answers 404, exactly like an id that doesn't exist.

Inside the workspace, everyone sees the list of campaigns, but only the people
assigned to one open it and work on it: its main Creator and helping Creators,
its main Approver and helping Approvers, and every Manager. Anyone else gets 403.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import exists, or_, select, true
from sqlalchemy.orm import Session

from app.core.ids import MAX_DATABASE_ID
from app.core.security import InvalidToken, decode_access_token
from app.db import get_db
from app.models import Campaign, CampaignHelper, ContentPiece, Membership, User, Workspace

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
        int | None,
        Header(
            description="Which workspace to act in, for people in more than one",
            ge=1,
            le=MAX_DATABASE_ID,
        ),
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


NOT_ASSIGNED = "You aren't assigned to this campaign; ask a Manager to add you"


def creator_ids(campaign: Campaign) -> set[int]:
    """Who works on the posts: the main Creator and the helping Creators."""
    helpers = {h.user_id for h in campaign.helpers if h.role == "creator"}
    return helpers | ({campaign.owner_id} if campaign.owner_id else set())


def approver_ids(campaign: Campaign) -> set[int]:
    """Who reviews the posts: the main Approver and the helping Approvers."""
    helpers = {h.user_id for h in campaign.helpers if h.role == "approver"}
    return helpers | ({campaign.approver_id} if campaign.approver_id else set())


def is_assigned(actor: Actor, campaign: Campaign) -> bool:
    """Managers are on every campaign; a Creator or Approver only on the ones they're assigned to."""
    if actor.role == "manager":
        return True
    return actor.id in (creator_ids(campaign) if actor.role == "creator" else approver_ids(campaign))


def assigned_campaigns(actor: Actor):
    """The same rule as a query condition on Campaign, for lists such as the review board."""
    if actor.role == "manager":
        return true()
    main = Campaign.owner_id if actor.role == "creator" else Campaign.approver_id
    helper = exists().where(CampaignHelper.campaign_id == Campaign.id, CampaignHelper.user_id == actor.id,
                            CampaignHelper.role == actor.role)
    return or_(main == actor.id, helper)


def campaign_in_workspace(db: Session, actor: Actor, campaign_id: int) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Campaign not found")
    if not is_assigned(actor, campaign):
        raise HTTPException(403, NOT_ASSIGNED)
    return campaign


def piece_in_workspace(db: Session, actor: Actor, piece_id: int) -> ContentPiece:
    piece = db.get(ContentPiece, piece_id)
    if piece is None or piece.campaign.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Post not found")
    if not is_assigned(actor, piece.campaign):
        raise HTTPException(403, NOT_ASSIGNED)
    return piece


def can_edit_campaign(actor: Actor, campaign: Campaign) -> bool:
    """Managers edit every campaign in their workspace; Creators the ones they're assigned to."""
    return actor.role == "manager" or (actor.role == "creator" and actor.id in creator_ids(campaign))
