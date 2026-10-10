from datetime import datetime
from typing import Any, Literal

from .types import UTCDatetime
from pydantic import BaseModel, ConfigDict, field_validator

Channel = Literal["blog", "linkedin", "facebook", "instagram"]
ALLOWED_CHANNELS = {"blog", "linkedin", "facebook", "instagram", "x", "email"}


class CampaignCreate(BaseModel):
    title: str
    brief: str | None = None
    objectives: str | None = None
    channels: list[str] = []
    brand_kit_id: str | None = None

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, v: list[str]) -> list[str]:
        bad = [c for c in v if c not in ALLOWED_CHANNELS]
        if bad:
            raise ValueError(f"Invalid channels: {bad}")
        return v


class CampaignUpdate(BaseModel):
    title: str | None = None
    brief: str | None = None
    objectives: str | None = None
    channels: list[str] | None = None
    brand_kit_id: str | None = None

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        bad = [c for c in v if c not in ALLOWED_CHANNELS]
        if bad:
            raise ValueError(f"Invalid channels: {bad}")
        return v


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    brief: str | None = None
    objectives: str | None = None
    channels: list[str] = []
    brand_kit_id: str | None = None
    context: dict[str, Any] = {}
    owner_id: str
    created_at: UTCDatetime


class ChatIn(BaseModel):
    message: str
    source_material: str | None = None


class PieceSummary(BaseModel):
    id: str
    channel: str
    status: str


class ChatOut(BaseModel):
    reply: str
    core_message: dict[str, Any]
    pieces: list[PieceSummary] = []


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    role: str
    content: str
    created_at: UTCDatetime
