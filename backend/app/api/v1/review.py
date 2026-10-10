from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.access import assert_can_rule, piece_for
from ...core.deps import get_current_user, get_db, require_role
from ...models.content import ContentPiece, ReviewComment
from ...models.user import User
from ...schemas.content import CommentOut, PieceOut
from ...schemas.review import CommentIn, RequestChangesIn
from ...services.workflow import IllegalTransition, transition

router = APIRouter(prefix="/review", tags=["review"])




async def _do_transition(
    db: AsyncSession,
    piece: ContentPiece,
    to_status: str,
    user: User,
    comment: str | None = None,
) -> PieceOut:
    try:
        piece = await transition(
            db, piece, to_status, actor_id=user.id, comment=comment
        )
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return PieceOut.model_validate(piece)


@router.post("/{piece_id}/submit", response_model=PieceOut)
async def submit(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user, write=True)
    return await _do_transition(db, piece, "in_review", user)


@router.post("/{piece_id}/approve", response_model=PieceOut)
async def approve(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("reviewer", "admin")),
):
    piece = await piece_for(db, piece_id, user)
    await assert_can_rule(db, piece, user)
    return await _do_transition(db, piece, "approved", user)


@router.post("/{piece_id}/reject", response_model=PieceOut)
async def reject(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("reviewer", "admin")),
):
    piece = await piece_for(db, piece_id, user)
    await assert_can_rule(db, piece, user)
    return await _do_transition(db, piece, "rejected", user)


@router.post("/{piece_id}/request-changes", response_model=PieceOut)
async def request_changes(
    piece_id: str,
    payload: RequestChangesIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("reviewer", "admin")),
):
    piece = await piece_for(db, piece_id, user)
    await assert_can_rule(db, piece, user)
    db.add(
        ReviewComment(
            piece_id=piece.id, author_id=user.id, body=payload.comment
        )
    )
    await db.commit()
    return await _do_transition(
        db, piece, "changes_requested", user, comment=payload.comment
    )


@router.post("/{piece_id}/comments", response_model=CommentOut, status_code=201)
async def add_comment(
    piece_id: str,
    payload: CommentIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await piece_for(db, piece_id, user)
    comment = ReviewComment(
        piece_id=piece_id, author_id=user.id, body=payload.body
    )
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    return comment


@router.get("/{piece_id}/comments", response_model=list[CommentOut])
async def list_comments(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await piece_for(db, piece_id, user)
    result = await db.execute(
        select(ReviewComment)
        .where(ReviewComment.piece_id == piece_id)
        .order_by(ReviewComment.created_at)
    )
    return list(result.scalars().all())
