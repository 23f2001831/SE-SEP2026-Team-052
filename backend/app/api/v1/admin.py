from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.api.v1.router import current_user
from app.mock import admin as mock

router = APIRouter(prefix="/api/v1/admin")


class WorkspacePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    approval_mode: Literal["single", "vote"] | None = None
    region: str | None = None


HexColour = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class BrandPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    tone: str | None = None
    hashtags: list[str] | None = None
    banned_words: list[str] | None = None
    palette: list[HexColour] | None = Field(default=None, max_length=8)

    @field_validator("hashtags")
    @classmethod
    def normalise_hashtags(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return tags
        out = []
        for tag in tags:
            tag = "#" + tag.strip().lstrip("#")
            if len(tag) < 2 or not tag[1:].replace("_", "").isalnum():
                raise ValueError(f"Invalid hashtag: {tag!r}")
            if tag not in out:
                out.append(tag)
        return out


class SocialPatch(BaseModel):
    id: str
    connected: bool


class SettingsPatch(BaseModel):
    workspace: WorkspacePatch | None = None
    brand: BrandPatch | None = None
    socials: list[SocialPatch] | None = None


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Only admins can change workspace settings")
    return user


@router.get("/settings")
def get_settings(_: dict = Depends(current_user)):
    return mock.SETTINGS


@router.patch("/settings")
def patch_settings(body: SettingsPatch, _: dict = Depends(require_admin)):
    # Validate everything first so a bad social id leaves settings untouched.
    by_id = {s["id"]: s for s in mock.SETTINGS["socials"]}
    for s in body.socials or []:
        if s.id not in by_id:
            raise HTTPException(404, f"Unknown social: {s.id}")
    if body.workspace:
        mock.SETTINGS["workspace"].update(body.workspace.model_dump(exclude_none=True))
    if body.brand:
        mock.SETTINGS["brand"].update(body.brand.model_dump(exclude_none=True))
    for s in body.socials or []:
        by_id[s.id]["connected"] = s.connected
    return mock.SETTINGS
