"""Social media integrations: configure, store, and test the networks a workspace posts to.

Bluesky, Mastodon, LinkedIn and Facebook post for real once their login is saved (app.services.social).
Instavibe and any other network with an endpoint URL get the post over HTTP; the rest use the built-in
simulator, which records the post as published without sending it anywhere.
"""

from __future__ import annotations

import base64
import struct
import zlib
from datetime import datetime
from typing import Literal

import httpx2
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select

from app.core.deps import DB, Actor, Member, require_roles
from app.core.errors import errors
from app.models import CHANNELS, BrandKit, Workspace, WorkspaceIntegration, utcnow
from app.services import social
from app.services.audit import record

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])
US10 = {"x-user-stories": ["US10"]}
# Bluesky and Mastodon are not channels (no drafts of their own): a post can also go out there when published
INTEGRATION_PLATFORMS = ("instavibe", *CHANNELS, "mastodon")  # Mastodon: an extra place to send any post
Platform = Literal[INTEGRATION_PLATFORMS]  # type: ignore[valid-type]

DEFAULTS = {
    "instavibe": {"name": "Instavibe", "handle": "", "endpoint_url": ""},
    "instagram": {"name": "Instagram", "handle": "", "endpoint_url": ""},
    "linkedin": {"name": "LinkedIn Page", "handle": "", "endpoint_url": ""},
    "facebook": {"name": "Facebook Page", "handle": "", "endpoint_url": ""},
    "blog": {"name": "Company Blog", "handle": "", "endpoint_url": ""},
    "bluesky": {"name": "Bluesky", "handle": "", "endpoint_url": ""},
    "mastodon": {"name": "Mastodon", "handle": "", "endpoint_url": ""},
}
Mode = Literal["live", "app", "simulator"]


class IntegrationOut(BaseModel):
    id: int
    platform: Platform
    name: str
    handle: str
    endpoint_url: str
    account_id: str
    has_api_key: bool
    api_key_hint: str
    connected: bool
    mode: Mode = Field(description="live: posts to the real network; app: posts to the endpoint URL; "
                                   "simulator: recorded as published without sending")
    setup_needed: str = Field(description="What to fill in before this network can post for real, or empty")
    last_tested_at: datetime | None
    last_error: str


class IntegrationIn(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    handle: str | None = Field(default=None, max_length=80)
    endpoint_url: str | None = Field(default=None, max_length=500,
                                     description="Server URL (Mastodon, Bluesky) or base URL of an external app")
    account_id: str | None = Field(default=None, max_length=120,
                                   description="LinkedIn organization id or Facebook Page id to post as")
    api_key: str | None = Field(default=None, max_length=500, description="Bearer token or API key (leave empty to keep existing)")
    clear_api_key: bool = False
    connected: bool | None = None

    @field_validator("endpoint_url")
    @classmethod
    def valid_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().rstrip("/")
        if cleaned and not cleaned.startswith(("http://", "https://")):
            raise ValueError("endpoint_url must start with http:// or https://")
        return cleaned


class IntegrationTestOut(BaseModel):
    ok: bool
    platform: Platform
    status_code: int | None = None
    message: str
    integration: IntegrationOut


class TestPostIn(BaseModel):
    caption: str = Field(default="", max_length=2000, description="Optional test caption to send")


class TestPostOut(BaseModel):
    ok: bool
    platform: Platform
    message: str
    url: str | None = None
    post_id: str | None = None


def _sample_png(palette: list[str] | None = None) -> bytes:
    """Create a lightweight 360x360 brand-gradient PNG for integration test posts."""
    def hex_rgb(code: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
        cleaned = code.strip().lstrip("#")
        if len(cleaned) != 6:
            return fallback
        try:
            return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
        except ValueError:
            return fallback

    colors = palette or ["#6D4AFF", "#FF4FA3"]
    c1 = hex_rgb(colors[0], (109, 74, 255))
    c2 = hex_rgb(colors[1] if len(colors) > 1 else "#FF4FA3", (255, 79, 163))
    w, h = 360, 360
    rows = []
    for y in range(h):
        ty = y / (h - 1)
        row = bytearray([0])
        for x in range(w):
            t = 0.55 * (x / (w - 1)) + 0.45 * ty
            row.extend((
                int(c1[0] * (1 - t) + c2[0] * t),
                int(c1[1] * (1 - t) + c2[1] * t),
                int(c1[2] * (1 - t) + c2[2] * t),
            ))
        rows.append(bytes(row))
    raw = zlib.compress(b"".join(rows), level=6)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")


def _sample_png_data_url(palette: list[str] | None = None) -> str:
    return f"data:image/png;base64,{base64.b64encode(_sample_png(palette)).decode('ascii')}"


def _mask_key(key: str) -> str:
    if not key:
        return ""
    return f"••••{key[-4:]}" if len(key) > 4 else "••••"


def _mode(row: WorkspaceIntegration) -> str:
    if social.is_live(row):
        return "live"
    return "app" if row.endpoint_url and row.platform not in social.LIVE else "simulator"


def _out(row: WorkspaceIntegration) -> IntegrationOut:
    return IntegrationOut(
        id=row.id,
        platform=row.platform,  # type: ignore[arg-type]
        name=row.name,
        handle=row.handle,
        endpoint_url=row.endpoint_url,
        account_id=row.account_id,
        has_api_key=bool(row.api_key),
        api_key_hint=_mask_key(row.api_key),
        connected=row.connected,
        mode=_mode(row),  # type: ignore[arg-type]
        setup_needed=social.missing(row),
        last_tested_at=row.last_tested_at,
        last_error=row.last_error,
    )


def ensure_integrations(db, workspace: Workspace) -> list[WorkspaceIntegration]:
    """Ensure every supported platform has an integration row for this workspace."""
    existing = {
        row.platform: row
        for row in db.scalars(select(WorkspaceIntegration).where(WorkspaceIntegration.workspace_id == workspace.id))
    }
    socials_by_id = {s["id"]: s for s in (workspace.socials or []) if isinstance(s, dict) and "id" in s}
    created = False
    for platform in INTEGRATION_PLATFORMS:
        if platform in existing:
            continue
        social = socials_by_id.get(platform, {})
        meta = DEFAULTS[platform]
        row = WorkspaceIntegration(
            workspace_id=workspace.id,
            platform=platform,
            name=meta["name"],
            handle=str(social.get("handle") or meta["handle"]),
            endpoint_url="",
            api_key="",
            connected=bool(social.get("connected", False)),
        )
        db.add(row)
        existing[platform] = row
        created = True
    if created:
        db.flush()
    return [existing[p] for p in INTEGRATION_PLATFORMS]


def sync_workspace_socials(workspace: Workspace, rows: list[WorkspaceIntegration]) -> None:
    """Keep Workspace.socials flags in sync with WorkspaceIntegration rows."""
    by_platform = {r.platform: r for r in rows}
    updated = []
    seen = set()
    for entry in workspace.socials or []:
        pid = entry.get("id")
        if pid in by_platform:
            r = by_platform[pid]
            updated.append({**entry, "handle": r.handle or entry.get("handle", ""), "connected": r.connected})
            seen.add(pid)
        else:
            updated.append(entry)
    for pid in ("linkedin", "instagram", "facebook"):
        if pid not in seen and pid in by_platform:
            r = by_platform[pid]
            updated.append({"id": pid, "handle": r.handle, "connected": r.connected})
    workspace.socials = updated


@router.get(
    "", response_model=list[IntegrationOut], responses=errors(401, 403), openapi_extra=US10,
    summary="List social media integrations for this workspace",
)
def list_integrations(actor: Member, db: DB):
    rows = ensure_integrations(db, actor.workspace)
    db.commit()
    return [_out(r) for r in rows]


@router.put(
    "/{platform}", response_model=IntegrationOut, responses=errors(401, 403, 422), openapi_extra=US10,
    summary="Configure or toggle a social media integration (Manager only)",
)
def upsert_integration(platform: Platform, body: IntegrationIn, db: DB, actor: Actor = require_roles("manager")):
    rows = ensure_integrations(db, actor.workspace)
    row = next(r for r in rows if r.platform == platform)
    if body.name is not None:
        row.name = body.name.strip() or DEFAULTS[platform]["name"]
    if body.handle is not None:
        row.handle = body.handle.strip()
    if body.endpoint_url is not None:
        row.endpoint_url = body.endpoint_url
    if body.account_id is not None:
        row.account_id = body.account_id.strip()
    if body.clear_api_key:
        row.api_key = ""
    elif body.api_key is not None and body.api_key.strip():
        row.api_key = body.api_key.strip()
    if body.connected is not None:
        row.connected = body.connected
    row.last_error = ""
    sync_workspace_socials(actor.workspace, rows)
    record(db, actor.user, "updated social integration", workspace_id=actor.workspace_id,
           target=f"{platform} ({row.handle or row.name})",
           comment="connected" if row.connected else "disconnected")
    db.commit()
    db.refresh(row)
    return _out(row)


@router.post(
    "/{platform}/test", response_model=IntegrationTestOut, responses=errors(401, 403, 409), openapi_extra=US10,
    summary="Test connection to a configured social integration (Manager only)",
)
def test_integration(platform: Platform, db: DB, actor: Actor = require_roles("manager")):
    rows = ensure_integrations(db, actor.workspace)
    row = next(r for r in rows if r.platform == platform)
    now = utcnow()
    row.last_tested_at = now

    if platform in social.LIVE:
        return _test_live(db, actor, rows, row)

    if not row.endpoint_url:
        row.last_error = "" if row.connected else "No endpoint URL configured (using built-in simulator when connected)."
        db.commit()
        db.refresh(row)
        return IntegrationTestOut(
            ok=row.connected,
            platform=platform,
            message="Built-in simulator is connected and ready." if row.connected else "Add an endpoint URL or connect to test.",
            integration=_out(row),
        )

    headers = {"Authorization": f"Bearer {row.api_key}"} if row.api_key else {}
    health_url = f"{row.endpoint_url.rstrip('/')}/api/health"
    try:
        res = httpx2.get(health_url, headers=headers, timeout=8.0)
    except httpx2.HTTPError as exc:
        row.last_error = f"Connection failed: {type(exc).__name__}"
        db.commit()
        db.refresh(row)
        return IntegrationTestOut(ok=False, platform=platform, message=row.last_error, integration=_out(row))

    if res.status_code != 200:
        row.last_error = f"Endpoint answered HTTP {res.status_code}"
        db.commit()
        db.refresh(row)
        return IntegrationTestOut(
            ok=False, platform=platform, status_code=res.status_code, message=row.last_error, integration=_out(row),
        )

    row.last_error = ""
    row.connected = True
    sync_workspace_socials(actor.workspace, rows)
    db.commit()
    db.refresh(row)
    return IntegrationTestOut(
        ok=True, platform=platform, status_code=200, message=f"Connected to {row.endpoint_url}", integration=_out(row),
    )


def _test_live(db, actor, rows: list[WorkspaceIntegration], row: WorkspaceIntegration) -> IntegrationTestOut:
    """Sign in to the real network with the saved login; a working login also turns the connection on."""
    network = social.NAMES[row.platform]
    if gap := social.missing(row):
        row.last_error = f"{gap}; until then {network} posts go to the simulator."
        ok, message = False, row.last_error
    else:
        try:
            account = social.check(row)
        except social.SocialError as exc:
            row.last_error = str(exc)[:300]
            ok, message = False, row.last_error
        else:
            row.last_error, row.connected = "", True
            ok, message = True, f"Signed in to {network} as {account}"
            sync_workspace_socials(actor.workspace, rows)
    db.commit()
    db.refresh(row)
    return IntegrationTestOut(ok=ok, platform=row.platform, message=message, integration=_out(row))  # type: ignore[arg-type]


@router.post(
    "/{platform}/test-post", response_model=TestPostOut, responses=errors(401, 403, 409), openapi_extra=US10,
    summary="Send a live test post with a generated image to the connected social profile (Manager only)",
)
def send_test_post(platform: Platform, body: TestPostIn, db: DB, actor: Actor = require_roles("manager")):
    rows = ensure_integrations(db, actor.workspace)
    row = next(r for r in rows if r.platform == platform)
    if not row.connected:
        raise HTTPException(409, f"Connect {platform} before sending a test post")

    kit = db.scalar(select(BrandKit).where(BrandKit.workspace_id == actor.workspace_id).order_by(BrandKit.id))
    caption = body.caption.strip() or f"Hello from {actor.workspace.name}! Testing automated publishing to {row.handle or platform}."
    palette = kit.palette if kit else None

    if social.is_live(row):
        return _test_post_live(db, actor, row, caption, palette)

    image_data_url = _sample_png_data_url(palette)

    if not row.endpoint_url:
        record(db, actor.user, "sent test post", workspace_id=actor.workspace_id, target=platform, comment=caption[:200])
        db.commit()
        return TestPostOut(
            ok=True, platform=platform,
            message=f"Simulated test post for {row.handle or platform} (add an Endpoint URL to send over HTTP).",
        )

    url = row.endpoint_url.rstrip("/")
    target_url = f"{url}/api/posts" if platform in ("instavibe", "instagram") else url
    headers = {"Content-Type": "application/json"}
    if row.api_key:
        headers["Authorization"] = f"Bearer {row.api_key}"
        headers["X-API-Key"] = row.api_key
    payload = {
        "caption": caption,
        "text": caption,
        "platform": platform,
        "username": (row.handle or "alex.mercer").lstrip("@"),
        "image_data_url": image_data_url,
    }
    try:
        res = httpx2.post(target_url, json=payload, headers=headers, timeout=12.0)
    except httpx2.HTTPError as exc:
        row.last_error = f"Test post failed: {type(exc).__name__}"
        db.commit()
        return TestPostOut(ok=False, platform=platform, message=row.last_error)

    if res.status_code not in (200, 201):
        detail = res.text[:200]
        try:
            detail = str(res.json().get("error") or res.json().get("detail") or detail)
        except Exception:
            pass
        row.last_error = f"HTTP {res.status_code}: {detail}"
        db.commit()
        return TestPostOut(ok=False, platform=platform, message=row.last_error)

    ext_url: str | None = None
    ext_id: str | None = None
    try:
        data = res.json()
        if isinstance(data, dict):
            ext_url = data.get("url") if isinstance(data.get("url"), str) else None
            ext_id = str(data["id"]) if data.get("id") is not None else None
    except Exception:
        pass

    row.last_error = ""
    row.last_tested_at = utcnow()
    record(db, actor.user, "sent test post", workspace_id=actor.workspace_id,
           target=f"{platform} ({row.handle or row.name})", comment=ext_url or caption[:200])
    db.commit()
    return TestPostOut(
        ok=True,
        platform=platform,
        message=f"Test post published to {row.handle or row.name}",
        url=ext_url,
        post_id=ext_id,
    )


def _test_post_live(db, actor, row: WorkspaceIntegration, caption: str, palette: list[str] | None) -> TestPostOut:
    """Publish the test caption and a small brand-gradient picture to the real network."""
    if gap := social.missing(row):
        raise HTTPException(409, f"{gap} before sending a test post to {social.NAMES[row.platform]}")
    picture = social.Picture(_sample_png(palette), "image/png", alt="A gradient in the brand's colours")
    try:
        posted = social.post(row, caption, picture)
    except social.SocialError as exc:
        row.last_error = str(exc)[:300]
        db.commit()
        return TestPostOut(ok=False, platform=row.platform, message=row.last_error)  # type: ignore[arg-type]
    row.last_error = ""
    record(db, actor.user, "sent test post", workspace_id=actor.workspace_id,
           target=f"{row.platform} ({row.handle or row.name})", comment=posted.url or caption[:200])
    db.commit()
    message = f"Posted to {social.NAMES[row.platform]}" + (f" ({posted.note})" if posted.note else "")
    return TestPostOut(ok=True, platform=row.platform, message=message, url=posted.url,  # type: ignore[arg-type]
                       post_id=posted.post_id)
