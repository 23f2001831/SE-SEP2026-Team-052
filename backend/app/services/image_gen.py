"""Post images from Cloudflare Workers AI (FLUX.1 schnell by default).

The prompt is built from the campaign's brief and the post's current text, so
the picture matches the copy. The image comes back as base64 JPEG; it is stored
under UPLOAD_DIR/images with a random name, like brand-kit logos. Every attempt
is logged to llm_calls (purpose "image") and a success uses one of the
workspace's generations.
"""

from __future__ import annotations

import base64
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import httpx2
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Campaign, LLMCall, Workspace

CLOUDFLARE_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
PROMPT_LIMIT = 2000  # FLUX.1 schnell accepts at most 2048 characters
STEPS = 4  # schnell's quality/speed sweet spot; its maximum is 8

# Shape of the picture each channel uses, written into the prompt (schnell itself always returns a square).
CHANNEL_LOOK = {
    "instagram": "square social media post image",
    "linkedin": "professional landscape banner for LinkedIn",
    "facebook": "landscape social media post image",
    "x": "wide landscape image for a post on X",
    "blog": "wide blog header image",
    "email": "wide email newsletter header image",
}


class ImageError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


@dataclass
class GeneratedImage:
    data: bytes
    model: str


class CloudflareImageProvider:
    name = "cloudflare"

    def __init__(self, account_id: str, api_token: str, model: str, client: httpx2.Client | None = None):
        self.model = model
        self._url = CLOUDFLARE_URL.format(account=account_id, model=model)
        self._token = api_token
        self._client = client or httpx2.Client(timeout=settings.image_timeout_seconds)

    def generate(self, prompt: str) -> GeneratedImage:
        try:
            res = self._client.post(self._url, json={"prompt": prompt[:PROMPT_LIMIT], "steps": STEPS},
                                    headers={"Authorization": f"Bearer {self._token}"})
        except httpx2.HTTPError as exc:
            raise ImageError(f"cloudflare: {type(exc).__name__}") from exc
        if res.status_code != 200:
            raise ImageError(f"cloudflare answered {res.status_code}", status=res.status_code)
        try:
            data = base64.b64decode(res.json()["result"]["image"], validate=True)
        except (ValueError, KeyError, TypeError) as exc:
            raise ImageError("cloudflare sent an unexpected response") from exc
        if not data.startswith((b"\xff\xd8\xff", b"\x89PNG")):
            raise ImageError("cloudflare sent something that is not an image")
        return GeneratedImage(data=data, model=self.model)


def build_prompt(campaign: Campaign, channel: str, body: str, extra: str = "") -> str:
    core = campaign.core_message or {}
    parts = [
        f"{CHANNEL_LOOK.get(channel, 'social media post image')} for a marketing campaign.",
        f"Campaign: {campaign.title}. {campaign.brief}".strip(),
        f"Audience: {campaign.audience}." if campaign.audience else "",
        f"Headline idea: {core.get('headline')}." if core.get("headline") else "",
        f"Post text: {body}" if body else "",
        f"Style notes: {extra}." if extra else "",
        "Vivid, modern, high quality photography or illustration. No text, letters or logos in the image.",
    ]
    return " ".join(p for p in parts if p)


class ImageGenerator:
    def __init__(self, provider: CloudflareImageProvider | None):
        self.provider = provider

    @classmethod
    def from_settings(cls) -> ImageGenerator:
        if settings.cloudflare_account_id and settings.cloudflare_api_token:
            return cls(CloudflareImageProvider(settings.cloudflare_account_id, settings.cloudflare_api_token,
                                               settings.image_model))
        return cls(None)

    def generate(self, db: Session, workspace: Workspace, prompt: str, *, campaign_id: int | None) -> bytes:
        """The image's bytes. 503 when not set up, 429 when the quota is used up, 502 when the provider fails."""
        if self.provider is None:
            raise HTTPException(503, "Image generation is not set up: add CLOUDFLARE_ACCOUNT_ID and "
                                     "CLOUDFLARE_API_TOKEN to backend/.env")
        if workspace.generations_used >= workspace.generation_quota:
            raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")
        started = time.monotonic()
        try:
            image = self.provider.generate(prompt)
        except ImageError as exc:
            db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose="image",
                           provider=self.provider.name, model=self.provider.model, latency_ms=_ms(started),
                           success=False, error=str(exc)[:500]))
            db.commit()
            if exc.status in (401, 403):
                raise HTTPException(503, "Image generation is not set up: Cloudflare refused CLOUDFLARE_API_TOKEN "
                                         "(it needs the Workers AI permission)") from exc
            raise HTTPException(502, "The image service could not make a picture; try again shortly") from exc
        db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose="image",
                       provider=self.provider.name, model=image.model, latency_ms=_ms(started), success=True))
        workspace.generations_used += 1
        return image.data


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


# ---------- files ----------


def directory() -> Path:
    path = Path(settings.upload_dir) / "images"
    path.mkdir(parents=True, exist_ok=True)
    return path


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # a 1080x1080 PNG from the studio's visual editor is well under this


def suffix(data: bytes) -> str | None:
    """".png" or ".jpg" from the file's first bytes; None for anything else."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    return None


def media_type(data_or_suffix: bytes | str) -> str:
    kind = data_or_suffix if isinstance(data_or_suffix, str) else suffix(data_or_suffix)
    return "image/png" if kind == ".png" else "image/jpeg"


def save(data: bytes) -> str:
    key = uuid.uuid4().hex + (suffix(data) or ".jpg")
    (directory() / key).write_bytes(data)
    return key


def path_for(key: str) -> Path:
    if "/" in key or "\\" in key or key.startswith("."):
        raise ValueError("bad storage key")
    return directory() / key


def delete(key: str) -> None:
    path_for(key).unlink(missing_ok=True)


generator = ImageGenerator.from_settings()


def get_image_generator() -> ImageGenerator:
    """FastAPI dependency, so tests can swap in their own generator."""
    return generator
