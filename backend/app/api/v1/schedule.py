from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user, get_db
from ...models.content import ContentPiece
from ...models.user import User
from ...schemas.common import ScheduleIn
from ...schemas.content import PieceOut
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
    piece = await db.get(ContentPiece, piece_id)
    if piece is None:
        raise HTTPException(status_code=404, detail="Content piece not found")
    if piece.status != "approved":
        raise HTTPException(
            status_code=409,
            detail=f"Only approved pieces can be scheduled (status={piece.status})",
        )
    piece.scheduled_at = payload.scheduled_at
    try:
        piece = await workflow.transition(
            db,
            piece,
            "scheduled",
            actor_id=user.id,
            comment=f"scheduled for {payload.scheduled_at.isoformat()}",
        )
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return PieceOut.model_validate(piece)


@router.get("", response_model=list[PieceOut])
async def list_scheduled(
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None, alias="to"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(ContentPiece).where(
        ContentPiece.scheduled_at.is_not(None)
    ).order_by(ContentPiece.scheduled_at)
    if from_ is not None:
        stmt = stmt.where(ContentPiece.scheduled_at >= from_)
    if to is not None:
        stmt = stmt.where(ContentPiece.scheduled_at <= to)
    result = await db.execute(stmt)
    return list(result.scalars().all())
