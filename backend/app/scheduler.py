from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .models.base import utcnow

scheduler = AsyncIOScheduler()
_job_added = False


async def poll_and_publish() -> None:
    from sqlalchemy import select

    from .db import SessionLocal
    from .models.content import ContentPiece, ContentVersion, PublishAttempt
    from .services.publishers.mock import MockPublisher
    from .services.workflow import transition

    publisher = MockPublisher()
    async with SessionLocal() as db:
        now = utcnow()
        result = await db.execute(
            select(ContentPiece).where(
                ContentPiece.status == "scheduled",
                ContentPiece.scheduled_at.is_not(None),
                ContentPiece.scheduled_at <= now,
            )
        )
        due = result.scalars().all()
        for piece in due:
            body = ""
            if piece.current_version_id:
                version = await db.get(
                    ContentVersion, piece.current_version_id
                )
                if version:
                    body = version.body
            try:
                success, response = await publisher.publish(piece.id, body)
            except Exception as exc:
                success, response = False, str(exc)
            db.add(
                PublishAttempt(
                    piece_id=piece.id,
                    publisher=publisher.name,
                    success=success,
                    response=response,
                )
            )
            await db.commit()
            try:
                await transition(
                    db,
                    piece,
                    "published" if success else "failed",
                    actor_id=None,
                    comment=response,
                )
            except Exception:
                await db.rollback()


def start_scheduler() -> None:
    global _job_added
    if not _job_added:
        scheduler.add_job(
            poll_and_publish, "interval", seconds=30, id="publish-due"
        )
        _job_added = True
    if not scheduler.running:
        scheduler.start()


def shutdown_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
