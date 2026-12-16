"""Post images: AI generation (Cloudflare Workers AI), offline brand-canvas PNG fallback, and disk storage."""

from __future__ import annotations

import base64
import struct
import time
import uuid
import zlib
from pathlib import Path

import httpx2
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ContentPiece, LLMCall
from app.services import logo_store

ALLOWED_IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp")
CHANNEL_DIMS = {
    "instagram": (1080, 1080),
    "linkedin": (1200, 628),
    "facebook": (1200, 628),
    "blog": (1200, 628),
}


def directory() -> Path:
    path = Path(settings.upload_dir) / "posts"
    path.mkdir(parents=True, exist_ok=True)
    return path


def detect_raster(data: bytes) -> str | None:
    """Return PNG/JPEG/WebP mime type from file bytes, or None."""
    kind = logo_store.detect(data)
    return kind if kind in ALLOWED_IMAGE_TYPES else None


def save_bytes(data: bytes, content_type: str) -> str:
    """Store post image bytes under a random key and return the key."""
    ext = logo_store.FORMATS[content_type][0]
    key = uuid.uuid4().hex + ext
    (directory() / key).write_bytes(data)
    return key


def path_for(key: str) -> Path:
    if "/" in key or "\\" in key or key.startswith("."):
        raise ValueError("bad image storage key")
    return directory() / key


def delete_image(key: str | None) -> None:
    if not key:
        return
    try:
        path_for(key).unlink(missing_ok=True)
    except ValueError:
        return


def to_data_url(key: str | None) -> str | None:
    """Read a stored post image as a base64 data URL so external integrations receive the image inline."""
    if not key:
        return None
    try:
        path = path_for(key)
    except ValueError:
        return None
    if not path.is_file():
        return None
    raw = path.read_bytes()
    mime = detect_raster(raw) or "image/png"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def _hex_rgb(code: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    cleaned = code.strip().lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    except ValueError:
        return fallback


def render_brand_png(piece: ContentPiece) -> bytes:
    """Deterministic gradient + accent PNG in pure Python so local/offline image generation always works."""
    width, height = CHANNEL_DIMS.get(piece.channel, (1080, 1080))
    # Render at half-res (or 540x540 / 600x314) for snappy generation, keeping exact aspect ratio.
    w, h = width // 2, height // 2
    palette = (piece.campaign.brand_kit.palette if piece.campaign.brand_kit else None) or [
        "#6D4AFF",
        "#C6FF3D",
        "#FF4FA3",
    ]
    c1 = _hex_rgb(palette[0], (109, 74, 255))
    c2 = _hex_rgb(palette[1] if len(palette) > 1 else "#FF4FA3", (255, 79, 163))
    accent = _hex_rgb(palette[2] if len(palette) > 2 else "#C6FF3D", (198, 255, 61))

    rows: list[bytes] = []
    cx, cy = int(w * 0.78), int(h * 0.24)
    r2 = (min(w, h) * 0.28) ** 2
    for y in range(h):
        ty = y / max(1, h - 1)
        row = bytearray([0])
        for x in range(w):
            tx = x / max(1, w - 1)
            t = 0.55 * tx + 0.45 * ty
            r = int(c1[0] * (1 - t) + c2[0] * t)
            g = int(c1[1] * (1 - t) + c2[1] * t)
            b = int(c1[2] * (1 - t) + c2[2] * t)
            dx, dy = x - cx, y - cy
            d2 = dx * dx + dy * dy
            if d2 < r2:
                blend = 0.35 * (1 - d2 / r2)
                r = int(r * (1 - blend) + accent[0] * blend)
                g = int(g * (1 - blend) + accent[1] * blend)
                b = int(b * (1 - blend) + accent[2] * blend)
            # Subtle inner card frame
            if x in (24, w - 25) and 24 <= y <= h - 25 or y in (24, h - 25) and 24 <= x <= w - 25:
                r = min(255, r + 45)
                g = min(255, g + 45)
                b = min(255, b + 45)
            row.extend((r, g, b))
        rows.append(bytes(row))

    raw_data = zlib.compress(b"".join(rows), level=6)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", raw_data) + chunk(b"IEND", b"")


def build_prompt(piece: ContentPiece, style: str = "") -> str:
    campaign = piece.campaign
    body = (piece.current_version.body if piece.current_version else "") or campaign.brief
    palette = ", ".join((campaign.brand_kit.palette if campaign.brand_kit else []) or [])
    parts = [
        f"Editorial social media visual for {piece.channel}",
        f"Topic: {campaign.title}",
        f"Context: {body[:240]}",
    ]
    if palette:
        parts.append(f"Brand palette: {palette}")
    if style.strip():
        parts.append(f"Style: {style.strip()}")
    parts.append("Clean composition, high contrast, no gibberish text")
    return ". ".join(parts)


def call_cloudflare(db: Session, piece: ContentPiece, style: str = "") -> tuple[bytes, str] | None:
    """Generate an image with Cloudflare Workers AI when configured; return None when keys are missing."""
    account_id = settings.cloudflare_account_id
    api_token = settings.cloudflare_api_token
    if not account_id or not api_token:
        return None

    workspace = piece.campaign.workspace
    if workspace.generations_used >= workspace.generation_quota:
        raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")

    width, height = CHANNEL_DIMS.get(piece.channel, (1080, 1080))
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{settings.cloudflare_image_model}"
    started = time.monotonic()
    try:
        res = httpx2.post(
            url,
            headers={"Authorization": f"Bearer {api_token}"},
            json={"prompt": build_prompt(piece, style), "width": width, "height": height, "num_steps": 4},
            timeout=max(settings.llm_timeout_seconds, 45),
        )
    except httpx2.HTTPError as exc:
        db.add(LLMCall(
            workspace_id=workspace.id, campaign_id=piece.campaign_id, purpose="image",
            provider="cloudflare", model=settings.cloudflare_image_model,
            latency_ms=int((time.monotonic() - started) * 1000), success=False, error=str(exc)[:500],
        ))
        raise HTTPException(502, f"Image provider failed: {type(exc).__name__}") from exc

    if res.status_code in (401, 403):
        db.add(LLMCall(
            workspace_id=workspace.id, campaign_id=piece.campaign_id, purpose="image",
            provider="cloudflare", model=settings.cloudflare_image_model,
            latency_ms=int((time.monotonic() - started) * 1000), success=False,
            error=f"HTTP {res.status_code}",
        ))
        raise HTTPException(503, "Cloudflare image generation is not authorized (check Workers AI token)")

    if res.status_code != 200:
        db.add(LLMCall(
            workspace_id=workspace.id, campaign_id=piece.campaign_id, purpose="image",
            provider="cloudflare", model=settings.cloudflare_image_model,
            latency_ms=int((time.monotonic() - started) * 1000), success=False,
            error=f"HTTP {res.status_code}",
        ))
        raise HTTPException(502, f"Image provider answered {res.status_code}")

    data = res.content
    ctype = detect_raster(data)
    if ctype is None:
        # Cloudflare sometimes wraps base64 inside JSON {"result": {"image": "..."}}
        try:
            payload = res.json()
            b64 = (payload.get("result") or {}).get("image")
            if isinstance(b64, str):
                data = base64.b64decode(b64)
                ctype = detect_raster(data)
        except Exception:
            ctype = None
    if ctype is None:
        raise HTTPException(502, "Image provider returned an unrecognized format")

    workspace.generations_used += 1
    db.add(LLMCall(
        workspace_id=workspace.id, campaign_id=piece.campaign_id, purpose="image",
        provider="cloudflare", model=settings.cloudflare_image_model,
        latency_ms=int((time.monotonic() - started) * 1000), success=True,
    ))
    return data, ctype


def generate_for_piece(db: Session, piece: ContentPiece, style: str = "") -> tuple[bytes, str, str | None]:
    """Generate a post image via Cloudflare if configured, else a brand-palette PNG fallback."""
    cloud = call_cloudflare(db, piece, style)
    if cloud is not None:
        data, ctype = cloud
        return data, ctype, None

    data = render_brand_png(piece)
    db.add(LLMCall(
        workspace_id=piece.campaign.workspace_id, campaign_id=piece.campaign_id, purpose="image",
        provider="offline", model="brand-canvas", latency_ms=5, fallback_used=True, success=True,
    ))
    return data, "image/png", "Generated with the offline brand-canvas renderer (set CLOUDFLARE_* keys for AI photos)."
