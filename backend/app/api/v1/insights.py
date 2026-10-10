"""Notifications feed + analytics summary (scoped to what the caller can see)."""

import hashlib
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.access import is_staff, scope_pieces
from ...core.deps import get_current_user, get_db
from ...models.campaign import Campaign
from ...models.content import AuditLog, ContentPiece, LLMCall
from ...models.user import User
from ...schemas.types import UTCDatetime
from ...services import jobs

router = APIRouter(tags=["insights"])

VERBS = {
    "in_review": "submitted for review",
    "approved": "approved",
    "rejected": "rejected",
    "changes_requested": "requested changes on",
    "scheduled": "scheduled",
    "published": "published",
    "failed": "failed to publish",
}


class NotificationOut(BaseModel):
    id: str
    message: str
    kind: str
    piece_id: str | None
    campaign_id: str | None
    created_at: UTCDatetime


@router.get("/notifications", response_model=list[NotificationOut])
async def notifications(
    limit: int = 30,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Status changes on your campaigns made by someone else; for reviewers,
    also anything newly waiting for review."""
    stmt = (
        select(AuditLog, ContentPiece.channel, Campaign.title, Campaign.owner_id, User.email)
        .join(ContentPiece, ContentPiece.id == AuditLog.piece_id)
        .join(Campaign, Campaign.id == ContentPiece.campaign_id)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .where(AuditLog.to_status.in_(list(VERBS)))
        .order_by(AuditLog.created_at.desc())
        .limit(min(limit, 100))
    )
    out = []
    for log, channel, title, owner_id, email in (await db.execute(stmt)).all():
        if log.actor_id == user.id:
            continue
        mine = owner_id == user.id
        queue = is_staff(user) and log.to_status == "in_review"
        if not (mine or queue):
            continue
        who = (email or "Scheduler").split("@")[0]
        out.append(NotificationOut(
            id=log.id,
            kind=log.to_status,
            message=f"{who} {VERBS[log.to_status]} the {channel} post in “{title}”"
            + (f": {log.comment}" if log.comment and log.to_status == "changes_requested" else ""),
            piece_id=log.piece_id,
            campaign_id=log.campaign_id,
            created_at=log.created_at,
        ))
    return out


def mock_engagement(piece_id: str, published_at: datetime | None) -> dict:
    """Deterministic fake metrics so the analytics view has something real-looking."""
    h = int(hashlib.sha1(piece_id.encode()).hexdigest()[:8], 16)
    impressions = 400 + h % 4600
    return {"impressions": impressions, "likes": impressions * (2 + h % 6) // 100,
            "comments": impressions * (h % 3 + 1) // 400, "clicks": impressions * (1 + h % 4) // 100}


@router.get("/analytics/summary")
async def analytics_summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    pieces = list((await db.execute(scope_pieces(select(ContentPiece), user))).scalars().all())
    pieces = [p for p in pieces if p.status != "archived"]
    ids = [p.id for p in pieces]
    by_status = Counter(p.status for p in pieces)
    by_channel = Counter(p.channel for p in pieces)

    audits = []
    if ids:
        audits = list((await db.execute(
            select(AuditLog).where(AuditLog.piece_id.in_(ids)).order_by(AuditLog.created_at)
        )).scalars().all())
    first_review: dict[str, datetime] = {}
    approved_at: dict[str, datetime] = {}
    published_at: dict[str, datetime] = {}
    decisions = Counter()
    for a in audits:
        if a.to_status == "in_review" and a.piece_id not in first_review:
            first_review[a.piece_id] = a.created_at
        if a.to_status == "approved" and a.piece_id not in approved_at:
            approved_at[a.piece_id] = a.created_at
        if a.to_status == "published":
            published_at[a.piece_id] = a.created_at
        if a.to_status in ("approved", "rejected", "changes_requested"):
            decisions[a.to_status] += 1
    waits = [(approved_at[p] - first_review[p]).total_seconds() / 3600
             for p in approved_at if p in first_review]
    total_decisions = sum(decisions.values())

    published = []
    for p in pieces:
        if p.status == "published":
            m = mock_engagement(p.id, published_at.get(p.id))
            published.append({"piece_id": p.id, "channel": p.channel, **m})
    engagement_by_channel: dict[str, dict] = {}
    for row in published:
        e = engagement_by_channel.setdefault(row["channel"], {"posts": 0, "impressions": 0, "likes": 0, "clicks": 0})
        e["posts"] += 1
        for k in ("impressions", "likes", "clicks"):
            e[k] += row[k]

    llm = None
    if is_staff(user):
        row = (await db.execute(select(
            func.count(LLMCall.id), func.avg(LLMCall.latency_ms),
            func.sum(case((LLMCall.fallback_used, 1), else_=0)),
            func.sum(LLMCall.tokens),
        ))).one()
        count, avg_latency, fallbacks, tokens = row
        llm = {"calls": count or 0, "avg_latency_ms": round(avg_latency or 0),
               "fallback_rate": round((fallbacks or 0) / count, 3) if count else 0,
               "tokens": tokens or 0}

    return {
        "pieces": len(pieces),
        "by_status": dict(by_status),
        "by_channel": dict(by_channel),
        "approval_rate": round(decisions["approved"] / total_decisions, 3) if total_decisions else None,
        "decisions": dict(decisions),
        "avg_hours_to_approval": round(sum(waits) / len(waits), 2) if waits else None,
        "engagement": {
            "total_impressions": sum(r["impressions"] for r in published),
            "total_clicks": sum(r["clicks"] for r in published),
            "by_channel": engagement_by_channel,
            "top_posts": sorted(published, key=lambda r: -r["impressions"])[:5],
            "note": "Mock metrics — real platform analytics need publisher OAuth.",
        },
        "llm": llm,
    }


@router.get("/jobs/{job_id}")
async def job_status(job_id: str, user: User = Depends(get_current_user)):
    job = jobs.get(job_id)
    if job is None or (job.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Job not found")
    return job.public()
