from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.v1.router import current_user
from app.mock import admin as mock

router = APIRouter(prefix="/api/v1/admin")


class WorkspacePatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    approval_mode: Literal["single", "vote"] | None = None
    region: str | None = None


class BrandPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    tone: str | None = None
    hashtags: list[str] | None = None
    banned_words: list[str] | None = None
    palette: list[str] | None = None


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
