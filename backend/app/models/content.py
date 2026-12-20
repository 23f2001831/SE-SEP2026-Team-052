"""Campaigns and the content made from them: pieces, versions, comments, copilot chat."""

from __future__ import annotations

from datetime import date as Day
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, utcnow

if TYPE_CHECKING:
    from app.models.brand import BrandKit, BrandLogo
    from app.models.identity import User, Workspace

CHANNELS = ("blog", "linkedin", "instagram", "facebook", "bluesky")
PIECE_STATUSES = (
    "draft",
    "in_review",
    "awaiting_signoff",
    "changes_requested",
    "rejected",
    "approved",
    "scheduled",
    "published",
    "failed",
)
# Posts the Creator can still change: drafts and posts sent back. Later ones, and dropped ones, are locked.
EDITABLE_STATUSES = ("draft", "changes_requested")
# Who helps on a campaign besides its main Creator and Approver
HELPER_ROLES = ("creator", "approver")
# How a post image was made: by an AI model, as a gradient, or as a template with text (both in the browser)
IMAGE_KINDS = ("ai", "gradient", "template", "edited")  # edited: saved from the image editor, uploads included


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Campaign(CreatedAt, Base):
    """A campaign brief and the context kept with it."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    # The main Approver, who reviews its posts; none on older campaigns, whose posts go to the Managers
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    brand_kit_id: Mapped[int | None] = mapped_column(ForeignKey("brand_kits.id", ondelete="SET NULL"))
    logo_id: Mapped[int | None] = mapped_column(ForeignKey("brand_logos.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(120))
    brief: Mapped[str] = mapped_column(Text, default="")  # the goal: what the campaign is about
    objectives: Mapped[str] = mapped_column(Text, default="")
    audience: Mapped[str] = mapped_column(Text, default="")
    offer: Mapped[str] = mapped_column(Text, default="")
    cta: Mapped[str] = mapped_column(String(200), default="")
    # The Manager's notes for the Creator who drafts the campaign
    notes: Mapped[str] = mapped_column(Text, default="")
    channels: Mapped[list] = mapped_column(default=list)
    # {"headline": ..., "key_points": [...], "audience": ..., "cta": ...}; set by generation (M4)
    core_message: Mapped[dict | None]
    # Facts the creator pinned in the copilot, reused in every later generation (US12)
    pinned: Mapped[list] = mapped_column(default=list)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    workspace: Mapped[Workspace] = relationship()
    owner: Mapped[User | None] = relationship(foreign_keys=[owner_id])
    approver: Mapped[User | None] = relationship(foreign_keys=[approver_id])
    helpers: Mapped[list[CampaignHelper]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan", order_by="CampaignHelper.id"
    )
    brand_kit: Mapped[BrandKit | None] = relationship()
    logo: Mapped[BrandLogo | None] = relationship()
    pieces: Mapped[list[ContentPiece]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan", order_by="ContentPiece.id"
    )
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )


class CampaignHelper(CreatedAt, Base):
    """A helping hand on a campaign: an extra Creator who can work on it, or an extra Approver who can review it."""

    __tablename__ = "campaign_helpers"
    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id"),
        CheckConstraint(_in("role", HELPER_ROLES), name="ck_campaign_helpers_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))

    campaign: Mapped[Campaign] = relationship(back_populates="helpers")
    user: Mapped[User] = relationship()


class ChatMessage(CreatedAt, Base):
    """One turn of the campaign copilot conversation."""

    __tablename__ = "chat_messages"
    __table_args__ = (CheckConstraint("role IN ('user', 'assistant')", name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    campaign: Mapped[Campaign] = relationship(back_populates="messages")


class ContentPiece(CreatedAt, Base):
    """One channel's post for a campaign. Its text lives in immutable versions."""

    __tablename__ = "content_pieces"
    __table_args__ = (
        CheckConstraint(_in("channel", CHANNELS), name="channel"),
        CheckConstraint(_in("status", PIECE_STATUSES), name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("content_versions.id", ondelete="SET NULL", use_alter=True)
    )
    image_key: Mapped[str | None] = mapped_column(String(255), default=None)
    publish_targets: Mapped[list | None] = mapped_column(default=None)
    submitted_at: Mapped[datetime | None]
    scheduled_at: Mapped[datetime | None]

    campaign: Mapped[Campaign] = relationship(back_populates="pieces")
    versions: Mapped[list[ContentVersion]] = relationship(
        back_populates="piece",
        cascade="all, delete-orphan",
        order_by="ContentVersion.number",
        foreign_keys="ContentVersion.piece_id",
    )
    current_version: Mapped[ContentVersion | None] = relationship(foreign_keys=[current_version_id], post_update=True)
    # The image that goes out with the post; None for a text-only post
    current_image_id: Mapped[int | None] = mapped_column(
        ForeignKey("post_images.id", ondelete="SET NULL", use_alter=True)
    )
    images: Mapped[list[PostImage]] = relationship(
        back_populates="piece", cascade="all, delete-orphan", order_by="PostImage.number",
        foreign_keys="PostImage.piece_id",
    )
    current_image: Mapped[PostImage | None] = relationship(foreign_keys=[current_image_id], post_update=True)
    comments: Mapped[list[ReviewComment]] = relationship(
        back_populates="piece", cascade="all, delete-orphan", order_by="ReviewComment.id"
    )


class ContentVersion(CreatedAt, Base):
    """An immutable snapshot of a piece's text. Every change makes a new one."""

    __tablename__ = "content_versions"
    __table_args__ = (UniqueConstraint("piece_id", "number", name="uq_content_versions_piece_number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("content_pieces.id", ondelete="CASCADE"), index=True)
    number: Mapped[int]
    body: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(String(80), default="")  # "template", "written by AI", "edited", ... (see generation.py)
    core_message: Mapped[dict | None]
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    piece: Mapped[ContentPiece] = relationship(back_populates="versions", foreign_keys=[piece_id])
    created_by: Mapped[User | None] = relationship()


class PostImage(CreatedAt, Base):
    """One image made for a post. Every new image or change is a new row; the post points at the one it uses."""

    __tablename__ = "post_images"
    __table_args__ = (
        UniqueConstraint("piece_id", "number", name="uq_post_images_piece_number"),
        CheckConstraint(_in("kind", IMAGE_KINDS), name="kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("content_pieces.id", ondelete="CASCADE"), index=True)
    number: Mapped[int]  # 1, 2, 3, ... within the post
    kind: Mapped[str] = mapped_column(String(16))
    prompt: Mapped[str] = mapped_column(Text, default="")  # AI only: the whole prompt the model was given
    provider: Mapped[str] = mapped_column(String(32), default="")  # AI only: who made it
    model: Mapped[str] = mapped_column(String(120), default="")
    # Gradient and template only: the settings it was drawn with (colours, layout, text), so it can be redrawn
    spec: Mapped[dict | None]
    # AI only: the image critic's verdict and every round ({"rounds": [...], "kept_round": 1, "passed": ...});
    # None when no vision model could check it
    critique: Mapped[dict | None]
    content_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)  # file name inside UPLOAD_DIR/post-images
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    piece: Mapped[ContentPiece] = relationship(back_populates="images", foreign_keys=[piece_id])
    created_by: Mapped[User | None] = relationship()


class ReviewComment(CreatedAt, Base):
    """Feedback on a piece, attached to the version it was written about (US9)."""

    __tablename__ = "review_comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("content_pieces.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[int | None] = mapped_column(ForeignKey("content_versions.id", ondelete="SET NULL"))
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text)
    # A suggested edit: the whole new text the reviewer proposes, like a suggestion in a code review
    suggestion: Mapped[str | None] = mapped_column(Text, default=None)
    # The version number that applied the suggestion, once the author applies it
    applied_in: Mapped[int | None] = mapped_column(default=None)

    piece: Mapped[ContentPiece] = relationship(back_populates="comments")
    version: Mapped[ContentVersion | None] = relationship()
    author: Mapped[User | None] = relationship()


class AgentStep(CreatedAt, Base):
    """One step of the writer-critic loop for a post: a writer's draft or a critic's verdict on it.

    A run is one click of "Draft with AI"; it has up to three rounds, and each round has a writer step
    and a critic step. The studio shows the rounds, the review board shows the last verdict as a
    scorecard, and the rows give the M5 report its numbers (rounds per run, pass rate).
    """

    __tablename__ = "agent_steps"
    __table_args__ = (CheckConstraint("role IN ('writer', 'critic')", name="role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("content_pieces.id", ondelete="CASCADE"), index=True)
    run: Mapped[int]  # 1 for the post's first run, then 2, 3, ...
    round: Mapped[int]  # 1 to 3 within the run
    role: Mapped[str] = mapped_column(String(16))
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(120))
    # The writer's draft, or the critic's whole answer as text
    output: Mapped[str] = mapped_column(Text, default="")
    # Critic only: {"on_brand_tone": 1-5, ...}, its verdict, what to fix and the brand checker's flags
    scores: Mapped[dict | None]
    passed: Mapped[bool | None]
    fix: Mapped[list] = mapped_column(default=list)
    flags: Mapped[list] = mapped_column(default=list)
    feedback: Mapped[str] = mapped_column(Text, default="")  # the creator's steer, on the run's first writer step
    # The version the run saved, on the critic step of the round it kept, so the review board finds the verdict
    version_id: Mapped[int | None] = mapped_column(ForeignKey("content_versions.id", ondelete="SET NULL"))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class PublishAttempt(Base):
    """One try at publishing a scheduled piece, made by the scheduler (app.services.publishing)."""

    __tablename__ = "publish_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("content_pieces.id", ondelete="CASCADE"), index=True)
    publisher: Mapped[str] = mapped_column(String(32))
    success: Mapped[bool]
    response: Mapped[str] = mapped_column(Text, default="")
    attempted_at: Mapped[datetime] = mapped_column(default=utcnow)


EVENT_KINDS = ("holiday", "festival", "product_drop", "internal")


class CalendarEvent(CreatedAt, Base):
    """A date the workspace plans posts around: a holiday, a festival, a product drop or a team day."""

    __tablename__ = "calendar_events"
    __table_args__ = (CheckConstraint(_in("kind", EVENT_KINDS), name="kind"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    date: Mapped[Day]
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(16))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    workspace: Mapped[Workspace] = relationship()
    created_by: Mapped[User | None] = relationship()
