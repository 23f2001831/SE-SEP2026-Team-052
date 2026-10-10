from datetime import datetime
from typing import Any

from .types import UTCDatetime
from pydantic import BaseModel, ConfigDict


class BrandKitBase(BaseModel):
    name: str
    tone: str | None = None
    banned_words: list[str] = []
    glossary: dict[str, Any] = {}
    hashtags: list[str] = []
    cta_style: str | None = None


class BrandKitCreate(BrandKitBase):
    pass


class BrandKitUpdate(BaseModel):
    name: str | None = None
    tone: str | None = None
    banned_words: list[str] | None = None
    glossary: dict[str, Any] | None = None
    hashtags: list[str] | None = None
    cta_style: str | None = None


class BrandKitOut(BrandKitBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_by: str
    created_at: UTCDatetime
