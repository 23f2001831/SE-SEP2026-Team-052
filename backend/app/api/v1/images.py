"""Post images: make one with AI, upload one drawn or edited in the browser, pick, remove, download.

Every image is kept as its own numbered row, so the Creator can go back to an earlier one; the post
points at the one it goes out with. Same rules as the post's text: only the campaign's Creator or a
Manager changes it, and only while the post is a draft or sent back, so a reviewer sees exactly the
image that was sent. Anyone in the workspace can download an image.
"""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile

from app.api.v1.generation import _editable_piece, _post
from app.core.config import settings
from app.core.deps import DB, Member, piece_in_workspace
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.models import ContentPiece, PostImage
from app.schemas.images import AiImageIn, AiImageOut, ImageIdeasOut
from app.schemas.review import PostOut
from app.services import file_store, image_critic, image_ideas, images, logo_store
from app.services.audit import record
from app.services.image_critic import ImageCritic, get_image_critic
from app.services.images import ImageRouter, get_images
from app.services.llm import LLMRouter, get_llm

router = APIRouter(prefix="/api/v1", tags=["images"])
Images = Annotated[ImageRouter, Depends(get_images)]
Critic = Annotated[ImageCritic, Depends(get_image_critic)]
LLM = Annotated[LLMRouter, Depends(get_llm)]
MAX_IMAGES_PER_POST = 30  # plenty of tries; keeps a runaway loop from filling the disk


def _add_image(db, piece: ContentPiece, actor, data: bytes, content_type: str, **fields) -> PostImage:
    """Store the file, add the next numbered image and make it the post's image."""
    if len(piece.images) >= MAX_IMAGES_PER_POST:
        raise HTTPException(409, f"A post keeps at most {MAX_IMAGES_PER_POST} images; remove the post and start again")
    number = piece.images[-1].number + 1 if piece.images else 1
    key = images.save(data, content_type)
    image = PostImage(number=number, content_type=content_type, size_bytes=len(data), storage_key=key,
                      created_by_id=actor.id, **fields)
    piece.images.append(image)
    db.flush()
    piece.current_image_id = image.id
    return image


def _image_of(piece: ContentPiece, image_id: int) -> PostImage:
    image = next((i for i in piece.images if i.id == image_id), None)
    if image is None:
        raise HTTPException(404, "That image isn't one of this post's images")
    return image


def _bytes_of(image: PostImage) -> bytes:
    data = images.read(image.storage_key)
    if data is None:
        raise HTTPException(404, "The image file is missing")
    return data


@router.post(
    "/pieces/{piece_id}/images/ai", response_model=AiImageOut, responses=errors(401, 403, 404, 409, 429, 502),
    openapi_extra={"x-user-stories": ["US7"], "x-integrated-apis": ["Cloudflare Workers AI", "Together AI",
                                                                     "OpenRouter images", "Pollinations"]},
    summary="Make the post's image with an AI model and have it checked, or change one",
    description="With `description`, a model draws a new image in the chosen style and brand colours, with no text "
                "in it (put words on with a template). With `change_of` and `change`, that image is changed: a service "
                "that can edit images edits it, the others draw it again from its prompt plus the change. Services "
                "are tried in order; 502 when none answered. Then a vision model scores it 1-5 (matches the post, brand "
                "colours, no text, clean, and for a change whether it was made); below 4 anywhere, it is drawn once "
                "more with the critic's fixes and the better one kept. The verdict and rounds are the image's "
                "`critique`. Each drawing and each check uses one generation (429 when none are left at the start).",
)
def make_ai_image(piece_id: DatabasePathId, body: AiImageIn, actor: Member, db: DB, makers: Images, judge: Critic):
    piece = _editable_piece(db, actor, piece_id)
    campaign = piece.campaign
    size = images.MODEL_SIZES[piece.channel]
    palette = list(campaign.brand_kit.palette) if campaign.brand_kit else []
    if body.change_of is not None:
        base = _image_of(piece, body.change_of)
        asked = (base.critique or {}).get("asked") or base.prompt
        prompt = base.prompt or images.build_prompt("An image for this post", body.style, [], piece.channel)
        checked = image_critic.make_checked(
            db, makers, judge, campaign.workspace, prompt, size, asked=asked, palette=palette, channel=piece.channel,
            base=_bytes_of(base), change=body.change, campaign_id=campaign.id)
    else:
        asked = f"{body.description} ({images.STYLES[body.style]})"
        prompt = images.build_prompt(body.description, body.style, palette, piece.channel)
        checked = image_critic.make_checked(db, makers, judge, campaign.workspace, prompt, size, asked=asked,
                                            palette=palette, channel=piece.channel, campaign_id=campaign.id)
    made = checked.image
    image = _add_image(db, piece, actor, made.data, made.content_type, kind="ai", prompt=checked.prompt,
                       provider=made.provider, model=made.model, critique={**(checked.critique or {}), "asked": asked})
    record(db, actor.user, "made an AI image", workspace_id=actor.workspace_id, piece=piece,
           target=f"image {image.number} by {made.provider}")
    post = _post(db, piece, actor)
    return AiImageOut(post=post, image=post.image,
                      notice="Pollinations made this one without a key, so it may carry a watermark; add a free "
                             "Cloudflare key for clean images" if made.provider == "pollinations"
                             and not settings.image_keys.get("pollinations") else None)


@router.post(
    "/pieces/{piece_id}/images/ideas", response_model=ImageIdeasOut, responses=errors(401, 403, 404, 409, 429, 502),
    openapi_extra={"x-user-stories": ["US7"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Suggest three picture descriptions from the post",
    description="One text call reads the post, the brief and the brand tone and suggests three descriptions for "
                "the image box, from different angles: someone from the audience, the product up close, and a "
                "symbolic scene. Nothing is saved; the creator picks one, can edit it, then makes the image. With no "
                "model, one idea is built from the brief and `notice` says why. Uses one generation when a model "
                "answers.",
)
def suggest_image_ideas(piece_id: DatabasePathId, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    ideas, notice = image_ideas.suggest(db, llm, piece)
    db.commit()  # keeps the call log and the generation used; the post itself doesn't change
    return ImageIdeasOut(ideas=ideas, notice=notice)


@router.post(
    "/pieces/{piece_id}/images", status_code=201, response_model=PostOut,
    responses=errors(401, 403, 404, 409, 413, 415, 422),
    openapi_extra={"x-user-stories": ["US7"]},
    summary="Add an image drawn or edited in the browser",
    description="The studio draws gradients and templates (brand colours, your text, the logo as uploaded), and its "
                "image editor crops, adjusts and adds text to an upload or an earlier image (`edited`). It sends the "
                "finished PNG, JPEG or WebP here; `spec` is the JSON it was made from, so it can be made again. "
                "The type is decided from the file's bytes (415 otherwise); 413 above MAX_IMAGE_BYTES.",
)
async def upload_image(
    piece_id: DatabasePathId,
    actor: Member,
    db: DB,
    kind: Annotated[str, Form(description="'gradient', 'template' or 'edited'", pattern="^(gradient|template|edited)$")],
    file: UploadFile = File(description="The drawn image"),
    spec: Annotated[str, Form(description="The drawing's settings as JSON", max_length=4000)] = "{}",
):
    piece = _editable_piece(db, actor, piece_id)
    if kind not in ("gradient", "template", "edited"):
        raise HTTPException(422, "kind: give 'gradient', 'template' or 'edited'")
    try:
        settings_used = json.loads(spec or "{}")
    except ValueError:
        raise HTTPException(422, "spec: it isn't valid JSON") from None
    if not isinstance(settings_used, dict):
        raise HTTPException(422, "spec: give a JSON object")
    data = await file.read(settings.max_image_bytes + 1)
    if len(data) > settings.max_image_bytes:
        raise HTTPException(413, f"Images can be at most {settings.max_image_bytes // (1024 * 1024)} MB")
    content_type = logo_store.detect(data)
    if content_type not in images.RASTER:
        raise HTTPException(415, "Send a PNG, JPEG or WebP image")
    image = _add_image(db, piece, actor, data, content_type, kind=kind, spec=settings_used)
    record(db, actor.user, f"added a {kind} image", workspace_id=actor.workspace_id, piece=piece,
           target=f"image {image.number}")
    return _post(db, piece, actor)


@router.post(
    "/pieces/{piece_id}/images/{image_id}/use", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US7"]}, summary="Go back to one of the post's earlier images",
)
def use_image(piece_id: DatabasePathId, image_id: DatabasePathId, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    piece.current_image_id = _image_of(piece, image_id).id
    return _post(db, piece, actor)


@router.delete(
    "/pieces/{piece_id}/images/current", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US7"]},
    summary="Send the post without an image",
    description="The post goes out as text only. Its images are kept, so one can be picked again.",
)
def remove_image(piece_id: DatabasePathId, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    piece.current_image_id = None
    return _post(db, piece, actor)


@router.get(
    "/pieces/{piece_id}/images/{image_id}/file", response_class=Response, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US7"]}, summary="Download one of the post's images",
)
def download_image(piece_id: DatabasePathId, image_id: DatabasePathId, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, piece_id)
    image = _image_of(piece, image_id)
    return file_store.download(_bytes_of(image), image.content_type,
                               headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.get(
    "/public/images/{key}", response_class=Response, responses=errors(404),
    openapi_extra={"x-user-stories": [], "x-supporting": True},
    summary="One image, for a network that downloads it (Instagram)",
    description="No sign-in: the link carries a signature that runs out after an hour. Anything else is a 404.",
)
def public_image(key: str, expires: Annotated[int, Query()], sig: Annotated[str, Query(max_length=64)]):
    data = images.read(key) if images.link_is_valid(key, expires, sig) else None
    if data is None:
        raise HTTPException(404, "Not found")
    media_type = next((kind for kind, (ext, _) in logo_store.FORMATS.items() if key.endswith(ext)), "image/jpeg")
    return file_store.download(data, media_type, headers={"X-Content-Type-Options": "nosniff"})
