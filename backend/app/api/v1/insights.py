"""Insights: how much the workspace made, how review is going, and (estimated) reach.

Output and review figures come from the database: posts made in the range by
status and channel, the share of decisions that approved, and how long
approval took. Reach (impressions and clicks) needs the publisher's numbers,
which arrive with publishing in M5; until then they are estimates computed
from the published posts, and the response says so with ``sample: true``.
Managers and Approvers see the whole workspace; Creators see their own campaigns.
"""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.v1.review import ACTION_OF_VERB, POSITIVE_VERBS, SIGNED_OFF
from app.core.deps import DB, Member
from app.core.errors import errors
from app.models import AuditLog, Campaign, ContentPiece, utcnow
from app.schemas.campaigns import preview

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])
DAYS = {"7d": 7, "30d": 30}


class Kpis(BaseModel):
    posts: int = Field(description="Posts created in the range")
    approval_rate: float = Field(description="Share of review decisions in the range that approved or signed off (0 to 1)")
    first_pass_rate: float = Field(description="Share of decided posts approved on their first review")
    avg_hours_to_approval: float = Field(description="Average hours from sending for review to the Manager's sign-off")
    regeneration_rate: float = Field(description="Share of posts regenerated at least once")
    impressions: int = Field(description="Estimated until publishing reports real numbers (M5)")
    clicks: int = Field(description="Estimated until publishing reports real numbers (M5)")


class CountRow(BaseModel):
    key: str
    count: int


class TopPost(BaseModel):
    piece_id: int
    campaign_id: int
    channel: str
    status: str
    title: str
    impressions: int
    clicks: int


class InsightsOut(BaseModel):
    range: Literal["7d", "30d"]
    sample: bool = Field(description="True while reach figures are estimates")
    scope: Literal["own", "workspace"]
    kpis: Kpis
    by_status: list[CountRow]
    by_channel: list[CountRow]
    impressions_daily: list[int] = Field(description="Estimated impressions per day, oldest first")
    top_posts: list[TopPost]


def _reach(piece: ContentPiece) -> tuple[int, int]:
    """A stable estimate per published post, so the same data always shows the same numbers."""
    impressions = 1800 + (piece.id * 7919) % 4200
    return impressions, round(impressions * (0.04 + (piece.id % 5) / 100))


@router.get(
    "/overview", response_model=InsightsOut, responses=errors(401, 403),
    openapi_extra={"x-user-stories": [], "x-supporting": True},
    summary="Output, review speed and estimated reach for the last 7 or 30 days",
)
def overview(actor: Member, db: DB, range_: Literal["7d", "30d"] = Query(default="7d", alias="range")):
    now = utcnow()
    since = now - timedelta(days=DAYS[range_])
    own = actor.role == "creator"
    query = select(ContentPiece).join(Campaign).where(Campaign.workspace_id == actor.workspace_id)
    if own:
        query = query.where(Campaign.owner_id == actor.id)
    pieces = list(db.scalars(query))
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
    regenerated = [p for p in pieces if any(v.note.startswith("regenerated") for v in p.versions)]

    published = [p for p in pieces if p.status == "published"]
    reach = {p.id: _reach(p) for p in published}
    total = sum(i for i, _ in reach.values())
    days = DAYS[range_]
    weights = [1 + i / days for i in range(days)]
    daily = [round(total * w / sum(weights)) for w in weights] if total else [0] * days
    top = sorted(published, key=lambda p: reach[p.id][0], reverse=True)[:4]

    def counts(values) -> list[CountRow]:
        return [CountRow(key=k, count=n) for k, n in Counter(values).most_common()]

    return InsightsOut(
        range=range_, sample=True, scope="own" if own else "workspace",
        kpis=Kpis(
            posts=len(recent),
            approval_rate=round(len(approvals) / len(in_range), 3) if in_range else 0,
            first_pass_rate=round(sum(v in POSITIVE_VERBS for v in first.values()) / len(first), 3) if first else 0,
            avg_hours_to_approval=round(sum(hours) / len(hours), 1) if hours else 0,
            regeneration_rate=round(len(regenerated) / len(pieces), 3) if pieces else 0,
            impressions=total, clicks=sum(c for _, c in reach.values()),
        ),
        by_status=counts(p.status for p in recent),
        by_channel=counts(p.channel for p in recent),
        impressions_daily=daily,
        top_posts=[TopPost(piece_id=p.id, campaign_id=p.campaign_id, channel=p.channel, status=p.status,
                           title=preview(p.current_version.body if p.current_version else ""),
                           impressions=reach[p.id][0], clicks=reach[p.id][1]) for p in top],
    )
