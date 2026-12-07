"""Request and response bodies for the review board (US8, US9)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ReviewStatus = Literal["in_review", "changes_requested", "approved", "rejected"]
ReviewAction = Literal["approve", "request_changes", "reject"]


class DecisionIn(BaseModel):
    action: ReviewAction
    reason: str = Field(min_length=3, max_length=500, description="Why; shown to the author with the decision")

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("A reason is required (at least 3 characters)")
        return value


class CommentIn(BaseModel):
    body: str = Field(min_length=2, max_length=2000)

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Write a comment")
        return value


class DecisionOut(BaseModel):
    action: ReviewAction
    status: ReviewStatus
    reason: str
    by: str | None = Field(description="The reviewer's email")
    at: datetime
    version: int | None = Field(description="The version number the decision was made on")


class VersionOut(BaseModel):
    number: int
    body: str
    note: str
    created_by: str | None
    created_at: datetime


class CommentOut(BaseModel):
    id: int
    version: int | None = Field(description="The version number the comment was written about")
    author: str | None
    body: str
    at: datetime


class FlagOut(BaseModel):
    kind: Literal["banned_word", "length", "hashtags"]
    message: str


class PostOut(BaseModel):
    """A post with everything a reviewer needs: every version, comments, decisions and brand flags."""

    id: int
    campaign_id: int
    campaign_title: str
    channel: str
    status: str
    author: str | None = Field(description="Who wrote the first version")
    body: str = Field(description="The current version's text")
    current_version: int | None
    options: list[str]
    selected_option: int | None
    versions: list[VersionOut]
    comments: list[CommentOut]
    history: list[DecisionOut] = Field(description="Review decisions, oldest first, from the audit log")
    flags: list[FlagOut] = Field(description="Brand and channel checks on the current version; they warn, never block")
    submitted_at: datetime | None
    scheduled_at: datetime | None
    image_url: str | None = Field(default=None, description="The post's generated image, if it has one")
    created_at: datetime
