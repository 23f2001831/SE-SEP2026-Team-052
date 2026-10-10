from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .campaign import ALLOWED_CHANNELS


class GenerateIn(BaseModel):
    channels: list[str] | None = None

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        bad = [c for c in v if c not in ALLOWED_CHANNELS]
        if bad:
            raise ValueError(f"Invalid channels: {bad}")
        return v


class VisualIn(BaseModel):
    gradient: int | None = Field(default=None, ge=0, le=20)
    text: str | None = Field(default=None, max_length=200)


class SelectIn(BaseModel):
    index: int | None = None
    visual: VisualIn | None = None


class RegenerateIn(BaseModel):
    feedback: str | None = None


class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    piece_id: str
    version_number: int
    body: str
    core_message: dict[str, Any] | None = None
    grounding: dict[str, Any] | None = None
    created_by: str | None = None
    created_at: datetime


class PieceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    channel: str
    status: str
    current_version_id: str | None = None
    scheduled_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    piece_id: str
    author_id: str
    body: str
    created_at: datetime


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    piece_id: str | None = None
    campaign_id: str | None = None
    actor_id: str | None = None
    from_status: str | None = None
    to_status: str
    comment: str | None = None
    created_at: datetime


class PieceDetail(PieceOut):
    versions: list[VersionOut] = []
    comments: list[CommentOut] = []
    audit: list[AuditOut] = []


class GenerateOut(BaseModel):
    core_message: dict[str, Any]
    pieces: list[PieceOut]
