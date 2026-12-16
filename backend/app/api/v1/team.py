"""Team management: members, roles, invites and activity (US10, US11).

Managers invite people, change roles and remove members. Everyone in the
workspace can see who is on the team and what happened recently. A workspace
always keeps at least one Manager.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import selectinload

from app.api.v1.auth import _issue as issue_tokens
from app.core.config import settings
from app.core.deps import DB, Actor, Member, require_roles
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.core.paging import BEFORE, DOCUMENTED, NEXT_CURSOR, limit_query, page
from app.core.passwords import hash_password, verify_password
from app.core.rate_limit import login_failures
from app.core.security import hash_token, new_secret_token
from app.models import AuditLog, Campaign, ContentPiece, ContentVersion, Invite, Membership, User, utcnow
from app.schemas.auth import TokenOut
from app.schemas.team import (
    AcceptInviteIn,
    ActivityOut,
    InviteCreatedOut,
    InviteIn,
    InviteOut,
    MemberOut,
    OverviewOut,
    RoleIn,
)
from app.services.audit import record
from app.services.publishing import SCHEDULER_VERBS

router = APIRouter(prefix="/api/v1/team", tags=["team"])

DECISION_VERBS = ("approved", "signed off", "rejected", "requested changes on")
US10_11 = {"x-user-stories": ["US10", "US11"]}
US11 = {"x-user-stories": ["US11"]}
Manager = require_roles("manager")
CANT_JOIN = "That account belongs to the platform and can't join a workspace"


# ---------- members ----------


def _members(db, workspace_id: int) -> list[tuple[User, Membership]]:
    rows = db.execute(
        select(User, Membership).join(Membership)
        .where(Membership.workspace_id == workspace_id).order_by(User.id)
    )
    return [tuple(row) for row in rows]


def _counts(db, workspace_id: int) -> dict[str, dict[int, int]]:
    campaigns = db.execute(
        select(Campaign.owner_id, func.count(Campaign.id))
        .where(Campaign.workspace_id == workspace_id).group_by(Campaign.owner_id)
    ).all()
    pieces = db.execute(
        select(ContentVersion.created_by_id, func.count(ContentVersion.id))
        .join(ContentPiece, ContentVersion.piece_id == ContentPiece.id).join(Campaign)
        .where(Campaign.workspace_id == workspace_id, ContentVersion.number == 1)
        .group_by(ContentVersion.created_by_id)
    ).all()
    reviews = db.execute(
        select(AuditLog.actor_id, func.count(AuditLog.id))
        .where(AuditLog.workspace_id == workspace_id, AuditLog.verb.in_(DECISION_VERBS))
        .group_by(AuditLog.actor_id)
    ).all()
    return {"campaigns": dict(campaigns), "pieces": dict(pieces), "reviews": dict(reviews)}


def _member_out(user: User, membership: Membership, counts: dict[str, dict[int, int]]) -> MemberOut:
    return MemberOut(
        id=user.id, email=user.email, name=user.name, role=membership.role, workspace_id=membership.workspace_id,
        is_active=user.status == "active", status=user.status, created_at=user.created_at,
        campaigns=counts["campaigns"].get(user.id, 0), pieces=counts["pieces"].get(user.id, 0),
        reviews=counts["reviews"].get(user.id, 0),
    )


def _membership(db, actor: Actor, user_id: int) -> Membership:
    membership = db.scalar(
        select(Membership).where(Membership.workspace_id == actor.workspace_id, Membership.user_id == user_id)
    )
    if membership is None:
        raise HTTPException(404, "Member not found")
    return membership


def _managers(db, workspace_id: int) -> int:
    # The Manager rows are locked while they are counted (PostgreSQL; SQLite ignores the lock), so two
    # Managers demoting each other at the same moment can't both pass the last-Manager check.
    return len(db.scalars(
        select(Membership.id)
        .where(Membership.workspace_id == workspace_id, Membership.role == "manager")
        .with_for_update()
    ).all())


@router.get(
    "/members", response_model=list[MemberOut], responses=errors(401, 403), openapi_extra=US10_11,
    summary="Everyone in your workspace, with their role and how much they've done",
)
def list_members(actor: Member, db: DB):
    counts = _counts(db, actor.workspace_id)
    return [_member_out(user, m, counts) for user, m in _members(db, actor.workspace_id)]


@router.patch(
    "/members/{user_id}", response_model=MemberOut, responses=errors(401, 403, 404, 409), openapi_extra=US11,
    summary="Change a member's role (Manager only)",
    description="The workspace must keep at least one Manager, so the last Manager can't be demoted (409).",
)
def change_role(user_id: DatabasePathId, body: RoleIn, db: DB, actor: Actor = Manager):
    membership = _membership(db, actor, user_id)
    if membership.role == body.role:
        return _member_out(membership.user, membership, _counts(db, actor.workspace_id))
    if membership.role == "manager" and _managers(db, actor.workspace_id) == 1:
        raise HTTPException(409, "A workspace needs at least one Manager; promote someone else first")
    previous, membership.role = membership.role, body.role
    record(db, actor.user, f"changed role to {body.role}", workspace_id=actor.workspace_id,
           target=membership.user.email, from_status=previous, to_status=body.role)
    db.commit()
    return _member_out(membership.user, membership, _counts(db, actor.workspace_id))


@router.delete(
    "/members/{user_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404, 409),
    openapi_extra=US11,
    summary="Remove someone from the workspace (Manager only)",
    description="Their account stays, and so does their work: campaigns, posts and decisions keep their name. "
                "The last Manager can't be removed (409).",
)
def remove_member(user_id: DatabasePathId, db: DB, actor: Actor = Manager):
    membership = _membership(db, actor, user_id)
    if membership.role == "manager" and _managers(db, actor.workspace_id) == 1:
        raise HTTPException(409, "A workspace needs at least one Manager; promote someone else first")
    record(db, actor.user, "removed member", workspace_id=actor.workspace_id, target=membership.user.email,
           from_status=membership.role)
    db.delete(membership)
    db.commit()
    return Response(status_code=204)


# ---------- overview and activity ----------


@router.get(
    "/overview", response_model=OverviewOut, responses=errors(401, 403), openapi_extra=US10_11,
    summary="Team size by role, pending invites and the review pipeline",
)
def overview(actor: Member, db: DB):
    roles: dict[str, int] = {}
    team = _members(db, actor.workspace_id)
    for _, membership in team:
        roles[membership.role] = roles.get(membership.role, 0) + 1
    statuses = dict(db.execute(
        select(ContentPiece.status, func.count(ContentPiece.id)).join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id).group_by(ContentPiece.status)
    ).all())
    return OverviewOut(
        members=len(team),
        roles=roles,
        pending_invites=len(_pending_invites(db, actor.workspace_id)),
        posts={s: statuses.get(s, 0) for s in ("in_review", "awaiting_signoff", "approved", "scheduled")},
    )


@router.get(
    "/activity", response_model=list[ActivityOut], responses={**errors(401, 403, 422), **DOCUMENTED},
    openapi_extra=US10_11, summary="The workspace's recorded actions, newest first, a page at a time",
    description=f"12 at a time by default; while there are older ones, {NEXT_CURSOR} holds the cursor for `before`.",
)
def activity(actor: Member, db: DB, response: Response, limit: int = limit_query(12), before: str | None = BEFORE):
    rows = page(db, select(AuditLog).where(AuditLog.workspace_id == actor.workspace_id)
                .options(selectinload(AuditLog.actor)),
                key=AuditLog.created_at, key_of=lambda r: r.created_at, id_col=AuditLog.id, limit=limit,
                before=before, response=response)
    return [
        ActivityOut(id=row.id, actor=row.actor.email if row.actor else
                    "scheduler" if row.verb in SCHEDULER_VERBS else "", verb=row.verb, target=row.target,
                    piece_id=row.piece_id, campaign_id=row.campaign_id, channel=row.channel, at=row.created_at)
        for row in rows
    ]


# ---------- invites ----------


def _pending_invites(db, workspace_id: int) -> list[Invite]:
    return list(db.scalars(
        select(Invite).where(Invite.workspace_id == workspace_id, Invite.status == "pending",
                             Invite.expires_at > utcnow()).order_by(Invite.id)
    ))


def _invite_out(invite: Invite) -> InviteOut:
    return InviteOut(
        id=invite.id, workspace_id=invite.workspace_id, email=invite.email, role=invite.role,
        invited_by=invite.invited_by.email if invite.invited_by else "", status=invite.status,
        expires_at=invite.expires_at, created_at=invite.created_at,
    )


@router.get(
    "/invites", response_model=list[InviteOut], responses=errors(401, 403), openapi_extra=US11,
    summary="Invites that haven't been accepted, revoked or expired",
)
def list_invites(actor: Member, db: DB):
    return [_invite_out(i) for i in _pending_invites(db, actor.workspace_id)]


@router.post(
    "/invites", status_code=201, response_model=InviteCreatedOut, responses=errors(401, 403, 409, 422),
    openapi_extra=US11,
    summary="Invite someone to the workspace with a role (Manager only)",
    description="Returns a one-time token, shown only here. The person accepts with POST /team/invites/accept "
                f"within {settings.invite_days} days. Inviting someone already in the workspace, or with a "
                "pending invite, is 409.",
)
def create_invite(body: InviteIn, db: DB, actor: Actor = Manager):
    email = body.email.lower()
    already_member = db.scalar(
        select(Membership.id).join(User)
        .where(Membership.workspace_id == actor.workspace_id, User.email == email)
    )
    if already_member is not None:
        raise HTTPException(409, "That person is already in this workspace")
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None and existing.is_platform_admin:
        raise HTTPException(409, CANT_JOIN)
    if any(i.email == email for i in _pending_invites(db, actor.workspace_id)):
        raise HTTPException(409, "That person already has a pending invite")
    token = new_secret_token()
    invite = Invite(
        workspace_id=actor.workspace_id, email=email, role=body.role, token_hash=hash_token(token),
        invited_by_id=actor.id, expires_at=utcnow() + timedelta(days=settings.invite_days),
    )
    db.add(invite)
    db.flush()
    record(db, actor.user, f"invited {body.role}", workspace_id=actor.workspace_id, target=email)
    db.commit()
    return InviteCreatedOut(**_invite_out(invite).model_dump(), token=token)


# :int keeps DELETE /invites/accept from matching this route and answering 422.
@router.delete(
    "/invites/{invite_id:int}", status_code=204, response_class=Response, responses=errors(401, 403, 404, 409),
    openapi_extra=US11,
    summary="Revoke a pending invite (Manager only)",
)
def revoke_invite(invite_id: DatabasePathId, db: DB, actor: Actor = Manager):
    invite = db.get(Invite, invite_id)
    if invite is None or invite.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Invite not found")
    if invite.status != "pending":
        raise HTTPException(409, f"This invite was already {invite.status}")
    invite.status = "revoked"
    record(db, actor.user, "revoked invite", workspace_id=actor.workspace_id, target=invite.email)
    db.commit()
    return Response(status_code=204)


@router.post(
    "/invites/accept", response_model=TokenOut, responses=errors(401, 404, 409, 429), openapi_extra=US11,
    summary="Accept an invite and sign in",
    description="No sign-in needed: the token is the proof. A new email gets an account with the given password. "
                "An email that already has an account must give that account's password (401 if wrong; after 5 "
                "wrong tries for one invite, 429) and gains a membership. An unknown token is 404; a used, "
                "revoked or expired one is 409. The platform admin's account can't join a workspace (409).",
)
def accept_invite(body: AcceptInviteIn, db: DB):
    invite = db.scalar(select(Invite).where(Invite.token_hash == hash_token(body.token)))
    if invite is None:
        raise HTTPException(404, "Invite not found")
    if invite.status != "pending":
        raise HTTPException(409, f"This invite was already {invite.status}")
    if invite.expires_at <= utcnow():
        raise HTTPException(409, "This invite has expired; ask a Manager for a new one")
    if invite.workspace.status != "active":
        raise HTTPException(409, "This workspace is suspended")
    key = f"accept:{invite.id}"
    user = db.scalar(select(User).where(User.email == invite.email))
    if user is None:
        if len(body.password) < 8:
            raise HTTPException(422, "Choose a password of at least 8 characters")
        user = User(email=invite.email, name=body.name or invite.email.split("@")[0],
                    hashed_password=hash_password(body.password))
        db.add(user)
    else:
        if user.is_platform_admin:
            raise HTTPException(409, CANT_JOIN)
        wait = login_failures.retry_after(key)
        if wait:
            raise HTTPException(429, f"Too many wrong passwords for this invite. Try again in {wait} seconds.",
                                headers={"Retry-After": str(wait)})
        if not verify_password(body.password, user.hashed_password):
            login_failures.fail(key)
            raise HTTPException(401, "This email already has an account; use its password to accept")
        if user.status != "active":
            raise HTTPException(409, "This account is suspended")
        if any(m.workspace_id == invite.workspace_id for m in user.memberships):
            raise HTTPException(409, "You're already in this workspace")
    # Claim the invite in one step: of two requests with the same token, only one changes the row.
    claimed = db.execute(
        update(Invite).where(Invite.id == invite.id, Invite.status == "pending").values(status="accepted")
    ).rowcount
    if claimed != 1:
        raise HTTPException(409, "This invite was already accepted")
    login_failures.clear(key)
    db.add(Membership(user=user, workspace_id=invite.workspace_id, role=invite.role))
    db.flush()
    record(db, user, f"joined as {invite.role}", workspace_id=invite.workspace_id, target=user.email)
    db.commit()
    db.refresh(user)
    return issue_tokens(db, user)
