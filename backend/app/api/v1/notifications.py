"""The notification bell (US9): your latest notifications, and marking them read.

Notifications are written by app/services/notify.py when a post is sent for
review, decided or commented on. Each person sees only their own.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Response
from pydantic import BaseModel
from sqlalchemy import select, update

from app.core.deps import DB, CurrentUser
from app.core.errors import errors
from app.core.paging import BEFORE, DOCUMENTED, NEXT_CURSOR, limit_query, page
from app.models import Notification

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])
US9 = {"x-user-stories": ["US9"]}
LATEST = 20


class NotificationOut(BaseModel):
    id: int
    text: str
    link: str
    read: bool
    at: datetime


class ReadOut(BaseModel):
    marked: int


@router.get(
    "", response_model=list[NotificationOut], responses={**errors(401, 403, 422), **DOCUMENTED}, openapi_extra=US9,
    summary="Your notifications, newest first, a page at a time",
    description=f"{LATEST} at a time by default; while there are older ones, {NEXT_CURSOR} holds the cursor for "
                "`before`.",
)
def list_notifications(user: CurrentUser, db: DB, response: Response, limit: int = limit_query(LATEST),
                       before: str | None = BEFORE):
    rows = page(db, select(Notification).where(Notification.user_id == user.id), key=Notification.created_at,
                key_of=lambda r: r.created_at, id_col=Notification.id, limit=limit, before=before, response=response)
    return [NotificationOut(id=n.id, text=n.text, link=n.link, read=n.read, at=n.created_at) for n in rows]


@router.post(
    "/read", response_model=ReadOut, responses=errors(401, 403), openapi_extra=US9,
    summary="Mark all your notifications as read",
)
def mark_read(user: CurrentUser, db: DB):
    result = db.execute(
        update(Notification).where(Notification.user_id == user.id, Notification.read.is_(False)).values(read=True)
    )
    db.commit()
    return ReadOut(marked=result.rowcount)
