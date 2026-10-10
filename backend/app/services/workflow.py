from sqlalchemy.ext.asyncio import AsyncSession

from ..models.content import AuditLog, ContentPiece

ALLOWED: dict[str, list[str]] = {
    "draft": ["in_review", "archived"],
    "in_review": ["approved", "rejected", "changes_requested"],
    "approved": ["scheduled"],
    "rejected": ["draft", "in_review", "regenerating"],
    "changes_requested": ["regenerating", "draft"],
    "regenerating": ["in_review"],
    "scheduled": ["published", "failed", "approved"],
    "published": [],
    "archived": [],
    "failed": ["scheduled"],
}


class IllegalTransition(ValueError):
    pass


async def log_audit(
    db: AsyncSession,
    *,
    piece_id: str | None,
    campaign_id: str | None,
    actor_id: str | None,
    from_status: str | None,
    to_status: str,
    comment: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        piece_id=piece_id,
        campaign_id=campaign_id,
        actor_id=actor_id,
        from_status=from_status,
        to_status=to_status,
        comment=comment,
    )
    db.add(entry)
    return entry


async def transition(
    db: AsyncSession,
    piece: ContentPiece,
    to_status: str,
    actor_id: str | None = None,
    comment: str | None = None,
) -> ContentPiece:
    allowed = ALLOWED.get(piece.status, [])
    if to_status not in allowed:
        raise IllegalTransition(
            f"Illegal transition from '{piece.status}' to '{to_status}'"
        )
    from_status = piece.status
    piece.status = to_status
    await log_audit(
        db,
        piece_id=piece.id,
        campaign_id=piece.campaign_id,
        actor_id=actor_id,
        from_status=from_status,
        to_status=to_status,
        comment=comment,
    )
    await db.commit()
    await db.refresh(piece)
    return piece
