"""The content calendar: scheduled posts from the database, and scheduling approved ones.

Only approved posts can be scheduled, by the campaign's Creator or a Manager,
for a time in the future. Scheduling is recorded in the audit log. Publishing
itself (the scheduler and the channel APIs) arrives in M5.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.core.deps import DB, Actor, Member, can_edit_campaign, piece_in_workspace, require_roles
from app.core.errors import errors
from app.core.ids import DatabaseId
from app.mock import calendar as sample
from app.mock import is_demo_workspace
from app.models import Campaign, ContentPiece, utcnow
from app.schemas.campaigns import preview
from app.services.audit import record

router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])
SUPPORTING = {"x-user-stories": ["US8"]}
ON_CALENDAR = ("scheduled", "published", "failed")


class CalendarPostOut(BaseModel):
    id: int = Field(description="The post's id")
    piece_id: int
    campaign_id: int
    channel: str
    status: str
    title: str = Field(description="The first line of the current version")
    campaign_title: str = Field(description="The campaign the post belongs to")
    scheduled_at: datetime | None


class EventOut(BaseModel):
    id: str
    date: date
    title: str
    kind: str = Field(description="holiday, festival, product_drop or internal")


class MonthOut(BaseModel):
    month: str
    posts: list[CalendarPostOut]
    events: list[EventOut] = Field(description="Sample notable dates (demo workspace only)")


class ScheduleIn(BaseModel):
    post_id: DatabaseId
    scheduled_at: datetime = Field(description="When to publish, with a timezone, e.g. 2026-12-01T10:00:00+05:30")

    @field_validator("scheduled_at")
    @classmethod
    def aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Give the time with a timezone, e.g. 2026-12-01T10:00:00Z")
        return value.astimezone(timezone.utc)


def _out(piece: ContentPiece) -> CalendarPostOut:
    return CalendarPostOut(id=piece.id, piece_id=piece.id, campaign_id=piece.campaign_id, channel=piece.channel,
                           status=piece.status,
                           title=preview(piece.current_version.body if piece.current_version else ""),
                           campaign_title=piece.campaign.title,
                           scheduled_at=piece.scheduled_at)


def _pieces(actor: Actor):
    return select(ContentPiece).join(Campaign).where(Campaign.workspace_id == actor.workspace_id)


@router.get(
    "", response_model=MonthOut, responses=errors(401, 403), openapi_extra=SUPPORTING,
    summary="Scheduled and published posts in a month, with notable dates",
    description="month is YYYY-MM (default: this month). Posts from a day either side are included, so a "
                "calendar in any timezone can place them.",
)
def month(
    actor: Member,
    db: DB,
    month: str | None = Query(
        default=None, pattern=r"^(?:000[1-9]|00[1-9]\d|0[1-9]\d{2}|[1-9]\d{3})-(0[1-9]|1[0-2])$"
    ),
):
    key = month or utcnow().date().isoformat()[:7]
    year, mon = int(key[:4]), int(key[5:])  # the pattern rules out year 0000
    start = datetime(year, mon, 1, tzinfo=timezone.utc)

    # The day before 0001-01-01 is not representable.
    lower_bound = start if (year, mon) == (1, 1) else start - timedelta(days=1)
    query = _pieces(actor).where(
        ContentPiece.status.in_(ON_CALENDAR),
        ContentPiece.scheduled_at.is_not(None),
        ContentPiece.scheduled_at >= lower_bound,
    )

    # December 9999 has no representable exclusive upper bound.
    if (year, mon) != (9999, 12):
        next_month = datetime(year + (mon // 12), (mon % 12) + 1, 1, tzinfo=timezone.utc)
        query = query.where(ContentPiece.scheduled_at < next_month + timedelta(days=1))

    pieces = db.scalars(query.order_by(ContentPiece.scheduled_at))
    events = sample.events(utcnow().date()) if is_demo_workspace(actor.workspace_id) else []
    return MonthOut(
        month=key,
        posts=[_out(piece) for piece in pieces],
        events=[EventOut(**event) for event in events if event["date"].startswith(key)],
    )


@router.get(
    "/upcoming", response_model=list[CalendarPostOut], responses=errors(401, 403), openapi_extra=SUPPORTING,
    summary="The next scheduled posts, soonest first",
)
def upcoming(actor: Member, db: DB, limit: int = Query(default=6, ge=1, le=50)):
    pieces = db.scalars(
        _pieces(actor).where(ContentPiece.status == "scheduled", ContentPiece.scheduled_at >= utcnow())
        .order_by(ContentPiece.scheduled_at).limit(limit)
    )
    return [_out(p) for p in pieces]


@router.get(
    "/unscheduled", response_model=list[CalendarPostOut], responses=errors(401, 403), openapi_extra=SUPPORTING,
    summary="Approved posts that have no time yet",
)
def unscheduled(actor: Member, db: DB):
    pieces = db.scalars(
        _pieces(actor).where(ContentPiece.status == "approved", ContentPiece.scheduled_at.is_(None))
        .order_by(ContentPiece.id)
    )
    return [_out(p) for p in pieces]


@router.post(
    "/schedule", response_model=CalendarPostOut, responses=errors(401, 403, 404, 409, 422), openapi_extra=SUPPORTING,
    summary="Schedule an approved post (the campaign's Creator or a Manager)",
    description="Only approved posts without a time can be scheduled (409 otherwise), and only for the future "
                "(422).",
)
def schedule(body: ScheduleIn, db: DB, actor: Actor = require_roles("creator", "manager")):
    piece = piece_in_workspace(db, actor, body.post_id)
    if not can_edit_campaign(actor, piece.campaign):
        raise HTTPException(403, "Creators can only schedule posts from their own campaigns")
    if piece.status != "approved" or piece.scheduled_at is not None:
        raise HTTPException(409, "Only approved posts that aren't scheduled yet can be scheduled")
    if body.scheduled_at <= utcnow():
        raise HTTPException(422, "Pick a time in the future")
    piece.scheduled_at, piece.status = body.scheduled_at, "scheduled"
    record(db, actor.user, "scheduled", workspace_id=actor.workspace_id, piece=piece, version=piece.current_version,
           target=preview(piece.current_version.body if piece.current_version else ""), from_status="approved",
           to_status="scheduled")
    db.commit()
    db.refresh(piece)
    return _out(piece)
