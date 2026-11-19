"""Response bodies for campaigns and their posts."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models import Campaign, ContentPiece


class CampaignSummaryOut(BaseModel):
    id: int
    workspace_id: int
    owner_id: int | None
    owner_email: str
    brand_kit_id: int | None
    title: str
    brief: str
    objectives: str
    audience: str
    offer: str
    cta: str
    channels: list[str]
    created_at: datetime
    updated_at: datetime


class PieceSummaryOut(BaseModel):
    id: int
    campaign_id: int
    channel: str
    status: str
    body_preview: str = Field(description="The first line of the current version, shortened")
    scheduled_at: datetime | None
    created_at: datetime


def campaign_summary(campaign: Campaign) -> CampaignSummaryOut:
    return CampaignSummaryOut(
        id=campaign.id,
        workspace_id=campaign.workspace_id,
        owner_id=campaign.owner_id,
        owner_email=campaign.owner.email if campaign.owner else "",
        brand_kit_id=campaign.brand_kit_id,
        title=campaign.title,
        brief=campaign.brief,
        objectives=campaign.objectives,
        audience=campaign.audience,
        offer=campaign.offer,
        cta=campaign.cta,
        channels=list(campaign.channels),
        created_at=campaign.created_at,
        updated_at=campaign.updated_at,
    )


def preview(body: str, limit: int = 70) -> str:
    """The first line of a post, without a Markdown heading mark, cut at a word."""
    line = body.lstrip("# ").split("\n")[0].strip()
    if len(line) <= limit:
        return line
    cut = line.rfind(" ", 0, limit)
    return line[: cut if cut > 30 else limit].rstrip(",.;:!? ") + "…"


def piece_summary(piece: ContentPiece) -> PieceSummaryOut:
    body = piece.current_version.body if piece.current_version else ""
    return PieceSummaryOut(
        id=piece.id,
        campaign_id=piece.campaign_id,
        channel=piece.channel,
        status=piece.status,
        body_preview=preview(body),
        scheduled_at=piece.scheduled_at,
        created_at=piece.created_at,
    )
