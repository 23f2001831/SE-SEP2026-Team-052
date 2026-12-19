"""Response bodies for campaigns and their posts."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.ids import DatabaseId
from app.models import CHANNELS, Campaign, ContentPiece
from app.schemas.copilot import ChatMessageOut
from app.schemas.review import PostOut
from app.schemas.text import AT_LEAST_3_AFTER_TRIM, NOT_BLANK, documented


class HelperOut(BaseModel):
    id: int
    email: str
    role: Literal["creator", "approver"]


class CampaignSummaryOut(BaseModel):
    id: int
    workspace_id: int
    owner_id: int | None = Field(description="The main Creator, who drafts the campaign's posts")
    owner_email: str
    approver_id: int | None = Field(description="The main Approver; none on older campaigns, whose posts go to "
                                                "the Managers")
    approver_email: str
    helpers: list[HelperOut] = Field(description="Helping Creators and Approvers, added by a Manager")
    assigned: bool = Field(description="Whether you can open and work on it: you're a Manager, or one of its "
                                       "Creators or Approvers. Others see it in the list but can't open it.")
    brand_kit_id: int | None
    title: str
    brief: str
    objectives: str
    audience: str
    offer: str
    cta: str
    notes: str = Field(description="The Manager's notes for the Creator")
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


def campaign_summary(campaign: Campaign, assigned: bool) -> CampaignSummaryOut:
    return CampaignSummaryOut(
        id=campaign.id,
        workspace_id=campaign.workspace_id,
        owner_id=campaign.owner_id,
        owner_email=campaign.owner.email if campaign.owner else "",
        approver_id=campaign.approver_id,
        approver_email=campaign.approver.email if campaign.approver else "",
        helpers=[HelperOut(id=h.user_id, email=h.user.email, role=h.role) for h in campaign.helpers],
        assigned=assigned,
        brand_kit_id=campaign.brand_kit_id,
        title=campaign.title,
        brief=campaign.brief,
        objectives=campaign.objectives,
        audience=campaign.audience,
        offer=campaign.offer,
        cta=campaign.cta,
        notes=campaign.notes,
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


# ---------- creating, editing and reading one campaign (US1) ----------

Channel = Literal[CHANNELS]  # type: ignore[valid-type]

# What generation needs from a brief (M1, US1): goal, audience, offer, call to action and platforms.
REQUIRED_FOR_GENERATION = {
    "brief": "the goal: what the campaign is about",
    "audience": "who it's for",
    "offer": "the offer or main message",
    "cta": "the call to action",
    "channels": "at least one channel",
}


class CampaignFields(BaseModel):
    """Every editable campaign field. All optional, so the same model serves create and update."""

    title: str | None = Field(default=None, min_length=3, max_length=120,
                              json_schema_extra=documented(AT_LEAST_3_AFTER_TRIM))
    brief: str | None = Field(default=None, max_length=4000, description="The goal: what the campaign is about",
                              json_schema_extra=documented(NOT_BLANK))
    objectives: str | None = Field(default=None, max_length=2000)
    audience: str | None = Field(default=None, max_length=1000)
    offer: str | None = Field(default=None, max_length=1000, description="The offer or main message")
    cta: str | None = Field(default=None, max_length=200, description="The call to action")
    notes: str | None = Field(default=None, max_length=2000,
                              description="The Manager's notes for the Creator (Managers only)")
    creator_id: DatabaseId | None = Field(
        default=None,
        description="The main Creator, who drafts the posts: a Creator or Manager in the workspace (Managers only)",
    )
    approver_id: DatabaseId | None = Field(
        default=None,
        description="The main Approver, who reviews the posts: an Approver or Manager in the workspace (Managers "
                    "only; required on a new campaign)",
    )
    helper_creator_ids: list[DatabaseId] | None = Field(
        default=None, max_length=10,
        description="Helping Creators who can also work on the posts; replaces the list (Managers only)",
    )
    helper_approver_ids: list[DatabaseId] | None = Field(
        default=None, max_length=10,
        description="Helping Approvers who can also review the posts; replaces the list (Managers only)",
    )
    channels: list[Channel] = Field(default_factory=list, min_length=1, max_length=4)
    brand_kit_id: DatabaseId | None = None
    logo_id: DatabaseId | None = Field(default=None, description="Which of the brand kit's logos to use")

    @field_validator("title", "brief", "objectives", "audience", "offer", "cta", "notes")
    @classmethod
    def strip(cls, value: str | None) -> str | None:
        return value.strip() if isinstance(value, str) else value

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is not None and len(value) < 3:
            raise ValueError("Give the campaign a title of at least 3 characters")
        return value

    @field_validator("brief")
    @classmethod
    def brief_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value:
            raise ValueError("Write a brief")
        return value

    @field_validator("channels")
    @classmethod
    def unique_channels(cls, value: list[str]) -> list[str]:
        # Not null and at least one channel are already enforced by the field itself.
        return list(dict.fromkeys(value))


class CampaignIn(CampaignFields):
    title: str = Field(min_length=3, max_length=120, json_schema_extra=documented(AT_LEAST_3_AFTER_TRIM))
    approver_id: DatabaseId = Field(description="The main Approver, who reviews the posts: an Approver or Manager "
                                                "in the workspace")
    brief: str = Field(min_length=1, max_length=4000, description="The goal: what the campaign is about",
                       json_schema_extra=documented(NOT_BLANK))
    channels: list[Channel] = Field(min_length=1, max_length=4)
    constraints: list[str] = Field(default_factory=list, max_length=10,
                                   description="Lines every draft must keep; they start as the campaign's pinned "
                                               "context, which the Creator can add to in the copilot")

    @field_validator("constraints")
    @classmethod
    def clean_constraints(cls, value: list[str]) -> list[str]:
        lines = [" ".join(line.split()) for line in value]
        lines = [line for line in lines if line]
        if any(len(line) < 3 or len(line) > 300 for line in lines):
            raise ValueError("Each constraint needs 3 to 300 characters")
        return list(dict.fromkeys(lines))


class BriefCheckOut(BaseModel):
    ready: bool = Field(description="True when nothing required for generation is missing")
    missing: list[str] = Field(description="Required fields that are empty, by name")
    messages: list[str] = Field(description="What to add, one sentence per gap or warning")


class BrandFontFile(BaseModel):
    family: str
    url: str = Field(description="Where to download it (needs the sign-in header)")


class BrandLogoRef(BaseModel):
    id: int
    label: str


class BrandKitRef(BaseModel):
    """The brand kit's guidelines, as the studio shows them next to the drafts."""

    id: int
    name: str
    tone: str = ""
    cta_style: str = ""
    hashtags: list[str] = []
    banned_words: list[str] = []
    palette: list[str] = []
    fonts: list[str] = []  # the brand's font names, offered first in the image editor
    heading_font: str = ""  # the font new headlines start in
    body_font: str = ""  # the font new lines of text and buttons start in
    font_files: list[BrandFontFile] = []  # the brand's own font files, loaded by the studio before drawing
    logos: list[BrandLogoRef] = []  # so the brief can pick which one the campaign uses


class CampaignOut(CampaignSummaryOut):
    logo_id: int | None
    brand_kit: BrandKitRef | None
    core_message: dict | None
    pinned: list[str]
    can_edit: bool = Field(description="Whether the caller may edit this campaign")
    brief_check: BriefCheckOut
    chat: list[ChatMessageOut] = Field(description="The copilot conversation, oldest first")
    pieces: list[PostOut] = Field(description="Every post in full: text, options, versions, comments and flags")
    ai_notice: str | None = Field(default=None, description="Set when this request's text came from the offline "
                                                            "writer instead of an AI model, and why")
