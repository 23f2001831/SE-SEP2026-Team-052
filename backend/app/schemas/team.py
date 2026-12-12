"""Request and response bodies for the team: members, invites and accepting an invite."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.text import NOT_BLANK, documented

WorkspaceRole = Literal["manager", "approver", "creator"]


class MemberOut(BaseModel):
    id: int
    email: str
    name: str
    role: WorkspaceRole
    workspace_id: int
    is_platform_admin: bool = False
    is_active: bool
    status: Literal["active", "suspended"]
    created_at: datetime
    campaigns: int = Field(description="Campaigns this person owns in the workspace")
    pieces: int = Field(description="Posts this person drafted")
    reviews: int = Field(description="Review decisions this person made")


class RoleIn(BaseModel):
    role: WorkspaceRole


class OverviewOut(BaseModel):
    members: int
    roles: dict[str, int]
    pending_invites: int
    posts: dict[str, int] = Field(description="Posts in review, awaiting sign-off, approved and scheduled")


class ActivityOut(BaseModel):
    id: int
    actor: str
    verb: str
    target: str
    piece_id: int | None
    campaign_id: int | None
    channel: str | None
    at: datetime


class InviteIn(BaseModel):
    email: EmailStr
    role: WorkspaceRole


class InviteOut(BaseModel):
    id: int
    workspace_id: int
    email: str
    role: WorkspaceRole
    invited_by: str
    status: Literal["pending", "accepted", "revoked"]
    expires_at: datetime
    created_at: datetime


class InviteCreatedOut(InviteOut):
    token: str = Field(description="Shown only in this response. Send it to the person; they accept with it.")


class AcceptInviteIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=1, max_length=128,
                          description="A new password (at least 8 characters), or the existing account's password")
    name: str | None = Field(default=None, min_length=1, max_length=80, json_schema_extra=documented(NOT_BLANK))

    @field_validator("name")
    @classmethod
    def strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("can't be blank")
        return value
