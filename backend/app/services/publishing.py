"""Publishing: when a scheduled post's time comes, the scheduler publishes it.

No social network account can be connected yet (LinkedIn, Instagram and Facebook each need an app review and
OAuth), so the publisher records the post as published in Vibe Studio and says so in the attempt's response.
Everything after that is real: the post's status, the publish attempt, the activity feed, the Creator's
notification, the calendar, Insights and the platform's health page.

The scheduler runs inside the API process every PUBLISH_INTERVAL_SECONDS (60 by default; 0 turns it off).
Each post is claimed with a conditional update, so two API processes never publish the same post twice.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.models import ContentPiece, PublishAttempt, utcnow
from app.schemas.campaigns import preview
from app.services import notify
from app.services.audit import record

log = logging.getLogger("uvicorn.error")

PUBLISHER = "vibe studio"
# Audit verbs recorded by the scheduler, which has no user; feeds name it "scheduler".
SCHEDULER_VERBS = ("published", "failed to publish")
RECORDED = "recorded as published in Vibe Studio; no social network account is connected"

# When the scheduler last looked for due posts in this process (the platform's health page shows it).
last_run: datetime | None = None


def _send(piece: ContentPiece) -> tuple[bool, str]:
    """Hand the post to its channel. Without a connected account there is nothing to call."""
    return True, RECORDED


def publish_due(db: Session, now: datetime | None = None, limit: int = 50) -> int:
    """Publish up to ``limit`` posts whose time has come, oldest first. Returns how many were handled."""
    global last_run
    now = now or utcnow()
    due = db.scalars(
        select(ContentPiece)
        .where(ContentPiece.status == "scheduled", ContentPiece.scheduled_at <= now)
        .order_by(ContentPiece.scheduled_at, ContentPiece.id).limit(limit)
        .options(selectinload(ContentPiece.campaign), selectinload(ContentPiece.current_version))
    ).all()
    handled = 0
    for piece in due:
        try:
            ok, response = _send(piece)
        except Exception as exc:  # a channel error fails this post, not the whole run
            ok, response = False, f"failed: {exc}"[:500]
        status = "published" if ok else "failed"
        claimed = db.execute(
            update(ContentPiece).where(ContentPiece.id == piece.id, ContentPiece.status == "scheduled")
            .values(status=status)
        ).rowcount
        if not claimed:  # another process published it first
            continue
        db.add(PublishAttempt(piece_id=piece.id, publisher=PUBLISHER, success=ok, response=response, attempted_at=now))
        body = piece.current_version.body if piece.current_version else ""
        record(db, None, "published" if ok else "failed to publish", workspace_id=piece.campaign.workspace_id,
               piece=piece, version=piece.current_version, target=preview(body), from_status="scheduled",
               to_status=status)
        text = f"Your {notify.post_name(piece)} was published" if ok else f"Your {notify.post_name(piece)} failed to publish"
        notify.send(db, [piece.campaign.owner_id], text, notify.post_link(piece))
        handled += 1
    db.commit()
    last_run = now
    return handled


async def run_scheduler(session_factory, interval: int) -> None:
    """Publish due posts every ``interval`` seconds until the API stops."""
    def tick() -> None:
        with session_factory() as db:
            count = publish_due(db)
        if count:
            log.info("Scheduler: handled %d due post(s)", count)

    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("Scheduler run failed; trying again next interval")
        await asyncio.sleep(interval)
