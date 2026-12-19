"""Brand kits and workspace settings: request bodies with their validation, and response bodies."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import CHANNELS
from app.schemas.text import AT_LEAST_3_AFTER_COLLAPSE, HASHTAG, NOT_BLANK, documented

HexColour = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$", examples=["#6D4AFF"])]
Channel = Literal[CHANNELS]  # type: ignore[valid-type]
Hashtag = Annotated[str, Field(json_schema_extra=documented(HASHTAG))]


def _clean_words(values: list[str] | None, limit: int = 80) -> list[str] | None:
    """Trim, drop blanks and case-insensitive duplicates, keep the first spelling."""
    if values is None:
        return None
    out: list[str] = []
    for value in values:
        value = " ".join(value.split())
        if len(value) > limit:
            raise ValueError(f"'{value[:20]}…' is longer than {limit} characters")
        if value and value.lower() not in {v.lower() for v in out}:
            out.append(value)
    return out


def _clean_hashtags(tags: list[str] | None) -> list[str] | None:
    if tags is None:
        return None
    out: list[str] = []
    for tag in tags:
        tag = "#" + tag.strip().lstrip("#")
        if len(tag) > 100:
            raise ValueError("A hashtag can be at most 100 characters")
        if len(tag) < 2 or not tag[1:].replace("_", "").isalnum():
            raise ValueError(f"Invalid hashtag: {tag!r}")
        if tag.lower() not in {t.lower() for t in out}:
            out.append(tag)
    return out


class Font(BaseModel):
    name: str = Field(min_length=1, max_length=60, examples=["Inter"])
    usage: str = Field(default="", max_length=40, examples=["headings"])


class BrandFields(BaseModel):
    """Every editable brand-kit field. All optional, so the same model serves create and update."""

    name: str | None = Field(default=None, min_length=1, max_length=80, json_schema_extra=documented(NOT_BLANK))
    tone: str | None = Field(default=None, max_length=500, description="How the brand sounds, in a sentence or two")
    cta_style: str | None = Field(default=None, max_length=120)
    glossary: list[str] | None = Field(default=None, max_length=50,
                                       description='Preferred terms, e.g. "drop: a product release, never a price cut"')
    banned_words: list[str] | None = Field(default=None, max_length=100)
    hashtags: list[Hashtag] | None = Field(default=None, max_length=30)
    palette: list[HexColour] | None = Field(default=None, max_length=8)
    fonts: list[Font] | None = Field(default=None, max_length=6)

    @field_validator("glossary", "banned_words")
    @classmethod
    def clean_words(cls, values: list[str] | None) -> list[str] | None:
        return _clean_words(values, 200)

    @field_validator("hashtags")
    @classmethod
    def clean_hashtags(cls, tags: list[str] | None) -> list[str] | None:
        return _clean_hashtags(tags)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("can't be blank")
        return value.strip() if value else value


class BrandKitIn(BrandFields):
    name: str = Field(min_length=1, max_length=80, json_schema_extra=documented(NOT_BLANK))


class LogoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class FontFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    family: str
    usage: str
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime


class CorrectionIn(BaseModel):
    text: str = Field(min_length=3, max_length=300, description="A rule every later draft for this brand should follow",
                      json_schema_extra=documented(AT_LEAST_3_AFTER_COLLAPSE))

    @field_validator("text")
    @classmethod
    def tidy(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("must be at least 3 characters after trimming")
        return value


class CorrectionOut(BaseModel):
    id: int
    text: str
    created_by: str
    created_at: datetime


class BrandKitOut(BaseModel):
    id: int
    workspace_id: int
    name: str
    tone: str
    cta_style: str
    glossary: list[str]
    banned_words: list[str]
    hashtags: list[str]
    palette: list[str]
    fonts: list[Font]
    logos: list[LogoOut]
    font_files: list[FontFileOut]
    corrections: list[CorrectionOut]
    updated_at: datetime


class CheckIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    channel: Channel


class Flag(BaseModel):
    kind: Literal["banned_word", "length", "hashtags"]
    message: str


class CheckOut(BaseModel):
    flags: list[Flag]


# ---------- workspace settings (the Settings tab) ----------


class WorkspaceSettings(BaseModel):
    name: str
    approval_mode: Literal["single", "vote"]
    region: str
    plan: str


class WorkspacePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    approval_mode: Literal["single", "vote"] | None = None
    region: str | None = Field(default=None, min_length=1, max_length=24)


class BrandSettings(BaseModel):
    name: str
    tone: str
    hashtags: list[str]
    banned_words: list[str]
    palette: list[str]


class Social(BaseModel):
    id: str
    handle: str
    connected: bool


class SocialPatch(BaseModel):
    id: str
    connected: bool


class SettingsOut(BaseModel):
    workspace: WorkspaceSettings
    brand: BrandSettings
    socials: list[Social]


class SettingsPatch(BaseModel):
    workspace: WorkspacePatch | None = None
    brand: BrandFields | None = None
    socials: list[SocialPatch] | None = None
