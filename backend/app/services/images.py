"""Post images: the AI image services, the prompt they get, and the files on disk.

Three ways to make a post image; only the first needs a service:
- "ai": a model draws it from a description. Services are tried in order (settings.image_providers):
  Cloudflare Workers AI (free daily allowance), Together AI, OpenRouter (paid; the only one here that
  can change an existing image), then Pollinations (works with no key, adds a watermark).
- "gradient" and "template": drawn in the browser from the brand colours and uploaded as a PNG.

A service that refuses a description as unsafe stops the attempt: the next, possibly less strict, service
is not asked, and the creator is told to describe something else.

Words never come from the image model (they come out garbled), so every prompt asks for clean, unmarked
surfaces; headlines go on with a template. Free models only draw what is spelled out, so the prompt names the
brand colours in words ("violet", not "#7C5CFF") and says where the empty space goes for the channel's shape. Every attempt is logged like a text call (purpose "image") and a
made image uses one of the workspace's generations.
"""

from __future__ import annotations

import base64
import colorsys
import hashlib
import hmac
import io
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import quote

import httpx2
from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LLMCall, Workspace
from app.services import file_store, logo_store

logger = logging.getLogger(__name__)

# The size a post's image is drawn at for each channel, and the near-1-megapixel size asked of a model
POST_SIZES = {"linkedin": (1200, 627), "facebook": (1200, 630), "instagram": (1080, 1080), "blog": (1600, 900),
              "bluesky": (1200, 675)}
MODEL_SIZES = {"linkedin": (1216, 640), "facebook": (1216, 640), "instagram": (1024, 1024), "blog": (1344, 768),
               "bluesky": (1344, 768)}

STYLES = {
    "photo": "a realistic photograph with natural light",
    "illustration": "a clean, flat vector illustration",
    "3d": "a soft, colourful 3D render",
    "minimal": "minimal and abstract, with plenty of empty space",
}
NO_TEXT = "No text, letters, numbers, logos or watermarks anywhere in the image."
# Said positively: FLUX has no "negative prompt", and naming words ("no text") can make them appear.
CLEAN = "Clean, unmarked surfaces and plain backgrounds."
# Where the headline's empty space goes, by the shape of the channel's image
LAYOUTS = {
    "instagram": "Square frame, the subject in the lower half, plain open space across the top third.",
    "linkedin": "Wide frame, the subject on the right, plain open space on the left.",
    "facebook": "Wide frame, the subject on the right, plain open space on the left.",
    "blog": "Wide frame, the subject on the right, plain open space on the left.",
    "bluesky": "Wide frame, the subject on the right, plain open space on the left.",
}
CHECK_SIZE = 512  # the longest side of the copy the image critic sees: enough to judge, far fewer vision tokens
RASTER = ("image/png", "image/jpeg", "image/webp")  # what a post image may be (never SVG)


class ImageError(Exception):
    """A service failed to make an image; the next one is tried."""


class ContentRefused(ImageError):
    """A service refused the description as unsafe content; no other service is tried."""


# How services word a safety refusal, e.g. Cloudflare's "Input prompt contains NSFW content" (code 8007)
UNSAFE_MARKERS = ("nsfw", "unsafe", "safety", "content policy", "moderation", "flagged")
REFUSED_MESSAGE = ("The image service refused this description as unsafe content, so no image was made. "
                   "Describe something else.")


def refused(text: str) -> bool:
    """Whether a service's error says it refused the content."""
    lowered = text.lower()
    return any(marker in lowered for marker in UNSAFE_MARKERS)


@dataclass
class MadeImage:
    data: bytes
    content_type: str
    provider: str
    model: str


class ImageProvider(Protocol):
    name: str
    model: str
    can_change: bool  # can it change an existing image, rather than only draw a new one?

    def make(self, prompt: str, width: int, height: int, base: bytes | None) -> MadeImage: ...


def _checked(provider: ImageProvider, data: bytes) -> MadeImage:
    """The bytes as an image, if they really are a PNG, JPEG or WebP (decided from the bytes, not the claim)."""
    content_type = logo_store.detect(data)
    if content_type not in RASTER:
        raise ImageError(f"{provider.name} sent something that isn't an image")
    return MadeImage(data, content_type, provider.name, provider.model)


class _Http:
    """What every service shares: a name, a model and an HTTP client with the image timeout."""

    can_change = False

    def __init__(self, name: str, model: str, key: str, client: httpx2.Client | None = None):
        self.name, self.model, self._key = name, model, key
        self._client = client or httpx2.Client(timeout=settings.image_timeout_seconds, follow_redirects=True)

    def _send(self, method: str, url: str, **kwargs) -> httpx2.Response:
        try:
            res = self._client.request(method, url, **kwargs)
        except httpx2.HTTPError as exc:
            raise ImageError(f"{self.name}: {type(exc).__name__}") from exc
        if res.status_code != 200:
            error = ContentRefused if res.status_code in (400, 403, 422) and refused(res.text) else ImageError
            raise error(f"{self.name} answered {res.status_code}: {res.text[:160]}")
        return res

    def _json(self, res: httpx2.Response) -> dict:
        try:
            return res.json()
        except ValueError as exc:
            raise ImageError(f"{self.name} sent an unexpected response") from exc


class Cloudflare(_Http):
    """Cloudflare Workers AI, FLUX.1 schnell by default: free up to a daily allowance."""

    def __init__(self, account_id: str, key: str, model: str, client: httpx2.Client | None = None):
        super().__init__("cloudflare", model, key, client)
        self._url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"

    def make(self, prompt, width, height, base):
        # FLUX schnell on Cloudflare takes no size (it answers 400 for one) and draws a square;
        # the studio crops it to the channel's shape. Other Cloudflare models take a size.
        body = {"prompt": prompt, "steps": 4}
        if "flux-1-schnell" not in self.model:
            body |= {"width": width, "height": height}
        res = self._send("POST", self._url, headers={"Authorization": f"Bearer {self._key}"}, json=body)
        if res.headers.get("content-type", "").startswith("image/"):  # some models send the image itself
            return _checked(self, res.content)
        try:
            return _checked(self, base64.b64decode(self._json(res)["result"]["image"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ImageError("cloudflare sent an unexpected response") from exc


class Together(_Http):
    """Together AI's image endpoint (FLUX.1 schnell; its free variant may not last)."""

    def make(self, prompt, width, height, base):
        res = self._send("POST", "https://api.together.xyz/v1/images/generations",
                         headers={"Authorization": f"Bearer {self._key}"},
                         json={"model": self.model, "prompt": prompt, "width": width, "height": height,
                               "steps": 4, "n": 1, "response_format": "base64"})
        try:
            return _checked(self, base64.b64decode(self._json(res)["data"][0]["b64_json"]))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ImageError("together sent an unexpected response") from exc


class OpenRouterImages(_Http):
    """An OpenRouter image model (Gemini 'Nano Banana', GPT Image): paid, and it can change a given image."""

    can_change = True

    def make(self, prompt, width, height, base):
        content: list[dict] = [{"type": "text", "text": prompt}]
        if base is not None:
            data_url = f"data:{logo_store.detect(base)};base64,{base64.b64encode(base).decode()}"
            content.append({"type": "image_url", "image_url": {"url": data_url}})
        res = self._send("POST", "https://openrouter.ai/api/v1/chat/completions",
                         headers={"Authorization": f"Bearer {self._key}"},
                         json={"model": self.model, "modalities": ["image", "text"],
                               "messages": [{"role": "user", "content": content}],
                               "image_config": {"aspect_ratio": "1:1" if width == height else "16:9"}})
        try:
            url = self._json(res)["choices"][0]["message"]["images"][0]["image_url"]["url"]
            return _checked(self, base64.b64decode(url.split(",", 1)[1]))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ImageError("openrouter sent no image") from exc


class Pollinations(_Http):
    """Pollinations: works with no key (rate-limited, watermarked); a free key removes both."""

    def make(self, prompt, width, height, base):
        query = {"width": width, "height": height, "model": self.model, "nologo": "true"}
        if self._key:
            res = self._send("GET", f"https://gen.pollinations.ai/image/{quote(prompt)}", params=query,
                             headers={"Authorization": f"Bearer {self._key}"})
        else:
            res = self._send("GET", f"https://image.pollinations.ai/prompt/{quote(prompt)}", params=query)
        return _checked(self, res.content)


def build_providers() -> list[ImageProvider]:
    """The services in settings.image_providers order that have what they need to run."""
    keys, models = settings.image_keys, settings.image_models
    made: dict[str, ImageProvider] = {}
    if keys.get("cloudflare") and settings.cloudflare_account_id:
        made["cloudflare"] = Cloudflare(settings.cloudflare_account_id, keys["cloudflare"], models["cloudflare"])
    if keys.get("together"):
        made["together"] = Together("together", models["together"], keys["together"])
    if keys.get("openrouter") and models.get("openrouter"):
        made["openrouter"] = OpenRouterImages("openrouter", models["openrouter"], keys["openrouter"])
    made["pollinations"] = Pollinations("pollinations", models.get("pollinations") or "flux",
                                        keys.get("pollinations", ""))
    return [made[name] for name in settings.image_providers if name in made]


class ImageRouter:
    """Asks each service in turn until one makes the image, logging every attempt."""

    def __init__(self, providers: list[ImageProvider]):
        self.providers = providers

    def make(self, db: Session, workspace: Workspace, prompt: str, size: tuple[int, int], *,
             base: bytes | None = None, change: str = "", campaign_id: int | None = None) -> MadeImage:
        """A new image from ``prompt``; with ``base`` and ``change``, that image changed as asked.

        A service that can change images gets the old one and the change; the others draw anew from
        the prompt with the change added, so the result keeps the idea but not every detail.
        """
        if workspace.generations_used >= workspace.generation_quota:
            raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")
        failures = []
        for provider in self.providers:
            edits = base is not None and provider.can_change
            if edits:
                ask = f"Change this image: {change}. Keep everything else the same. {NO_TEXT}"
            else:
                ask = f"{prompt} Change: {change}." if change else prompt
            started = time.monotonic()
            try:
                made = provider.make(ask, *size, base if edits else None)
            except ImageError as exc:
                failures.append(str(exc))
                logger.warning("image service failed: %s", exc)
                db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose="image",
                               provider=provider.name, model=provider.model, latency_ms=_ms(started),
                               fallback_used=len(failures) > 1, success=False, error=str(exc)[:500]))
                if isinstance(exc, ContentRefused):  # stop: no other, possibly less strict, service is asked
                    raise HTTPException(422, REFUSED_MESSAGE) from exc
                continue
            db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose="image",
                           provider=provider.name, model=provider.model, latency_ms=_ms(started),
                           fallback_used=bool(failures), success=True))
            workspace.generations_used += 1
            return made
        reasons = "; ".join(f[:120] for f in failures)  # e.g. "pollinations answered 402: ... 1 image every 45 seconds"
        raise HTTPException(502, "No image service could make the image; try again, or use a gradient or template"
                                 + (f". What the services said: {reasons}" if reasons else ""))


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


router = ImageRouter(build_providers())


def get_images() -> ImageRouter:
    """FastAPI dependency, so tests can swap in their own services."""
    return router


def build_prompt(description: str, style: str, palette: list[str], channel: str) -> str:
    """What the model is asked for, most important first (FLUX weights the start most): the description, where
    the empty space goes, the style, the brand colours by name, and clean surfaces."""
    names = colour_names(palette)
    colours = f" Colour accents of {_and(names)}." if names else ""
    return (f"{description.strip().rstrip('.')}. {LAYOUTS[channel]} Drawn as {STYLES[style]}.{colours} {CLEAN}")


# Hue ranges (degrees on the colour wheel) and the plain name an image model understands
HUES = [(15, "red"), (40, "orange"), (65, "yellow"), (90, "lime green"), (150, "green"), (185, "teal"),
        (210, "sky blue"), (250, "blue"), (285, "violet"), (315, "purple"), (345, "pink"), (360, "red")]


def colour_name(hex_code: str) -> str | None:
    """A colour code such as #7C5CFF as words ("violet"), with "dark" or "pale" for very dark or light shades.
    None for something that isn't a #RRGGBB code."""
    code = hex_code.strip().lstrip("#")
    if len(code) != 6:
        return None
    try:
        r, g, b = (int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return None
    hue, light, _ = colorsys.rgb_to_hls(r, g, b)
    if max(r, g, b) - min(r, g, b) < 0.12:  # the channels are nearly equal: a grey, black, white or cream
        return "black" if light < 0.2 else "white" if light > 0.85 else "grey"
    name = next(label for limit, label in HUES if hue * 360 < limit)
    if light > 0.8:
        return "pink" if name == "red" else f"pale {name}"
    return f"dark {name}" if light < 0.3 else name


def colour_names(palette: list[str]) -> list[str]:
    """The first four brand colours as words, without repeats."""
    names = [n for n in (colour_name(c) for c in palette[:4]) if n]
    return list(dict.fromkeys(names))


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def small_copy(image: MadeImage) -> MadeImage:
    """A JPEG at most CHECK_SIZE px on its longest side, for the image critic. The image as it is if it's already
    small or can't be read."""
    try:
        with Image.open(io.BytesIO(image.data)) as picture:
            if max(picture.size) <= CHECK_SIZE:
                return image
            picture.thumbnail((CHECK_SIZE, CHECK_SIZE))
            out = io.BytesIO()
            picture.convert("RGB").save(out, "JPEG", quality=85)
    except (UnidentifiedImageError, OSError, ValueError):
        return image
    return MadeImage(out.getvalue(), "image/jpeg", image.provider, image.model)


# ---------- files (like logos: random names, type decided from the bytes; kept by file_store) ----------

FOLDER = "post-images"


def save(data: bytes, content_type: str) -> str:
    key = uuid.uuid4().hex + logo_store.FORMATS[content_type][0]
    file_store.save(FOLDER, key, data, content_type)
    return key


def read(key: str) -> bytes | None:
    return file_store.read(FOLDER, key)


def delete(key: str) -> None:
    file_store.delete(FOLDER, key)


# ---------- a public link to one image (Instagram downloads the picture instead of receiving it) ----------

PUBLIC_LINK_SECONDS = 3600


def _signature(key: str, expires: int) -> str:
    message = f"{key}:{expires}".encode()
    return hmac.new(settings.secret_key.encode(), message, hashlib.sha256).hexdigest()


def public_url(key: str) -> str:
    """A link anyone can open for the next hour, and nothing else: signed with the server's secret."""
    expires = int(time.time()) + PUBLIC_LINK_SECONDS
    return f"{settings.public_base_url}/api/v1/public/images/{key}?expires={expires}&sig={_signature(key, expires)}"


def link_is_valid(key: str, expires: int, sig: str) -> bool:
    return expires >= time.time() and hmac.compare_digest(sig, _signature(key, expires))
