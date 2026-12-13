"""Request and response bodies for the writer-critic loop (Draft with AI)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.review import PostOut, ScorecardOut


class AiDraftIn(BaseModel):
    feedback: str = Field(default="", max_length=300,
                          description="The Creator's steer, e.g. 'lead with the price'. With feedback the writer "
                                      "revises the current text; without, it writes from the core message.")


class WriterStepOut(BaseModel):
    provider: str = Field(description="Which provider wrote it; 'fake' when the offline writer did")
    model: str
    text: str


class RoundOut(BaseModel):
    round: int
    writer: WriterStepOut
    critic: ScorecardOut


class RunOut(BaseModel):
    """One click of Draft with AI: up to three rounds of write, check and critique."""

    run: int
    feedback: str
    rounds: list[RoundOut]
    kept_round: int | None = Field(description="The round whose draft became a version")
    version: int | None = Field(description="The version number that round saved")
    passed: bool
    stopped: Literal["passed", "max_rounds", "offline", "quota"] = Field(
        description="passed: a draft passed; max_rounds: three rounds without a pass; offline: no model answered, so "
                    "the loop couldn't revise; quota: the workspace ran out of generations")
    created_at: datetime


class AiDraftOut(BaseModel):
    post: PostOut
    run: RunOut
    notice: str | None = Field(description="Set when the offline writer stepped in, and why")
