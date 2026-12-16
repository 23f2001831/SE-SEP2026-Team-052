"""Workspace settings: the Settings tab's workspace, default brand kit and social accounts (US10).

Every member can read the settings; only a Manager changes them. A change is
checked in full before anything is saved, so a bad value saves nothing.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.v1.brand_kits import apply_fields
from app.api.v1.integrations import ensure_integrations
from app.core.deps import DB, Actor, Member, require_roles
from app.core.errors import errors
from app.models import BrandKit, Workspace
from app.schemas.brand import BrandSettings, SettingsOut, SettingsPatch, Social, WorkspaceSettings
from app.services.audit import record

router = APIRouter(prefix="/api/v1/admin", tags=["workspace settings"])
US10 = {"x-user-stories": ["US10", "US11"]}


def _default_kit(db, workspace: Workspace) -> BrandKit:
    """The workspace's first brand kit. Every workspace has one (sign-up makes it and the last can't be
    deleted); if one is missing anyway, an unsaved blank kit stands in until a Manager saves settings."""
    kit = db.scalar(select(BrandKit).where(BrandKit.workspace_id == workspace.id).order_by(BrandKit.id))
    return kit or BrandKit(workspace_id=workspace.id, name=workspace.name, tone="", hashtags=[], banned_words=[],
                           palette=[])


def _settings_out(workspace: Workspace, kit: BrandKit) -> SettingsOut:
    return SettingsOut(
        workspace=WorkspaceSettings(name=workspace.name, approval_mode=workspace.approval_mode,
                                    region=workspace.region, plan=workspace.plan),
        brand=BrandSettings(name=kit.name, tone=kit.tone, hashtags=kit.hashtags, banned_words=kit.banned_words,
                            palette=kit.palette),
        socials=[Social(**s) for s in workspace.socials],
    )


@router.get(
    "/settings", response_model=SettingsOut, responses=errors(401, 403), openapi_extra=US10,
    summary="Workspace settings, the default brand kit and social accounts",
)
def get_settings(actor: Member, db: DB):
    return _settings_out(actor.workspace, _default_kit(db, actor.workspace))


@router.patch(
    "/settings", response_model=SettingsOut, responses=errors(401, 403, 404), openapi_extra=US10,
    summary="Change workspace settings (Manager only)",
    description="Send only the parts to change. An unknown social account id is 404 and nothing is saved.",
)
def patch_settings(body: SettingsPatch, db: DB, actor: Actor = require_roles("manager")):
    workspace = actor.workspace
    kit = _default_kit(db, workspace)
    known = {s["id"] for s in workspace.socials}
    unknown = [s.id for s in body.socials or [] if s.id not in known]
    if unknown:
        raise HTTPException(404, f"Unknown social: {unknown[0]}")
    changed: list[str] = []
    if body.workspace:
        for name, value in body.workspace.model_dump(exclude_none=True).items():
            setattr(workspace, name, value)
            changed.append(name)
    if body.brand:
        changed += [f"brand {name}" for name in apply_fields(kit, body.brand)]
        if kit.id is None:
            db.add(kit)
    if body.socials:
        wanted = {s.id: s.connected for s in body.socials}
        workspace.socials = [{**s, "connected": wanted.get(s["id"], s["connected"])} for s in workspace.socials]
        for row in ensure_integrations(db, workspace):
            if row.platform in wanted:
                row.connected = wanted[row.platform]
        changed.append("socials")
    if changed:
        record(db, actor.user, "updated workspace settings", workspace_id=workspace.id, target=workspace.name,
               comment=", ".join(changed))
    db.commit()
    return _settings_out(workspace, kit)
