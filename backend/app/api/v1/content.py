from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user, get_db
from ...models.content import (
    AuditLog,
    ContentPiece,
    ContentVersion,
    ReviewComment,
)
from ...models.user import User
from ...schemas.content import (
    AuditOut,
    CommentOut,
    PieceDetail,
    PieceOut,
    RegenerateIn,
    SelectIn,
    VersionOut,
)
from ...services.generation import regenerate_piece, select_option
from ...services.llm.router import llm_router
from ...services.workflow import IllegalTransition

router = APIRouter(prefix="/content", tags=["content"])


async def _get_piece_or_404(db: AsyncSession, piece_id: str) -> ContentPiece:
    piece = await db.get(ContentPiece, piece_id)
    if piece is None:
        raise HTTPException(status_code=404, detail="Content piece not found")
    return piece


@router.get("", response_model=list[PieceOut])
async def list_content(
    campaign_id: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(ContentPiece).order_by(ContentPiece.created_at.desc())
    if campaign_id:
        stmt = stmt.where(ContentPiece.campaign_id == campaign_id)
    if status:
        stmt = stmt.where(ContentPiece.status == status)
    if channel:
        stmt = stmt.where(ContentPiece.channel == channel)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/{piece_id}", response_model=PieceDetail)
async def get_content(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await _get_piece_or_404(db, piece_id)
    versions = (
        (
            await db.execute(
                select(ContentVersion)
                .where(ContentVersion.piece_id == piece.id)
                .order_by(ContentVersion.version_number)
            )
        )
        .scalars()
        .all()
    )
    comments = (
        (
            await db.execute(
                select(ReviewComment)
                .where(ReviewComment.piece_id == piece.id)
                .order_by(ReviewComment.created_at)
            )
        )
        .scalars()
        .all()
    )
    audit = (
        (
            await db.execute(
                select(AuditLog)
                .where(AuditLog.piece_id == piece.id)
                .order_by(AuditLog.created_at)
            )
        )
        .scalars()
        .all()
    )
    detail = PieceOut.model_validate(piece).model_dump()
    detail["versions"] = [VersionOut.model_validate(v) for v in versions]
    detail["comments"] = [CommentOut.model_validate(c) for c in comments]
    detail["audit"] = [AuditOut.model_validate(a) for a in audit]
    return detail


@router.post("/{piece_id}/regenerate", response_model=PieceDetail)
async def regenerate(
    piece_id: str,
    payload: RegenerateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await _get_piece_or_404(db, piece_id)
    try:
        await regenerate_piece(
            db, piece, user.id, llm_router, feedback=payload.feedback
        )
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return await get_content(piece_id, db, user)


@router.post("/{piece_id}/select", response_model=PieceDetail)
async def select_piece_option(
    piece_id: str,
    payload: SelectIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await _get_piece_or_404(db, piece_id)
    visual = payload.visual.model_dump(exclude_none=True) if payload.visual else None
    try:
        await select_option(db, piece, payload.index, visual)
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return await get_content(piece_id, db, user)
