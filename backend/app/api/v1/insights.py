"""Insights: how much the workspace made, how review is going, and what was published.

Every figure comes from the database: posts made in the range by status and
channel, the share of decisions that approved, how long approval took, and the
posts the scheduler published (from their publish attempts). Reach (impressions
and clicks) needs a connected social network account, so it isn't reported.
Managers and Approvers see the whole workspace; Creators see their own campaigns.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.v1.review import ACTION_OF_VERB, POSITIVE_VERBS, SIGNED_OFF
from app.core.deps import DB, Member
from app.core.errors import errors
from app.models import AuditLog, Campaign, ContentPiece, PublishAttempt, utcnow
from app.schemas.campaigns import preview
from app.services import generation

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])
DAYS = {"7d": 7, "30d": 30}


class Kpis(BaseModel):
    posts: int = Field(description="Posts created in the range")
    approval_rate: float = Field(description="Share of review decisions in the range that approved or signed off (0 to 1)")
    first_pass_rate: float = Field(description="Share of decided posts approved on their first review")
    avg_hours_to_approval: float = Field(description="Average hours from sending for review to the Manager's sign-off")
    regeneration_rate: float = Field(description="Share of posts regenerated at least once")
    published: int = Field(description="Posts the scheduler published in the range")


class CountRow(BaseModel):
    key: str
    count: int


class PublishedPost(BaseModel):
    piece_id: int
    campaign_id: int
    channel: str
    title: str
    published_at: datetime


class InsightsOut(BaseModel):
    range: Literal["7d", "30d"]
    scope: Literal["own", "workspace"]
    kpis: Kpis
    by_status: list[CountRow]
    by_channel: list[CountRow]
    published_daily: list[int] = Field(description="Posts published per day in the range, oldest first")
    recently_published: list[PublishedPost] = Field(description="The latest published posts, newest first")


@router.get(
    "/overview", response_model=InsightsOut, responses=errors(401, 403),
    openapi_extra={"x-user-stories": [], "x-supporting": True},
    summary="Output, review speed and publishing for the last 7 or 30 days",
)
def overview(actor: Member, db: DB, range_: Literal["7d", "30d"] = Query(default="7d", alias="range")):
    now = utcnow()
    since = now - timedelta(days=DAYS[range_])
    own = actor.role == "creator"
    query = select(ContentPiece).join(Campaign).where(Campaign.workspace_id == actor.workspace_id)
    if own:
        query = query.where(Campaign.owner_id == actor.id)
    pieces = list(db.scalars(query.options(selectinload(ContentPiece.versions))))
    recent = [p for p in pieces if p.created_at >= since]
    ids = [p.id for p in pieces]
    decisions = list(db.scalars(
        select(AuditLog).where(AuditLog.piece_id.in_(ids), AuditLog.verb.in_(list(ACTION_OF_VERB)))
        .order_by(AuditLog.created_at, AuditLog.id)
    )) if ids else []
    in_range = [d for d in decisions if d.created_at >= since]
    approvals = [d for d in in_range if d.verb in POSITIVE_VERBS]
    by_id = {p.id: p for p in pieces}
    hours = [max(0.0, (d.created_at - by_id[d.piece_id].submitted_at).total_seconds() / 3600)
             for d in in_range if d.verb == SIGNED_OFF and by_id[d.piece_id].submitted_at]
    first: dict[int, str] = {}
    for d in decisions:
        first.setdefault(d.piece_id, d.verb)
    regenerated = [p for p in pieces if generation.was_regenerated([v.note for v in p.versions])]

    def published(columns):
        return (select(*columns).join(ContentPiece, PublishAttempt.piece_id == ContentPiece.id).join(Campaign)
                .where(Campaign.workspace_id == actor.workspace_id, PublishAttempt.success.is_(True),
                       *([Campaign.owner_id == actor.id] if own else [])))

    days = DAYS[range_]
    daily = [0] * days
    for at in db.scalars(published([PublishAttempt.attempted_at]).where(PublishAttempt.attempted_at >= since)):
        age = (now.date() - at.date()).days
        if 0 <= age < days:
            daily[days - 1 - age] += 1
    latest = db.execute(
        published([PublishAttempt.attempted_at, ContentPiece])
        .order_by(PublishAttempt.attempted_at.desc(), PublishAttempt.id.desc()).limit(5)
        .options(selectinload(ContentPiece.current_version))
    ).all()

    def counts(values) -> list[CountRow]:
        return [CountRow(key=k, count=n) for k, n in Counter(values).most_common()]

    return InsightsOut(
        range=range_, scope="own" if own else "workspace",
        kpis=Kpis(
            posts=len(recent),
            approval_rate=round(len(approvals) / len(in_range), 3) if in_range else 0,
            first_pass_rate=round(sum(v in POSITIVE_VERBS for v in first.values()) / len(first), 3) if first else 0,
            avg_hours_to_approval=round(sum(hours) / len(hours), 1) if hours else 0,
            regeneration_rate=round(len(regenerated) / len(pieces), 3) if pieces else 0,
            published=sum(daily),
        ),
        by_status=counts(p.status for p in recent),
        by_channel=counts(p.channel for p in recent),
        published_daily=daily,
        recently_published=[
            PublishedPost(piece_id=p.id, campaign_id=p.campaign_id, channel=p.channel, published_at=at,
                          title=preview(p.current_version.body if p.current_version else ""))
            for at, p in latest
        ],
    )
