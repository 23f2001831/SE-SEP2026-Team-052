from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.v1.router import current_user
from app.mock import calendar as mock

router = APIRouter(prefix="/api/v1/calendar")


class ScheduleIn(BaseModel):
    post_id: str
    date: date
    hour: int = 10


def _month_key(iso: str) -> str:
    return iso[:7]


@router.get("")
def month(month: str | None = None, _: dict = Depends(current_user)):
    """Posts and events for a month (YYYY-MM, default current month)."""
    key = month or date.today().isoformat()[:7]
    return {
        "month": key,
        "posts": [p for p in mock.POSTS if p["scheduled_at"] and _month_key(p["scheduled_at"]) == key],
        "events": [e for e in mock.EVENTS if _month_key(e["date"]) == key],
    }


@router.get("/upcoming")
def upcoming(limit: int = 6, _: dict = Depends(current_user)):
    now = datetime.now(timezone.utc).isoformat()
    future = sorted((p for p in mock.POSTS if p["scheduled_at"] and p["scheduled_at"] >= now),
                    key=lambda p: p["scheduled_at"])
    return future[:limit]


@router.get("/unscheduled")
def unscheduled(_: dict = Depends(current_user)):
    return [p for p in mock.POSTS if p["status"] == "approved" and not p["scheduled_at"]]


@router.post("/schedule")
def schedule(body: ScheduleIn, _: dict = Depends(current_user)):
    post = next((p for p in mock.POSTS if p["id"] == body.post_id), None)
    if not post:
        raise HTTPException(404, "Post not found")
    if post["status"] != "approved" or post["scheduled_at"]:
        raise HTTPException(409, "Only approved, unscheduled posts can be scheduled")
    if not 0 <= body.hour <= 23:
        raise HTTPException(422, "Hour must be 0-23")
    post["scheduled_at"] = datetime.combine(body.date, time(body.hour), tzinfo=timezone.utc).isoformat()
    post["status"] = "scheduled"
    return post
