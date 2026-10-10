from datetime import datetime
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, status
from ...schemas.types import UTCDatetime
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core import security
from ...core.deps import get_current_user, get_db, require_role
from ...models.campaign import Campaign
from ...models.content import AuditLog, ContentPiece, ContentVersion
from ...models.user import User

router = APIRouter(prefix="/team", tags=["team"])


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    role: str
    created_at: UTCDatetime
    campaigns_count: int = 0
    pieces_count: int = 0
    reviews_count: int = 0


class MemberCreateIn(BaseModel):
    email: str
    role: Literal["creator", "reviewer", "admin"] = "creator"
    password: str = Field(default="123456", min_length=6)


class PostToReviewOut(BaseModel):
    id: str
    campaign_id: str
    campaign_title: str
    channel: str
    status: str
    body_snippet: str
    version_number: int
    created_by_email: str
    updated_at: UTCDatetime | None = None


class TeamActivityOut(BaseModel):
    id: str
    actor_email: str
    actor_role: str
    action_type: str
    channel: str | None = None
    campaign_title: str | None = None
    piece_id: str | None = None
    comment: str | None = None
    created_at: UTCDatetime


class TeamOverviewOut(BaseModel):
    organisation_name: str
    total_members: int
    roles: dict[str, int]
    active_campaigns: int
    posts_in_review: int
    posts_changes_requested: int
    posts_approved: int
    posts_scheduled: int
    posts_published: int


@router.get("/overview", response_model=TeamOverviewOut)
async def team_overview(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    users = (await db.execute(select(User))).scalars().all()
    roles: dict[str, int] = {"admin": 0, "reviewer": 0, "creator": 0}
    for u in users:
        roles[u.role] = roles.get(u.role, 0) + 1

    campaign_count = (await db.execute(select(func.count(Campaign.id)))).scalar() or 0

    pieces = (await db.execute(select(ContentPiece.status))).scalars().all()
    status_counts: dict[str, int] = {}
    for st in pieces:
        status_counts[st] = status_counts.get(st, 0) + 1

    return TeamOverviewOut(
        organisation_name="SE Studio Organisation",
        total_members=len(users),
        roles=roles,
        active_campaigns=campaign_count,
        posts_in_review=status_counts.get("in_review", 0),
        posts_changes_requested=status_counts.get("changes_requested", 0),
        posts_approved=status_counts.get("approved", 0),
        posts_scheduled=status_counts.get("scheduled", 0),
        posts_published=status_counts.get("published", 0),
    )


@router.get("/members", response_model=list[MemberOut])
async def list_members(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    users = (
        (await db.execute(select(User).order_by(User.created_at.asc())))
        .scalars()
        .all()
    )

    campaigns_by_user = dict(
        (
            await db.execute(
                select(Campaign.owner_id, func.count(Campaign.id)).group_by(
                    Campaign.owner_id
                )
            )
        ).all()
    )

    versions_by_user = dict(
        (
            await db.execute(
                select(
                    ContentVersion.created_by, func.count(ContentVersion.id)
                ).group_by(ContentVersion.created_by)
            )
        ).all()
    )

    reviews_by_user = dict(
        (
            await db.execute(
                select(AuditLog.actor_id, func.count(AuditLog.id))
                .where(
                    AuditLog.to_status.in_(["approved", "changes_requested", "rejected"])
                )
                .group_by(AuditLog.actor_id)
            )
        ).all()
    )

    out = []
    for u in users:
        out.append(
            MemberOut(
                id=u.id,
                email=u.email,
                role=u.role,
                created_at=u.created_at,
                campaigns_count=campaigns_by_user.get(u.id, 0),
                pieces_count=versions_by_user.get(u.id, 0),
                reviews_count=reviews_by_user.get(u.id, 0),
            )
        )
    return out


@router.post("/members", response_model=MemberOut, status_code=201)
async def add_member(
    payload: MemberCreateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    existing = (
        (await db.execute(select(User).where(User.email == payload.email)))
        .scalar_one_or_none()
    )
    if existing is not None:
        raise HTTPException(status_code=400, detail="Teammate with this email already exists")

    new_user = User(
        email=payload.email,
        hashed_password=security.hash_password(payload.password),
        role=payload.role,
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    return MemberOut(
        id=new_user.id,
        email=new_user.email,
        role=new_user.role,
        created_at=new_user.created_at,
        campaigns_count=0,
        pieces_count=0,
        reviews_count=0,
    )


class RoleUpdateIn(BaseModel):
    role: Literal["creator", "reviewer", "admin"]


@router.patch("/members/{member_id}", response_model=MemberOut)
async def update_member_role(
    member_id: str,
    payload: RoleUpdateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    member = await db.get(User, member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Member not found")
    if member.id == user.id and payload.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot demote yourself")
    member.role = payload.role
    await db.commit()
    await db.refresh(member)
    return MemberOut(id=member.id, email=member.email, role=member.role, created_at=member.created_at)


@router.get("/posts-to-review", response_model=list[PostToReviewOut])
async def list_posts_to_review(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    pieces = (
        (
            await db.execute(
                select(ContentPiece)
                .where(ContentPiece.status.in_(["in_review", "changes_requested"]))
                .order_by(ContentPiece.created_at.desc())
            )
        )
        .scalars()
        .all()
    )

    out = []
    for p in pieces:
        campaign = await db.get(Campaign, p.campaign_id)
        latest_version = None
        creator_email = "team member"

        if p.current_version_id:
            latest_version = await db.get(ContentVersion, p.current_version_id)
            if latest_version and latest_version.created_by:
                creator_user = await db.get(User, latest_version.created_by)
                if creator_user:
                    creator_email = creator_user.email

        snippet = ""
        version_num = 1
        if latest_version:
            snippet = (latest_version.body or "")[:180]
            version_num = latest_version.version_number

        out.append(
            PostToReviewOut(
                id=p.id,
                campaign_id=p.campaign_id,
                campaign_title=campaign.title if campaign else "Untitled Campaign",
                channel=p.channel,
                status=p.status,
                body_snippet=snippet,
                version_number=version_num,
                created_by_email=creator_email,
                updated_at=p.created_at,
            )
        )
    return out


@router.get("/activity", response_model=list[TeamActivityOut])
async def list_team_activity(
    limit: int = 30,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    logs = (
        (
            await db.execute(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )

    out = []
    for log in logs:
        actor = await db.get(User, log.actor_id) if log.actor_id else None
        piece = await db.get(ContentPiece, log.piece_id) if log.piece_id else None
        campaign = None
        if log.campaign_id:
            campaign = await db.get(Campaign, log.campaign_id)
        elif piece:
            campaign = await db.get(Campaign, piece.campaign_id)

        action_type = f"{log.from_status or 'new'} → {log.to_status}"
        out.append(
            TeamActivityOut(
                id=log.id,
                actor_email=actor.email if actor else "system",
                actor_role=actor.role if actor else "service",
                action_type=action_type,
                channel=piece.channel if piece else None,
                campaign_title=campaign.title if campaign else None,
                piece_id=log.piece_id,
                comment=log.comment,
                created_at=log.created_at,
            )
        )
    return out
