from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.access import piece_for, scope_pieces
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
    TweakIn,
    VersionOut,
)
from fastapi import Response

from ...services.generation import regenerate_piece, select_option, tweak_piece
from ...services.visual_render import render_visual_png
from ...services.llm.router import llm_router
from ...services.workflow import IllegalTransition

router = APIRouter(prefix="/content", tags=["content"])




@router.get("", response_model=list[PieceOut])
async def list_content(
    campaign_id: str | None = None,
    status: str | None = None,
    channel: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = scope_pieces(select(ContentPiece).order_by(ContentPiece.created_at.desc()), user)
    if campaign_id:
        stmt = stmt.where(ContentPiece.campaign_id == campaign_id)
    if status:
        stmt = stmt.where(ContentPiece.status == status)
    else:
        stmt = stmt.where(ContentPiece.status != "archived")
    if channel:
        stmt = stmt.where(ContentPiece.channel == channel)
    pieces = list((await db.execute(stmt)).scalars().all())
    version_ids = [p.current_version_id for p in pieces if p.current_version_id]
    versions = {}
    if version_ids:
        rows = await db.execute(select(ContentVersion).where(ContentVersion.id.in_(version_ids)))
        versions = {v.id: v for v in rows.scalars().all()}
    out = []
    for p in pieces:
        item = PieceOut.model_validate(p)
        v = versions.get(p.current_version_id or "")
        if v is not None:
            item.body_preview = v.body[:280]
            item.flag_count = len((v.grounding or {}).get("flags") or [])
        out.append(item)
    return out


@router.get("/{piece_id}", response_model=PieceDetail)
async def get_content(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user)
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
    piece = await piece_for(db, piece_id, user, write=True)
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
    piece = await piece_for(db, piece_id, user, write=True)
    visual = payload.visual.model_dump(exclude_none=True) if payload.visual else None
    try:
        await select_option(db, piece, payload.index, visual, payload.body)
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return await get_content(piece_id, db, user)


@router.post("/{piece_id}/tweak", response_model=PieceDetail)
async def tweak(
    piece_id: str,
    payload: TweakIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user, write=True)
    try:
        await tweak_piece(db, piece, user.id, llm_router, payload.instruction)
    except IllegalTransition as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return await get_content(piece_id, db, user)


@router.get("/{piece_id}/visual.png")
async def visual_png(
    piece_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    piece = await piece_for(db, piece_id, user)
    version = await db.get(ContentVersion, piece.current_version_id) if piece.current_version_id else None
    visual = ((version.grounding or {}).get("visual") if version else None) or {}
    png = render_visual_png(piece.channel, visual.get("text") or "", int(visual.get("gradient") or 0))
    return Response(
        content=png,
        media_type="image/png",
        headers={"Content-Disposition": f'inline; filename="{piece.channel}-{piece.id[:8]}.png"'},
    )
