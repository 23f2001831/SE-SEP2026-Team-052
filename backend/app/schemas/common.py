from datetime import datetime

from .types import UTCDatetime
from pydantic import BaseModel, ConfigDict


class ScheduleIn(BaseModel):
    scheduled_at: datetime


class LLMHealthTier(BaseModel):
    provider: str
    model: str
    cooling: bool = False
    healthy: bool = True


class LLMHealthOut(BaseModel):
    mode: str
    tiers: list[LLMHealthTier]


class LLMCallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    provider: str
    model: str
    tokens: int = 0
    latency_ms: int = 0
    fallback_used: bool = False
    campaign_id: str | None = None
    created_at: UTCDatetime
