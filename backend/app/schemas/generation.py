"""Request bodies for generating and changing posts (US2, US4, US5, US8)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.text import NOT_BLANK, documented


class EditIn(BaseModel):
    body: str = Field(min_length=1, max_length=6000, description="The post's new text",
                      json_schema_extra=documented(NOT_BLANK))

    @field_validator("body")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("The post can't be empty")
        return value


class RefineIn(BaseModel):
    kind: Literal["shorter", "punchier", "formal", "stat"]


class RegenerateIn(BaseModel):
    feedback: str = Field(default="", max_length=300, description="What to change, e.g. 'mention the price'")


class ImageIn(BaseModel):
    style: str = Field(default="", max_length=300, description="Optional visual style direction")
