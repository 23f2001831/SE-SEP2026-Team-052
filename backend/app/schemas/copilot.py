"""Request and response bodies for the campaign copilot, pinned facts and the generation context."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.text import AT_LEAST_3_AFTER_COLLAPSE, NOT_BLANK, documented


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000, json_schema_extra=documented(NOT_BLANK))

    @field_validator("message")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Write a message")
        return value


class BriefSuggestion(BaseModel):
    field: Literal["brief", "objectives", "audience", "offer", "cta"] = Field(description="The brief field to fill")
    value: str = Field(description="What the copilot suggests it should say")


class ChatMessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    suggestions: list[BriefSuggestion] = Field(
        default_factory=list,
        description="Brief fields the copilot suggests filling from the chat; always empty for the creator's messages",
    )
    author: str | None = Field(description="Who wrote it; null for the copilot")
    at: datetime


class ChatReplyOut(BaseModel):
    messages: list[ChatMessageOut] = Field(description="The whole conversation, oldest first")
    provider: str = Field(description='Which model provider answered; "fake" is the offline fallback')
    model: str
    fallback_used: bool = Field(description="True when an earlier provider failed and a later one answered")


class PinIn(BaseModel):
    text: str = Field(min_length=3, max_length=300, description="A fact every later draft for this campaign keeps",
                      json_schema_extra=documented(AT_LEAST_3_AFTER_COLLAPSE))

    @field_validator("text")
    @classmethod
    def tidy(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("A pinned fact needs at least 3 characters")
        return value


class PinsOut(BaseModel):
    pinned: list[str]


class ContextOut(BaseModel):
    brand: list[str] = Field(description="Brand-kit guidelines, within the brand budget")
    corrections: list[str] = Field(description="Saved corrections for the brand")
    campaign: list[str] = Field(description="The brief")
    pinned: list[str]
    missing: list[str] = Field(description="Parts of the brief generation still needs")
    left_out: list[str] = Field(description="What was cut to fit the brand budget")
    approx_tokens: int
    text: str = Field(description="Exactly what a model receives")
