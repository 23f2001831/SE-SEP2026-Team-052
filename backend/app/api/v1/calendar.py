from datetime import date, datetime, time, timezone

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.deps import Actor, Member, require_roles
from app.core.errors import errors
from app.mock import calendar as mock
from app.mock import is_demo_workspace

router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])
# Sample data for the demo workspace until scheduling moves onto the database in Sprint 2 (M4).
SAMPLE = {"x-user-stories": [], "x-sample-data": True}


class ScheduleIn(BaseModel):
    post_id: str
    date: date
    hour: int = Field(default=10, ge=0, le=23)


def _posts(actor: Actor) -> list[dict]:
    return mock.POSTS if is_demo_workspace(actor.workspace_id) else []


def _events(actor: Actor) -> list[dict]:
    return mock.EVENTS if is_demo_workspace(actor.workspace_id) else []


def _month_key(iso: str) -> str:
    return iso[:7]


@router.get("", responses=errors(401, 403), openapi_extra=SAMPLE, summary="Scheduled posts and events in a month")
def month(actor: Member, month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    """Posts and events for a month (YYYY-MM, default current month)."""
    key = month or date.today().isoformat()[:7]
    return {
        "month": key,
        "posts": [p for p in _posts(actor) if p["scheduled_at"] and _month_key(p["scheduled_at"]) == key],
        "events": [e for e in _events(actor) if _month_key(e["date"]) == key],
    }


@router.get("/upcoming", responses=errors(401, 403), openapi_extra=SAMPLE,
            summary="The next scheduled posts, soonest first")
def upcoming(actor: Member, limit: int = Query(default=6, ge=1, le=50)):
    now = datetime.now(timezone.utc).isoformat()
    future = sorted((p for p in _posts(actor) if p["scheduled_at"] and p["scheduled_at"] >= now),
                    key=lambda p: p["scheduled_at"])
    return future[:limit]


@router.get("/unscheduled", responses=errors(401, 403), openapi_extra=SAMPLE,
            summary="Approved posts that have no time yet")
def unscheduled(actor: Member):
    return [p for p in _posts(actor) if p["status"] == "approved" and not p["scheduled_at"]]


@router.post("/schedule", responses=errors(401, 403, 404, 409), openapi_extra=SAMPLE,
             summary="Schedule an approved post (its Creator or a Manager)")
def schedule(body: ScheduleIn, actor: Actor = require_roles("creator", "manager")):
    post = next((p for p in _posts(actor) if p["id"] == body.post_id), None)
    if not post:
        raise HTTPException(404, "Post not found")
    if actor.role == "creator" and post["owner"] != actor.email:
        raise HTTPException(403, "Creators can only schedule posts from their own campaigns")
    if post["status"] != "approved" or post["scheduled_at"]:
        raise HTTPException(409, "Only approved, unscheduled posts can be scheduled")
    when = datetime.combine(body.date, time(body.hour), tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc):
        raise HTTPException(422, "Pick a time in the future")
    post["scheduled_at"] = when.isoformat()
    post["status"] = "scheduled"
    return post
