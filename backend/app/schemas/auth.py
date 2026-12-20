"""Request and response bodies for sign-up, sign-in and the current user."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models import Membership, User
from app.schemas.text import NOT_BLANK, documented

Role = Literal["manager", "approver", "creator", "platform_admin"]


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128, description="At least 8 characters")
    name: str | None = Field(default=None, min_length=1, max_length=80, description="Defaults to the email's name part",
                             json_schema_extra=documented(NOT_BLANK))
    workspace_name: str | None = Field(default=None, min_length=1, max_length=80,
                                       description="Defaults to \"<name>'s workspace\"",
                                       json_schema_extra=documented(NOT_BLANK))

    @field_validator("name", "workspace_name")
    @classmethod
    def strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("can't be blank")
        return value


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class GoogleIn(BaseModel):
    credential: str = Field(min_length=1, max_length=4096, description="The ID token Google's sign-in button gave the browser")


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    role: Role | None = Field(description="Role in the current workspace; platform_admin for the platform operator")
    workspace_id: int | None
    workspace_name: str | None
    is_platform_admin: bool
    is_active: bool
    status: Literal["active", "suspended"]
    guide_seen: bool = Field(description="Whether they've taken or skipped the welcome guide; false on a first "
                                         "sign-in, so the app greets them with it")
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Seconds until the access token expires")
    user: UserOut


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    plan: str
    status: Literal["active", "suspended"]
    generation_quota: int
    generations_used: int


def user_out(user: User, membership: Membership | None = None) -> UserOut:
    if membership is None and not user.is_platform_admin and user.memberships:
        membership = user.memberships[0]
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        role="platform_admin" if user.is_platform_admin else (membership.role if membership else None),
        workspace_id=membership.workspace_id if membership else None,
        workspace_name=membership.workspace.name if membership else None,
        is_platform_admin=user.is_platform_admin,
        is_active=user.status == "active",
        status=user.status,
        guide_seen=user.guide_seen_at is not None,
        created_at=user.created_at,
    )
