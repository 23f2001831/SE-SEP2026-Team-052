"""Brand kits: guidelines, logos, font files, saved corrections and the brand check (US3, US10, US12).

Every member can read their workspace's brand kits, because every draft is
written against them. Only Managers change them (US10). Changes apply to the
next generation at once, because generation reads the kit when it runs.
"""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from app.core.config import settings
from app.core.deps import DB, Actor, Member, require_roles
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.models import BrandCorrection, BrandFont, BrandKit, BrandLogo
from app.schemas.brand import (
    BrandFields,
    BrandKitIn,
    BrandKitOut,
    CheckIn,
    CheckOut,
    CorrectionIn,
    CorrectionOut,
    FontFileOut,
    LogoOut,
)
from app.schemas.text import NOT_BLANK, documented
from app.services import brand_check, font_store, logo_store
from app.services.audit import record

router = APIRouter(prefix="/api/v1/brand-kits", tags=["brand kits"])
Manager = require_roles("manager")
US3_10 = {"x-user-stories": ["US3", "US10"]}
MAX_LOGOS_PER_KIT = 10  # M1 mentions 3-4 logos per brand; this leaves room
MAX_FONT_FILES_PER_KIT = 6  # a heading and a body family, in a few weights


def kit_in_workspace(db, actor: Actor, kit_id: int) -> BrandKit:
    kit = db.get(BrandKit, kit_id)
    if kit is None or kit.workspace_id != actor.workspace_id:
        raise HTTPException(404, "Brand kit not found")
    return kit


def kit_out(kit: BrandKit) -> BrandKitOut:
    return BrandKitOut(
        id=kit.id, workspace_id=kit.workspace_id, name=kit.name, tone=kit.tone, cta_style=kit.cta_style,
        glossary=kit.glossary, banned_words=kit.banned_words, hashtags=kit.hashtags, palette=kit.palette,
        fonts=kit.fonts, logos=[LogoOut.model_validate(logo) for logo in kit.logos],
        font_files=[FontFileOut.model_validate(f) for f in kit.font_files],
        corrections=[
            CorrectionOut(id=c.id, text=c.text, created_by=c.created_by.email if c.created_by else "",
                          created_at=c.created_at)
            for c in kit.corrections
        ],
        updated_at=kit.updated_at,
    )


def apply_fields(kit: BrandKit, fields: BrandFields) -> list[str]:
    """Copy the fields that were sent onto the kit; return their names."""
    changed = fields.model_dump(exclude_unset=True, exclude_none=True)
    for name, value in changed.items():
        setattr(kit, name, value)
    return sorted(changed)


@router.get(
    "", response_model=list[BrandKitOut], responses=errors(401, 403), openapi_extra=US3_10,
    summary="Your workspace's brand kits, with logos and saved corrections",
)
def list_kits(actor: Member, db: DB):
    kits = db.scalars(select(BrandKit).where(BrandKit.workspace_id == actor.workspace_id).order_by(BrandKit.id))
    return [kit_out(k) for k in kits]


@router.post(
    "", status_code=201, response_model=BrandKitOut, responses=errors(401, 403, 422), openapi_extra=US3_10,
    summary="Create a brand kit (Manager only)",
    description="Hashtags are normalised to start with #, and duplicate words and hashtags are dropped.",
)
def create_kit(body: BrandKitIn, db: DB, actor: Actor = Manager):
    kit = BrandKit(workspace_id=actor.workspace_id, name=body.name)
    apply_fields(kit, body)
    db.add(kit)
    db.flush()
    record(db, actor.user, "created brand kit", workspace_id=actor.workspace_id, target=kit.name)
    db.commit()
    return kit_out(kit)


@router.get(
    "/{kit_id}", response_model=BrandKitOut, responses=errors(401, 403, 404), openapi_extra=US3_10,
    summary="One brand kit",
)
def get_kit(kit_id: DatabasePathId, actor: Member, db: DB):
    return kit_out(kit_in_workspace(db, actor, kit_id))


@router.patch(
    "/{kit_id}", response_model=BrandKitOut, responses=errors(401, 403, 404, 422), openapi_extra=US3_10,
    summary="Change a brand kit's guidelines (Manager only)",
    description="Send only the fields to change. The next generation for any campaign using this kit uses the "
                "new guidelines.",
)
def update_kit(kit_id: DatabasePathId, body: BrandFields, db: DB, actor: Actor = Manager):
    kit = kit_in_workspace(db, actor, kit_id)
    changed = apply_fields(kit, body)
    if changed:
        record(db, actor.user, "updated brand kit", workspace_id=actor.workspace_id, target=kit.name,
               comment=", ".join(changed))
        db.commit()
    return kit_out(kit)


@router.delete(
    "/{kit_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404, 409),
    openapi_extra=US3_10,
    summary="Delete a brand kit (Manager only)",
    description="Campaigns that used it keep their content and lose the link. A workspace keeps at least one "
                "brand kit, so deleting the last one is 409.",
)
def delete_kit(kit_id: DatabasePathId, db: DB, actor: Actor = Manager):
    kit = kit_in_workspace(db, actor, kit_id)
    count = db.scalar(select(func.count(BrandKit.id)).where(BrandKit.workspace_id == actor.workspace_id))
    if count == 1:
        raise HTTPException(409, "A workspace needs at least one brand kit")
    keys = [logo.storage_key for logo in kit.logos]
    font_keys = [f.storage_key for f in kit.font_files]
    record(db, actor.user, "deleted brand kit", workspace_id=actor.workspace_id, target=kit.name)
    db.delete(kit)
    db.commit()
    for key in keys:
        logo_store.delete(key)
    for key in font_keys:
        font_store.delete(key)
    return Response(status_code=204)


# ---------- logos ----------


@router.post(
    "/{kit_id}/logos", status_code=201, response_model=LogoOut, responses=errors(401, 403, 404, 409, 413, 415),
    openapi_extra=US3_10,
    summary="Upload a logo file (Manager only)",
    description="PNG, JPEG, WebP or SVG, up to MAX_LOGO_BYTES (2 MB by default). The type is checked from the "
                "file's content, and an SVG with script or links to other files is refused (415). A kit holds at most "
                f"{MAX_LOGOS_PER_KIT} logos (409). Logos are reused exactly as uploaded, never generated.",
)
async def upload_logo(
    kit_id: DatabasePathId,
    db: DB,
    actor: Actor = Manager,
    file: UploadFile = File(description="The logo image"),
    label: str = Form(default="Primary", min_length=1, max_length=80, description='e.g. "Primary", "Monochrome"',
                      json_schema_extra=documented(NOT_BLANK)),
):
    kit = kit_in_workspace(db, actor, kit_id)
    label = label.strip()
    if not label:
        raise HTTPException(422, "Give the logo a label")
    if len(kit.logos) >= MAX_LOGOS_PER_KIT:
        raise HTTPException(409, f"A brand kit holds at most {MAX_LOGOS_PER_KIT} logos; delete one first")
    data = await file.read(settings.max_logo_bytes + 1)
    if len(data) > settings.max_logo_bytes:
        raise HTTPException(413, f"Logos can be at most {settings.max_logo_bytes // 1024} KB")
    content_type = logo_store.detect(data)
    if content_type is None:
        raise HTTPException(415, "Upload a PNG, JPEG, WebP or SVG image")
    if content_type == "image/svg+xml" and not logo_store.svg_is_safe(data):
        raise HTTPException(415, "That SVG contains script or links to other files, which aren't allowed")
    key = logo_store.save(data, content_type)
    try:
        logo = BrandLogo(brand_kit_id=kit.id, label=label, filename=(file.filename or "logo")[:255],
                         content_type=content_type, size_bytes=len(data), storage_key=key)
        db.add(logo)
        record(db, actor.user, "uploaded logo", workspace_id=actor.workspace_id, target=f"{kit.name}: {label}")
        db.commit()
    except Exception:
        db.rollback()
        logo_store.delete(key)  # no database row, so no file either
        raise
    return logo


def _logo(db, actor: Actor, kit_id: int, logo_id: int) -> BrandLogo:
    kit = kit_in_workspace(db, actor, kit_id)
    logo = db.get(BrandLogo, logo_id)
    if logo is None or logo.brand_kit_id != kit.id:
        raise HTTPException(404, "Logo not found")
    return logo


@router.get(
    "/{kit_id}/logos/{logo_id}", response_class=FileResponse, responses=errors(401, 403, 404),
    openapi_extra=US3_10,
    summary="Download a logo file",
)
def download_logo(kit_id: DatabasePathId, logo_id: DatabasePathId, actor: Member, db: DB):
    logo = _logo(db, actor, kit_id, logo_id)
    path = logo_store.path_for(logo.storage_key)
    if not path.is_file():
        raise HTTPException(404, "Logo file is missing")
    return FileResponse(
        path, media_type=logo.content_type, filename=logo.filename,
        # An SVG can contain script; these headers stop a browser from running it.
        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
                 "X-Content-Type-Options": "nosniff"},
    )


@router.delete(
    "/{kit_id}/logos/{logo_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404),
    openapi_extra=US3_10,
    summary="Delete a logo (Manager only)",
)
def delete_logo(kit_id: DatabasePathId, logo_id: DatabasePathId, db: DB, actor: Actor = Manager):
    logo = _logo(db, actor, kit_id, logo_id)
    key = logo.storage_key
    record(db, actor.user, "deleted logo", workspace_id=actor.workspace_id, target=logo.label)
    db.delete(logo)
    db.commit()
    logo_store.delete(key)
    return Response(status_code=204)


# ---------- font files ----------


@router.post(
    "/{kit_id}/fonts", status_code=201, response_model=FontFileOut, responses=errors(401, 403, 404, 409, 413, 415, 422),
    openapi_extra=US3_10,
    summary="Upload a font file (Manager only)",
    description="For a brand font that isn't on Google Fonts. TTF, OTF, WOFF or WOFF2, up to MAX_LOGO_BYTES (2 MB by "
                "default); the type is checked from the file's content (415 otherwise). `family` is the name it's "
                f"picked by in the image editor. A kit holds at most {MAX_FONT_FILES_PER_KIT} font files (409).",
)
async def upload_font(
    kit_id: DatabasePathId,
    db: DB,
    actor: Actor = Manager,
    file: UploadFile = File(description="The font file"),
    family: str = Form(min_length=1, max_length=60, description='The name to pick it by, e.g. "Vibe Display"',
                       json_schema_extra=documented(NOT_BLANK)),
    usage: str = Form(default="", max_length=40, description='"headings", "body", or empty'),
):
    kit = kit_in_workspace(db, actor, kit_id)
    family = " ".join(family.split())
    if not family:
        raise HTTPException(422, "Give the font a name")
    if len(kit.font_files) >= MAX_FONT_FILES_PER_KIT:
        raise HTTPException(409, f"A brand kit holds at most {MAX_FONT_FILES_PER_KIT} font files; delete one first")
    data = await file.read(settings.max_logo_bytes + 1)
    if len(data) > settings.max_logo_bytes:
        raise HTTPException(413, f"Font files can be at most {settings.max_logo_bytes // 1024} KB")
    content_type = font_store.detect(data)
    if content_type is None:
        raise HTTPException(415, "Upload a TTF, OTF, WOFF or WOFF2 font file")
    key = font_store.save(data, content_type)
    try:
        font = BrandFont(brand_kit_id=kit.id, family=family, usage=usage.strip(), filename=(file.filename or "font")[:255],
                         content_type=content_type, size_bytes=len(data), storage_key=key)
        db.add(font)
        record(db, actor.user, "uploaded font", workspace_id=actor.workspace_id, target=f"{kit.name}: {family}")
        db.commit()
    except Exception:
        db.rollback()
        font_store.delete(key)  # no database row, so no file either
        raise
    return font


def _font(db, actor: Actor, kit_id: int, font_id: int) -> BrandFont:
    kit = kit_in_workspace(db, actor, kit_id)
    font = db.get(BrandFont, font_id)
    if font is None or font.brand_kit_id != kit.id:
        raise HTTPException(404, "Font not found")
    return font


@router.get(
    "/{kit_id}/fonts/{font_id}", response_class=FileResponse, responses=errors(401, 403, 404),
    openapi_extra=US3_10,
    summary="Download a font file",
    description="Every member can, so the studio and the image editor can draw with the brand's own fonts.",
)
def download_font(kit_id: DatabasePathId, font_id: DatabasePathId, actor: Member, db: DB):
    font = _font(db, actor, kit_id, font_id)
    path = font_store.path_for(font.storage_key)
    if not path.is_file():
        raise HTTPException(404, "Font file is missing")
    return FileResponse(path, media_type=font.content_type, filename=font.filename,
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=86400"})


@router.delete(
    "/{kit_id}/fonts/{font_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404),
    openapi_extra=US3_10,
    summary="Delete a font file (Manager only)",
)
def delete_font(kit_id: DatabasePathId, font_id: DatabasePathId, db: DB, actor: Actor = Manager):
    font = _font(db, actor, kit_id, font_id)
    key = font.storage_key
    record(db, actor.user, "deleted font", workspace_id=actor.workspace_id, target=font.family)
    db.delete(font)
    db.commit()
    font_store.delete(key)
    return Response(status_code=204)


# ---------- saved corrections (US12) ----------


@router.post(
    "/{kit_id}/corrections", status_code=201, response_model=BrandKitOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US12", "US10"]},
    summary="Save a correction for every later draft of this brand (Manager only)",
    description="For one campaign, creators pin facts in the copilot instead. Saving the same text twice is 409.",
)
def add_correction(kit_id: DatabasePathId, body: CorrectionIn, db: DB, actor: Actor = Manager):
    kit = kit_in_workspace(db, actor, kit_id)
    text = " ".join(body.text.split())
    if text.lower() in {c.text.lower() for c in kit.corrections}:
        raise HTTPException(409, "That correction is already saved")
    kit.corrections.append(BrandCorrection(text=text, created_by_id=actor.id))
    record(db, actor.user, "saved correction", workspace_id=actor.workspace_id, target=kit.name, comment=text)
    db.commit()
    return kit_out(kit)


@router.delete(
    "/{kit_id}/corrections/{correction_id}", response_model=BrandKitOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US12", "US10"]},
    summary="Remove a saved correction (Manager only)",
)
def delete_correction(kit_id: DatabasePathId, correction_id: DatabasePathId, db: DB, actor: Actor = Manager):
    kit = kit_in_workspace(db, actor, kit_id)
    correction = next((c for c in kit.corrections if c.id == correction_id), None)
    if correction is None:
        raise HTTPException(404, "Correction not found")
    kit.corrections.remove(correction)
    record(db, actor.user, "removed correction", workspace_id=actor.workspace_id, target=kit.name,
           comment=correction.text)
    db.commit()
    return kit_out(kit)


# ---------- brand check (US3) ----------


@router.post(
    "/{kit_id}/check", response_model=CheckOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US3", "US7"]},
    summary="Check a text against this brand kit and a channel's limits",
    description="Flags banned words, text over the channel's length limit and too many hashtags. Every member "
                "can check; the same text always gives the same flags.",
)
def check_text(kit_id: DatabasePathId, body: CheckIn, actor: Member, db: DB):
    kit = kit_in_workspace(db, actor, kit_id)
    return CheckOut(flags=brand_check.check(body.text, body.channel, kit))
