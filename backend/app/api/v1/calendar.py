from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app import store
from app.api.v1.router import require_member, require_roles
from app.mock import calendar as mock

router = APIRouter(prefix="/api/v1/calendar")


class ScheduleIn(BaseModel):
    post_id: str
    date: date
    hour: int = Field(default=10, ge=0, le=23)


def _month_key(iso: str) -> str:
    return iso[:7]


@router.get("")
def month(month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"), _: dict = Depends(require_member)):
    """Posts and events for a month (YYYY-MM, default current month)."""
    key = month or date.today().isoformat()[:7]
    return {
        "month": key,
        "posts": [p for p in mock.POSTS if p["scheduled_at"] and _month_key(p["scheduled_at"]) == key],
        "events": [e for e in mock.EVENTS if _month_key(e["date"]) == key],
    }


@router.get("/upcoming")
def upcoming(limit: int = Query(default=6, ge=1, le=50), _: dict = Depends(require_member)):
    now = datetime.now(timezone.utc).isoformat()
    future = sorted((p for p in mock.POSTS if p["scheduled_at"] and p["scheduled_at"] >= now),
                    key=lambda p: p["scheduled_at"])
    return future[:limit]


@router.get("/unscheduled")
def unscheduled(_: dict = Depends(require_member)):
    return [p for p in mock.POSTS if p["status"] == "approved" and not p["scheduled_at"]]


@router.post("/schedule")
def schedule(body: ScheduleIn, user: dict = Depends(require_roles("creator", "manager"))):
    post = next((p for p in mock.POSTS if p["id"] == body.post_id), None)
    if not post:
        raise HTTPException(404, "Post not found")
    campaign = next((c for c in store.CAMPAIGNS if c["id"] == post["campaign_id"]), None)
    if user["role"] == "creator" and (campaign is None or campaign["owner_id"] != user["id"]):
        raise HTTPException(403, "Creators can only schedule posts from their own campaigns")
    if post["status"] != "approved" or post["scheduled_at"]:
        raise HTTPException(409, "Only approved, unscheduled posts can be scheduled")
    when = datetime.combine(body.date, time(body.hour), tzinfo=timezone.utc)
    if when <= datetime.now(timezone.utc):
        raise HTTPException(422, "Pick a time in the future")
    post["scheduled_at"] = when.isoformat()
    post["status"] = "scheduled"
    return post
