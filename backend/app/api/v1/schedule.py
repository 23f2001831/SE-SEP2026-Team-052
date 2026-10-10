from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.access import piece_for, scope_pieces
from ...core.deps import get_current_user, get_db
from ...models.content import ContentPiece
from ...models.user import User
from ...schemas.common import ScheduleIn
from ...schemas.content import PieceOut
from ...models.base import utcnow
from ...schemas.types import to_naive_utc
from ...services import workflow
from ...services.workflow import IllegalTransition

router = APIRouter(prefix="/schedule", tags=["schedule"])


@router.post("/{piece_id}", response_model=PieceOut)
async def schedule_piece(
    piece_id: str,
    payload: ScheduleIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user, write=True)
    when = to_naive_utc(payload.scheduled_at)
    if when <= utcnow():
        raise HTTPException(status_code=400, detail="Pick a time in the future")
    label = when.isoformat(timespec="minutes") + "Z"
    if piece.status == "scheduled":
        # Reschedule in place: approval stays valid, the move is audited.
        piece.scheduled_at = when
        await workflow.log_audit(
            db, piece_id=piece.id, campaign_id=piece.campaign_id, actor_id=user.id,
            from_status="scheduled", to_status="scheduled", comment=f"rescheduled to {label}",
        )
        await db.commit()
        await db.refresh(piece)
        return PieceOut.model_validate(piece)
    if piece.status not in ("approved", "failed"):
        raise HTTPException(
            status_code=409,
            detail=f"Only approved pieces can be scheduled (status={piece.status})",
        )
    piece.scheduled_at = when
    try:
        piece = await workflow.transition(
            db, piece, "scheduled", actor_id=user.id, comment=f"scheduled for {label}"
        )
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return PieceOut.model_validate(piece)


@router.post("/{piece_id}/cancel", response_model=PieceOut)
async def cancel_schedule(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user, write=True)
    if piece.status != "scheduled":
        raise HTTPException(status_code=409, detail=f"Piece is not scheduled (status={piece.status})")
    piece.scheduled_at = None
    piece = await workflow.transition(db, piece, "approved", actor_id=user.id, comment="unscheduled")
    return PieceOut.model_validate(piece)


@router.get("", response_model=list[PieceOut])
async def list_scheduled(
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None, alias="to"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = scope_pieces(
        select(ContentPiece)
        .where(ContentPiece.scheduled_at.is_not(None))
        .order_by(ContentPiece.scheduled_at),
        user,
    )
    if from_ is not None:
        stmt = stmt.where(ContentPiece.scheduled_at >= from_)
    if to is not None:
        stmt = stmt.where(ContentPiece.scheduled_at <= to)
    result = await db.execute(stmt)
    return list(result.scalars().all())
