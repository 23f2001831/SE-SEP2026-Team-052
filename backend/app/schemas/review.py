"""Request and response bodies for the review board (US8, US9)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.text import AT_LEAST_2_AFTER_TRIM, AT_LEAST_3_AFTER_COLLAPSE, NOT_BLANK, documented

ReviewStatus = Literal["in_review", "awaiting_signoff", "changes_requested", "approved", "rejected"]
ReviewAction = Literal["approve", "request_changes", "reject"]

SUGGESTION = Field(default=None, max_length=10000,
                   description="A suggested edit: the whole new text you propose. The author can apply it in one "
                               "step, which saves it as a new version.")


def _clean_suggestion(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class DecisionIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "if": {
                "properties": {"action": {"enum": ["approve", "reject"]}},
                "required": ["action"],
            },
            "then": {
                "not": {
                    "required": ["suggestion"],
                    "properties": {
                        "suggestion": {"type": "string", "pattern": NOT_BLANK},
                    },
                },
            },
        }
    )

    action: ReviewAction
    reason: str = Field(
        min_length=3,
        max_length=500,
        json_schema_extra=documented(AT_LEAST_3_AFTER_COLLAPSE),
        description="Why; shown to the author with the decision",
    )
    suggestion: str | None = SUGGESTION

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("A reason is required (at least 3 characters)")
        return value

    @field_validator("suggestion")
    @classmethod
    def clean_suggestion(cls, value: str | None) -> str | None:
        return _clean_suggestion(value)

    @model_validator(mode="after")
    def suggestion_needs_changes(self) -> DecisionIn:
        if self.suggestion and self.action != "request_changes":
            raise ValueError("A suggested edit goes with request_changes, since the author has to apply it")
        return self


class CommentIn(BaseModel):
    body: str = Field(min_length=2, max_length=2000, json_schema_extra=documented(AT_LEAST_2_AFTER_TRIM))
    suggestion: str | None = SUGGESTION

    @field_validator("body")
    @classmethod
    def clean_body(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Write a comment")
        return value

    @field_validator("suggestion")
    @classmethod
    def clean_suggestion(cls, value: str | None) -> str | None:
        return _clean_suggestion(value)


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
    suggestion: str | None = Field(description="A suggested edit: the whole new text the commenter proposes")
    applied_in: int | None = Field(description="The version number that applied the suggestion, once applied")
    at: datetime


class FlagOut(BaseModel):
    kind: Literal["banned_word", "length", "hashtags"]
    message: str


class ScorecardOut(BaseModel):
    """The writer-critic loop's verdict on one draft: the critic's scores and the code checks."""

    provider: str = Field(description="Which provider the critic used; 'fake' when no model scored it")
    model: str
    scores: dict[str, int] | None = Field(description="1 to 5 for on_brand_tone, clarity, channel_fit, "
                                                      "facts_only_from_brief and cta; null when no model scored it")
    score: int | None = Field(description="The scores as one number out of 100")
    passed: bool = Field(description="Every score at least 4 and no flags from the code checks")
    fix: list[str] = Field(description="What the critic and the code checks asked the writer to change")
    flags: list[FlagOut]
    notes: str = Field(default="", description="Caveats, e.g. that only the code checks ran")


class ImageOut(BaseModel):
    """One image made for a post. Its file is at `url`, readable by anyone in the workspace."""

    id: int
    number: int = Field(description="1, 2, 3, ... within the post")
    kind: Literal["ai", "gradient", "template", "edited"] = Field(description="Made by an AI model, drawn in the browser, or saved from the image editor")
    prompt: str = Field(description="AI only: the whole prompt the model was given")
    provider: str = Field(description="AI only: the service that made it")
    model: str
    spec: dict | None = Field(description="Gradient and template only: the settings it was drawn with")
    critique: dict | None = Field(description="AI only: the image critic's scores, fixes and rounds ('checked' is "
                                              "false when no vision model answered)")
    content_type: str
    url: str = Field(description="Where to download the file (needs the same sign-in as the API)")
    created_by: str | None
    created_at: datetime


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
    versions: list[VersionOut]
    comments: list[CommentOut]
    history: list[DecisionOut] = Field(description="Review decisions, oldest first, from the audit log")
    flags: list[FlagOut] = Field(description="Brand and channel checks on the current version; they warn, never block")
    scorecard: ScorecardOut | None = Field(default=None, description="The critic's verdict on the current version, "
                                                                     "when the writer-critic loop wrote it")
    ai_notice: str | None = Field(default=None, description="Set when this request's text came from the offline "
                                                            "writer instead of an AI model, and why")
    image_url: str | None = Field(default=None, description="Authenticated URL of the post's image, if any")
    publish_targets: list[str] | None = Field(default=None, description="Target platforms when scheduled or published")
    image: ImageOut | None = Field(default=None, description="The image that goes out with the post, if any")
    images: list[ImageOut] = Field(default_factory=list, description="Every image made for the post, oldest first: "
                                                                     "only for someone who can still change it")
    approvers: list[str] = Field(default_factory=list, description="The campaign's Approvers (main and helping); "
                                                                   "empty means its posts go to the Managers")
    can_decide: bool = Field(default=False, description="Whether you can approve, send back or drop it right now")
    to_do: bool = Field(default=False, description="Whether it waits on you: for an Approver, posts to review; for a "
                                                   "Manager, sign-offs and posts on campaigns with no other Approver; "
                                                   "for a Creator, posts sent back on campaigns they're on")
    submitted_at: datetime | None
    scheduled_at: datetime | None
    created_at: datetime
