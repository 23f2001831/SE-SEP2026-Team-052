"""Requests and answers for post images made with AI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.review import ImageOut, PostOut


class AiImageIn(BaseModel):
    description: str = Field(default="", max_length=600,
                             description="What the picture shows, e.g. 'a marketer smiling at a laptop'. "
                                         "Needed for a new image.")
    style: Literal["photo", "illustration", "3d", "minimal"] = "illustration"
    change_of: int | None = Field(default=None, ge=1, le=2**31 - 1,
                                  description="To change an image instead: its id (one of the post's images)")
    change: str = Field(default="", max_length=300,
                        description="What to change, e.g. 'make the background blue'. Needed with change_of.")

    @field_validator("description", "change")
    @classmethod
    def trim(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def needs_what_to_draw(self) -> AiImageIn:
        if self.change_of is None and len(self.description) < 3:
            raise ValueError("description: say what the picture should show")
        if self.change_of is not None and len(self.change) < 3:
            raise ValueError("change: say what to change in the image")
        return self


class AiImageOut(BaseModel):
    post: PostOut
    image: ImageOut | None
    notice: str | None = Field(default=None, description="Set when the image came from a fallback service, and why")


class ImageIdea(BaseModel):
    angle: Literal["people", "product", "idea"] = Field(
        description="people: someone from the audience; product: the offer up close; idea: a symbolic scene")
    description: str = Field(description="Ready for the image box: subject, setting, light and mood")


class ImageIdeasOut(BaseModel):
    ideas: list[ImageIdea]
    notice: str | None = Field(default=None, description="Set when the ideas came from the brief alone, and why")
