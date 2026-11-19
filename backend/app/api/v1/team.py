"""Team tab: members, overview, activity and invites (US10, US11).

Members, the overview and activity come from the database. Invites are kept
in memory until the team PR moves them onto the database with accept,
role changes and removal.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select

from app.core.deps import DB, Member
from app.models import AuditLog, Campaign, ContentPiece, ContentVersion, Membership, User

router = APIRouter(prefix="/api/v1/team", tags=["team"])

DECISION_VERBS = ("approved", "rejected", "requested changes on")

INVITES: list[dict] = []

Role = Literal["manager", "approver", "creator"]


class InviteIn(BaseModel):
    email: EmailStr
    role: Role


def _workspace_users(db, workspace_id: int) -> list[tuple[User, Membership]]:
    rows = db.execute(
        select(User, Membership).join(Membership).where(Membership.workspace_id == workspace_id).order_by(User.id)
    )
    return [tuple(row) for row in rows]


@router.get("/members")
def members(actor: Member, db: DB):
    ws = actor.workspace_id
    campaigns = dict(db.execute(
        select(Campaign.owner_id, func.count(Campaign.id)).where(Campaign.workspace_id == ws).group_by(Campaign.owner_id)
    ).all())
    pieces = dict(db.execute(
        select(ContentVersion.created_by_id, func.count(ContentVersion.id))
        .join(ContentPiece, ContentVersion.piece_id == ContentPiece.id).join(Campaign)
        .where(Campaign.workspace_id == ws, ContentVersion.number == 1).group_by(ContentVersion.created_by_id)
    ).all())
    reviews = dict(db.execute(
        select(AuditLog.actor_id, func.count(AuditLog.id))
        .where(AuditLog.workspace_id == ws, AuditLog.verb.in_(DECISION_VERBS)).group_by(AuditLog.actor_id)
    ).all())
    return [
        {
            "id": user.id, "email": user.email, "name": user.name, "role": m.role, "workspace_id": ws,
            "is_platform_admin": False, "is_active": user.status == "active", "status": user.status,
            "created_at": user.created_at, "campaigns": campaigns.get(user.id, 0),
            "pieces": pieces.get(user.id, 0), "reviews": reviews.get(user.id, 0),
        }
        for user, m in _workspace_users(db, ws)
    ]


@router.get("/overview")
def overview(actor: Member, db: DB):
    roles: dict[str, int] = {}
    team = _workspace_users(db, actor.workspace_id)
    for _, m in team:
        roles[m.role] = roles.get(m.role, 0) + 1
    statuses = dict(db.execute(
        select(ContentPiece.status, func.count(ContentPiece.id)).join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id).group_by(ContentPiece.status)
    ).all())
    return {
        "members": len(team),
        "roles": roles,
        "pending_invites": len(_workspace_invites(actor.workspace_id)),
        "posts": {s: statuses.get(s, 0) for s in ("in_review", "approved", "scheduled")},
    }


@router.get("/activity")
def activity(actor: Member, db: DB):
    rows = db.scalars(
        select(AuditLog).where(AuditLog.workspace_id == actor.workspace_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(12)
    )
    return [
        {
            "id": row.id, "actor": row.actor.email if row.actor else "", "verb": row.verb, "target": row.target,
            "piece_id": row.piece_id, "campaign_id": row.campaign_id, "channel": row.channel, "at": row.created_at,
        }
        for row in rows
    ]


def _workspace_invites(workspace_id: int) -> list[dict]:
    return [i for i in INVITES if i["workspace_id"] == workspace_id]


@router.get("/invites")
def list_invites(actor: Member):
    return _workspace_invites(actor.workspace_id)


@router.post("/invites", status_code=201)
def invite(body: InviteIn, actor: Member, db: DB):
    if actor.role != "manager":
        raise HTTPException(403, "Only a Manager can invite people")
    email = body.email.lower()
    member = db.scalar(select(User.id).where(User.email == email))
    if member is not None or any(i["email"] == email for i in INVITES):
        raise HTTPException(409, "Already on the team or invited")
    inv = {"id": len(INVITES) + 1, "email": email, "role": body.role, "workspace_id": actor.workspace_id,
           "invited_by": actor.email, "status": "pending", "created_at": datetime.now(timezone.utc)}
    INVITES.append(inv)
    return inv
