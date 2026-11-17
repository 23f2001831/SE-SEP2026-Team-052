"""Campaigns and their posts, read from the database (US1).

Creating and editing campaigns is added in the campaigns PR; this module
starts with the two lists every role's home page reads.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.deps import DB, Member
from app.core.errors import errors
from app.models import PIECE_STATUSES, Campaign, ContentPiece
from app.schemas.campaigns import CampaignSummaryOut, PieceSummaryOut, campaign_summary, piece_summary

router = APIRouter(prefix="/api/v1", tags=["campaigns"])

PieceStatus = Literal[PIECE_STATUSES]  # type: ignore[valid-type]


@router.get(
    "/campaigns", response_model=list[CampaignSummaryOut], responses=errors(401, 403),
    openapi_extra={"x-user-stories": ["US1"]},
    summary="Campaigns in your workspace, newest first",
)
def list_campaigns(actor: Member, db: DB):
    campaigns = db.scalars(
        select(Campaign).where(Campaign.workspace_id == actor.workspace_id).order_by(Campaign.created_at.desc())
    )
    return [campaign_summary(c) for c in campaigns]


@router.get(
    "/content", response_model=list[PieceSummaryOut], responses=errors(401, 403),
    openapi_extra={"x-user-stories": ["US1", "US8"]},
    summary="Posts in your workspace, optionally for one campaign or in one status",
)
def list_content(
    actor: Member,
    db: DB,
    campaign_id: int | None = Query(default=None, description="Only this campaign's posts"),
    status: PieceStatus | None = Query(default=None, description="Only posts in this status"),
):
    query = (
        select(ContentPiece).join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id).order_by(ContentPiece.id)
    )
    if campaign_id is not None:
        query = query.where(ContentPiece.campaign_id == campaign_id)
    if status is not None:
        query = query.where(ContentPiece.status == status)
    return [piece_summary(p) for p in db.scalars(query)]
