"""People, workspaces and access: users, workspaces, memberships, invites, refresh tokens."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, CreatedAt, utcnow

if TYPE_CHECKING:
    from app.models.brand import BrandKit

WORKSPACE_ROLES = ("manager", "approver", "creator")
ACCOUNT_STATUSES = ("active", "suspended")
INVITE_STATUSES = ("pending", "accepted", "revoked")


class User(CreatedAt, Base):
    """A person who signs in. The platform admin belongs to no workspace."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("status IN ('active', 'suspended')", name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)  # always stored lower-case
    name: Mapped[str] = mapped_column(String(80))
    hashed_password: Mapped[str] = mapped_column(String(255))
    is_platform_admin: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(16), default="active")
    # When they first finished or skipped the welcome guide; empty until then, so it greets them on sign-in
    guide_seen_at: Mapped[datetime | None]

    memberships: Mapped[list[Membership]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Workspace(CreatedAt, Base):
    """One marketing team or brand. Everything a team creates belongs to one."""

    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended')", name="status"),
        CheckConstraint("approval_mode IN ('single', 'vote')", name="approval_mode"),
        CheckConstraint("generation_quota >= 0", name="quota_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(16), default="active")
    plan: Mapped[str] = mapped_column(String(24), default="starter")
    region: Mapped[str] = mapped_column(String(24), default="eu-west")
    approval_mode: Mapped[str] = mapped_column(String(8), default="single")
    generation_quota: Mapped[int] = mapped_column(default=150)
    generations_used: Mapped[int] = mapped_column(default=0)
    # [{"id": "linkedin", "handle": "@brand", "connected": false}, ...]
    socials: Mapped[list] = mapped_column(default=list)

    memberships: Mapped[list[Membership]] = relationship(back_populates="workspace", cascade="all, delete-orphan")
    brand_kits: Mapped[list[BrandKit]] = relationship(back_populates="workspace", cascade="all, delete-orphan")


class Membership(CreatedAt, Base):
    """A user's role in one workspace."""

    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "workspace_id", name="uq_memberships_user_workspace"),
        CheckConstraint("role IN ('manager', 'approver', 'creator')", name="role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(16))

    user: Mapped[User] = relationship(back_populates="memberships")
    workspace: Mapped[Workspace] = relationship(back_populates="memberships")


class Invite(CreatedAt, Base):
    """A Manager's invitation to join a workspace. Only a hash of the token is stored."""

    __tablename__ = "invites"
    __table_args__ = (
        CheckConstraint("role IN ('manager', 'approver', 'creator')", name="role"),
        CheckConstraint("status IN ('pending', 'accepted', 'revoked')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[str] = mapped_column(String(16))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    expires_at: Mapped[datetime]

    workspace: Mapped[Workspace] = relationship()
    invited_by: Mapped[User | None] = relationship()


class RefreshToken(CreatedAt, Base):
    """A long-lived sign-in. Only a hash is stored; using one replaces it with a new one."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class WorkspaceIntegration(CreatedAt, Base):
    """A connected social media target (such as the Instagram clone) for a workspace."""

    __tablename__ = "workspace_integrations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "platform", name="uq_workspace_integrations_ws_platform"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    platform: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(80), default="")
    handle: Mapped[str] = mapped_column(String(80), default="")
    endpoint_url: Mapped[str] = mapped_column(String(500), default="")
    # The page or account to post as, where the network needs one: a LinkedIn organization id or a Facebook Page id
    account_id: Mapped[str] = mapped_column(String(120), default="")
    api_key: Mapped[str] = mapped_column(String(500), default="")
    connected: Mapped[bool] = mapped_column(default=False)
    last_tested_at: Mapped[datetime | None] = mapped_column(default=None)
    last_error: Mapped[str] = mapped_column(String(300), default="")
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    workspace: Mapped[Workspace] = relationship()
