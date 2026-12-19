"""The content calendar: scheduled posts, timer scheduling, immediate publishing, publish attempts, and workspace dates.

Only approved, scheduled, or failed posts can be scheduled, moved, or published now, and only by a
Manager. Scheduling accepts either an exact timezone-aware timestamp or a timer offset in minutes
(e.g. 1 minute, 15 minutes, or custom) and can target the post's own channel or all connected
social integrations. Managers also add, change, and remove the dates the workspace plans around:
holidays, festivals, product drops, and team days. Every change is recorded in the audit log.

"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DB, Actor, Member, is_assigned, piece_in_workspace, require_roles
from app.core.errors import errors
from app.api.v1.integrations import Platform as IntegrationPlatform
from app.core.ids import DatabaseId, DatabasePathId, NotBool
from app.models import EVENT_KINDS, CalendarEvent, Campaign, ContentPiece, PublishAttempt, utcnow
from app.schemas.campaigns import preview
from app.schemas.text import NOT_BLANK, documented
from app.services import publishing
from app.services.audit import record

router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])
SUPPORTING = {"x-user-stories": ["US8"]}
ON_CALENDAR = ("scheduled", "published", "failed")
MOVABLE = ("approved", "scheduled", "failed")  # statuses a post can be scheduled from


class CalendarPostOut(BaseModel):
    id: int = Field(description="The post's id")
    piece_id: int
    campaign_id: int
    channel: str
    status: str
    title: str = Field(description="The first line of the current version")
    campaign_title: str = Field(description="The campaign the post belongs to")
    scheduled_at: datetime | None
    publish_targets: list[str] | None = None
    can_schedule: bool = Field(description="Whether you can schedule, move or unschedule this post now")
    assigned: bool = Field(default=True, description="Whether you're on its campaign and can open the post; the "
                                                     "calendar shows everyone's posts")


EventKind = Literal["holiday", "festival", "product_drop", "internal"]
Day = date  # a field called "date" would hide the type inside a model that gives it a default
assert set(EventKind.__args__) == set(EVENT_KINDS)


class EventOut(BaseModel):
    id: int
    date: Day
    title: str
    kind: EventKind


def _event_title(value: str | None) -> str | None:
    if value is not None:
        value = value.strip()
        if not value:
            raise ValueError("Give the date a name")
    return value


class EventIn(BaseModel):
    date: Day
    title: str = Field(min_length=1, max_length=120, json_schema_extra=documented(NOT_BLANK))
    kind: EventKind = "internal"

    _title = field_validator("title")(_event_title)


class EventPatch(BaseModel):
    """Send only what changes."""

    date: Day | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120, json_schema_extra=documented(NOT_BLANK))
    kind: EventKind | None = None

    _title = field_validator("title")(_event_title)


class MonthOut(BaseModel):
    month: str
    posts: list[CalendarPostOut]
    events: list[EventOut] = Field(description="The workspace's dates in the month")


class ScheduleIn(BaseModel):
    post_id: DatabaseId
    scheduled_at: datetime | None = Field(
        default=None, description="When to publish, with a timezone, e.g. 2026-12-01T10:00:00+05:30",
    )
    delay_minutes: Annotated[int | None, Field(ge=1, le=43_200), NotBool] = Field(
        default=None, description="Schedule this many minutes from now (e.g. 1, 15, or custom)",
    )
    all_socials: bool = Field(default=False, description="Publish to all connected social integrations")
    platforms: list[IntegrationPlatform] | None = Field(default=None, description="Explicit target platforms")

    @field_validator("scheduled_at")
    @classmethod
    def aware(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Give the time with a timezone, e.g. 2026-12-01T10:00:00Z")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def require_when(self) -> ScheduleIn:
        if self.scheduled_at is None and self.delay_minutes is None:
            raise ValueError("Provide either scheduled_at or delay_minutes")
        return self

class PublishNowIn(BaseModel):
    post_id: DatabaseId
    all_socials: bool = Field(default=False, description="Publish immediately to all connected social integrations")
    platforms: list[IntegrationPlatform] | None = Field(default=None, description="Explicit target platforms")


class AttemptOut(BaseModel):
    id: int
    platform: str
    publisher: str
    success: bool
    response: str
    attempted_at: datetime


class PublishNowOut(BaseModel):
    post: CalendarPostOut
    success: bool
    message: str
    published_urls: list[str]
    attempts: list[AttemptOut]


def _out(piece: ContentPiece, actor: Actor | None = None) -> CalendarPostOut:
    return CalendarPostOut(
        id=piece.id,
        piece_id=piece.id,
        campaign_id=piece.campaign_id,
        channel=piece.channel,
        status=piece.status,
        title=preview(piece.current_version.body if piece.current_version else ""),
        campaign_title=piece.campaign.title,
        scheduled_at=piece.scheduled_at,
        publish_targets=list(piece.publish_targets) if piece.publish_targets else None,
        can_schedule=bool(actor and actor.role == "manager" and piece.status in MOVABLE),
        assigned=actor is None or is_assigned(actor, piece.campaign),
    )


def _pieces(actor: Actor):
    # _out reads each post's campaign and current version: load them with the posts, not one query per post.
    return (select(ContentPiece).join(Campaign).where(Campaign.workspace_id == actor.workspace_id)
            .options(selectinload(ContentPiece.campaign).selectinload(Campaign.helpers),
                     selectinload(ContentPiece.current_version)))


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
    first = date(year, mon, 1)
    after = date(year + 1, 1, 1) if mon == 12 and year < 9999 else date(year, mon + 1, 1) if mon < 12 else None
    events = select(CalendarEvent).where(CalendarEvent.workspace_id == actor.workspace_id, CalendarEvent.date >= first)
    if after is not None:
        events = events.where(CalendarEvent.date < after)
    return MonthOut(
        month=key,
        posts=[_out(piece, actor) for piece in pieces],
        events=[EventOut.model_validate(e, from_attributes=True)
                for e in db.scalars(events.order_by(CalendarEvent.date, CalendarEvent.id))],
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
    return [_out(p, actor) for p in pieces]


@router.get(
    "/unscheduled", response_model=list[CalendarPostOut], responses=errors(401, 403), openapi_extra=SUPPORTING,
    summary="Approved posts that have no time yet",
)
def unscheduled(actor: Member, db: DB):
    pieces = db.scalars(
        _pieces(actor).where(ContentPiece.status == "approved", ContentPiece.scheduled_at.is_(None))
        .order_by(ContentPiece.id)
    )
    return [_out(p, actor) for p in pieces]


@router.post(
    "/schedule", response_model=CalendarPostOut, responses=errors(401, 403, 404, 409, 422), openapi_extra=SUPPORTING,
    summary="Schedule an approved post by exact time or timer delay, or move a scheduled one (Manager only)",
    description="Only Managers can schedule approved, scheduled, or failed posts, either at a future timestamp or "
                "after delay_minutes (e.g. 1 min, 15 min, custom). Targets the post's channel or all connected socials.",
)
def schedule(body: ScheduleIn, db: DB, actor: Actor = require_roles("manager")):
    piece = piece_in_workspace(db, actor, body.post_id)
    if piece.status not in MOVABLE:
        raise HTTPException(
            409,
            f"Only approved, scheduled or failed posts can be scheduled; this one is {piece.status.replace('_', ' ')}",
        )
    when = (utcnow() + timedelta(minutes=body.delay_minutes)) if body.delay_minutes is not None else body.scheduled_at
    assert when is not None
    if when <= utcnow():
        raise HTTPException(422, "Pick a time in the future")
    targets = publishing.resolve_targets(
        db, piece, all_socials=body.all_socials, platforms=list(body.platforms) if body.platforms else None
    )
    was = piece.status
    piece.scheduled_at, piece.status = when, "scheduled"
    piece.publish_targets = targets
    record(db, actor.user, "scheduled" if was == "approved" else "rescheduled", workspace_id=actor.workspace_id,
           piece=piece, version=piece.current_version,
           target=preview(piece.current_version.body if piece.current_version else ""), from_status=was,
           to_status="scheduled", comment=f"targets: {', '.join(targets)}")
    db.commit()
    db.refresh(piece)
    return _out(piece, actor)


@router.delete(
    "/schedule/{post_id}", response_model=CalendarPostOut, responses=errors(401, 403, 404, 409),
    openapi_extra=SUPPORTING,
    summary="Unschedule a scheduled post back to approved (Manager only)",
    description="The post goes back to approved, ready to schedule again. A post already published is 409.",
)
def unschedule(post_id: DatabasePathId, db: DB, actor: Actor = require_roles("manager")):
    piece = piece_in_workspace(db, actor, post_id)
    if piece.status != "scheduled":
        raise HTTPException(409, "Only a scheduled post can be taken off the calendar")
    piece.scheduled_at = None
    piece.publish_targets = None
    piece.status = "approved"
    record(db, actor.user, "unscheduled", workspace_id=actor.workspace_id, piece=piece, version=piece.current_version,
           target=preview(piece.current_version.body if piece.current_version else ""), from_status="scheduled",
           to_status="approved")
    db.commit()
    db.refresh(piece)
    return _out(piece, actor)


@router.post(
    "/publish-now", response_model=PublishNowOut, responses=errors(401, 403, 404, 409), openapi_extra=SUPPORTING,
    summary="Publish an approved, scheduled, or failed post immediately (Manager only)",
    description="Dispatches the post immediately to its platform or all connected social integrations (such as the "
                "Instagram clone), records PublishAttempts, and marks the post published or failed.",
)
def publish_now(body: PublishNowIn, db: DB, actor: Actor = require_roles("manager")):
    piece = piece_in_workspace(db, actor, body.post_id)
    if piece.status not in ("approved", "scheduled", "failed"):
        raise HTTPException(409, f"Only approved, scheduled, or failed posts can be published (status={piece.status})")
    targets = publishing.resolve_targets(
        db, piece, all_socials=body.all_socials, platforms=list(body.platforms) if body.platforms else None
    )
    results = publishing.publish_piece(db, piece, targets=targets, actor_user=actor.user)
    db.commit()
    db.refresh(piece)
    attempts = list(db.scalars(
        select(PublishAttempt).where(PublishAttempt.piece_id == piece.id).order_by(PublishAttempt.id.desc()).limit(10)
    ))
    ok = any(r.success for r in results)
    urls = [r.external_url for r in results if r.external_url]
    msg = "; ".join(r.message for r in results)
    return PublishNowOut(
        post=_out(piece, actor),
        success=ok,
        message=msg,
        published_urls=urls,
        attempts=[
            AttemptOut(
                id=a.id,
                platform=a.publisher.split(":", 1)[0],
                publisher=a.publisher,
                success=a.success,
                response=a.response,
                attempted_at=a.attempted_at,
            )
            for a in attempts
        ],
    )


@router.get(
    "/posts/{post_id}/attempts", response_model=list[AttemptOut], responses=errors(401, 403, 404),
    openapi_extra=SUPPORTING,
    summary="List recent publishing attempts for a post",
)
def list_attempts(post_id: DatabasePathId, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, post_id)
    attempts = list(db.scalars(
        select(PublishAttempt).where(PublishAttempt.piece_id == piece.id).order_by(PublishAttempt.id.desc()).limit(20)
    ))
    return [
        AttemptOut(
            id=a.id,
            platform=a.publisher.split(":", 1)[0],
            publisher=a.publisher,
            success=a.success,
            response=a.response,
            attempted_at=a.attempted_at,
        )
        for a in attempts
    ]


Manager = require_roles("manager")


def _event(db, actor: Actor, event_id: int) -> CalendarEvent:
    event = db.get(CalendarEvent, event_id)
    if event is None or event.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Date not found")
    return event


@router.post(
    "/events", status_code=201, response_model=EventOut, responses=errors(401, 403, 422), openapi_extra=SUPPORTING,
    summary="Add a date to plan around (Manager)",
)
def add_event(body: EventIn, db: DB, actor: Actor = Manager):
    event = CalendarEvent(workspace_id=actor.workspace_id, date=body.date, title=body.title, kind=body.kind,
                          created_by_id=actor.id)
    db.add(event)
    record(db, actor.user, "added date", workspace_id=actor.workspace_id, target=f"{body.title} ({body.date})")
    db.commit()
    return event


@router.patch(
    "/events/{event_id}", response_model=EventOut, responses=errors(401, 403, 404, 422), openapi_extra=SUPPORTING,
    summary="Rename, move or recategorise a date (Manager)",
)
def edit_event(event_id: DatabasePathId, body: EventPatch, db: DB, actor: Actor = Manager):
    event = _event(db, actor, event_id)
    for name, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(event, name, value)
    record(db, actor.user, "changed date", workspace_id=actor.workspace_id, target=f"{event.title} ({event.date})")
    db.commit()
    return event


@router.delete(
    "/events/{event_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404),
    openapi_extra=SUPPORTING, summary="Remove a date (Manager)",
)
def remove_event(event_id: DatabasePathId, db: DB, actor: Actor = Manager):
    event = _event(db, actor, event_id)
    record(db, actor.user, "removed date", workspace_id=actor.workspace_id, target=f"{event.title} ({event.date})")
    db.delete(event)
    db.commit()
    return Response(status_code=204)
