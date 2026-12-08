"""Generating posts and changing them in the studio (US2, US4, US5, US6, US7, US8).

POST /campaigns/{id}/generate writes the core message, then three options for
each channel (app/services/generation.py does the writing). Then, for one post:
select an option, edit the text, refine it, regenerate it, or send it for review.

Rules, the same as the demo the frontend was built against:
- Only the campaign's Creator or a Manager can do these (403 otherwise).
- Only drafts and posts sent back (changes requested, rejected) can change;
  a post in review, approved, scheduled or published is locked (409).
- Every change makes a new immutable version, so nothing is ever overwritten.
- A post sent back must change before it goes back to review (409).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.v1.campaigns import brief_check, campaign_out
from app.api.v1.review import ACTION_OF_VERB, posts_out
from app.core.deps import DB, Actor, Member, campaign_in_workspace, can_edit_campaign, piece_in_workspace
from app.core.errors import errors
from app.models import AuditLog, Campaign, ContentPiece, ContentVersion, utcnow
from app.schemas.campaigns import CampaignOut, preview
from app.schemas.generation import EditIn, ImageIn, RefineIn, RegenerateIn, SelectIn
from app.schemas.review import PostOut
from app.services import generation, image_gen, notify
from app.services.audit import record
from app.services.llm import LLMRouter, get_llm

router = APIRouter(prefix="/api/v1", tags=["generation"])
LLM = Annotated[LLMRouter, Depends(get_llm)]
Images = Annotated[image_gen.ImageGenerator, Depends(image_gen.get_image_generator)]
EDITABLE = ("draft", "changes_requested", "rejected")
CALLS_PER_GENERATION = 2  # stage 1 and stage 2


# ---------- helpers ----------


def _editable_campaign(db, actor: Actor, campaign_id: int) -> Campaign:
    campaign = campaign_in_workspace(db, actor, campaign_id)
    if not can_edit_campaign(actor, campaign):
        raise HTTPException(403, "Only the campaign's Creator or a Manager can generate drafts")
    return campaign


def _editable_piece(db, actor: Actor, piece_id: int) -> ContentPiece:
    piece = piece_in_workspace(db, actor, piece_id)
    if not can_edit_campaign(actor, piece.campaign):
        raise HTTPException(403, "Only the campaign's Creator or a Manager can change its posts")
    if piece.status not in EDITABLE:
        raise HTTPException(409, f"Only drafts and posts sent back can change (status={piece.status})")
    return piece


def _add_version(db, piece: ContentPiece, body: str, note: str, actor: Actor) -> ContentVersion:
    """Add the next version and make it the current one."""
    number = piece.versions[-1].number + 1 if piece.versions else 1
    version = ContentVersion(number=number, body=body, note=note, created_by_id=actor.id,
                             core_message=piece.campaign.core_message)
    piece.versions.append(version)
    db.flush()  # gives the version its id
    piece.current_version = version
    return version


def _post(db, piece: ContentPiece) -> PostOut:
    db.commit()
    return posts_out(db, [piece])[0]


def _current_body(piece: ContentPiece) -> str:
    return piece.current_version.body if piece.current_version else ""


# ---------- generating drafts for a campaign ----------


@router.post(
    "/campaigns/{campaign_id}/generate", response_model=CampaignOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US2", "US6", "US7"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Generate the core message, then three options for each channel",
    description="Needs a complete brief (422 lists what is missing). New channels get a draft; drafts and posts "
                "sent back get new options and a new version; posts in review or later are left alone. "
                "Uses two of the workspace's generations (429 when they run out).",
)
def generate(campaign_id: int, actor: Member, db: DB, llm: LLM):
    campaign = _editable_campaign(db, actor, campaign_id)
    draft_posts(db, llm, actor, campaign)
    db.commit()
    return campaign_out(db, campaign, actor)


def draft_posts(db, llm: LLMRouter, actor: Actor, campaign: Campaign, channels: list[str] | None = None,
                request: str = "") -> list[ContentPiece]:
    """Write drafts for the campaign's channels (or just ``channels``); the copilot uses this too.

    422 when the brief isn't complete, 429 when the quota is too low, 409 when no channel can change.
    ``request`` is the creator's own words (from the copilot), which the options must follow.
    """
    check = brief_check(campaign)
    if not check.ready:
        raise HTTPException(422, " ".join(m for m in check.messages if m.startswith("Add ")))
    workspace = campaign.workspace
    if workspace.generation_quota - workspace.generations_used < CALLS_PER_GENERATION:
        raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")

    # For each channel: redraft its first editable post, or make a post if the channel has none yet.
    # A channel whose posts are all in review or later is left alone.
    targets: dict[str, ContentPiece | None] = {}
    for channel in channels or campaign.channels:
        posts = [p for p in campaign.pieces if p.channel == channel]
        editable = next((p for p in posts if p.status in EDITABLE), None)
        if editable or not posts:
            targets[channel] = editable
    if not targets:
        raise HTTPException(409, "Every channel's post is in review or later, so there is nothing to redraft")

    campaign.core_message = generation.core_message(db, llm, campaign)
    options = generation.channel_options(db, llm, campaign, list(targets), campaign.core_message, feedback=request)
    touched = []
    for channel, piece in targets.items():
        if piece is None:
            piece = ContentPiece(channel=channel, status="draft")
            campaign.pieces.append(piece)
            note, verb = "option 1", "drafted"
        else:
            note, verb = "regenerated", "regenerated"
        piece.options, piece.selected_option = options[channel], 0
        version = _add_version(db, piece, options[channel][0], note, actor)
        record(db, actor.user, verb, workspace_id=actor.workspace_id, target=preview(version.body), piece=piece,
               version=version, to_status=piece.status)
        touched.append(piece)
    return touched


# ---------- changing one post ----------


@router.post(
    "/pieces/{piece_id}/select", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US2"]}, summary="Use one of the post's generated options",
)
def select_option(piece_id: int, body: SelectIn, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    if body.option >= len(piece.options):
        raise HTTPException(422, f"This post has {len(piece.options)} options")
    piece.selected_option = body.option
    _add_version(db, piece, piece.options[body.option], f"option {body.option + 1}", actor)
    return _post(db, piece)


@router.post(
    "/pieces/{piece_id}/edit", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US4"]}, summary="Edit the post's text (a new version)",
    description="Sending the same text as the current version changes nothing.",
)
def edit(piece_id: int, body: EditIn, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    if body.body != _current_body(piece):
        _add_version(db, piece, body.body, "edited", actor)
    return _post(db, piece)


@router.post(
    "/pieces/{piece_id}/suggestions/{comment_id}/apply", response_model=PostOut,
    responses=errors(401, 403, 404, 409), openapi_extra={"x-user-stories": ["US9", "US4"]},
    summary="Apply a reviewer's suggested edit as a new version",
    description="Saves the suggestion's text as the post's next version and marks it applied; the suggester is "
                "told. Only drafts and posts sent back can change (409 otherwise). A suggestion applies once (409).",
)
def apply_suggestion(piece_id: int, comment_id: int, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    comment = next((c for c in piece.comments if c.id == comment_id and c.suggestion), None)
    if comment is None:
        raise HTTPException(404, "This post has no suggested edit with that id")
    if comment.applied_in is not None:
        raise HTTPException(409, f"That suggestion is already applied, in v{comment.applied_in}")
    by = comment.author.email if comment.author else "a reviewer"
    version = _add_version(db, piece, comment.suggestion, f"applied {by}'s suggestion", actor)
    comment.applied_in = version.number
    record(db, actor.user, "applied a suggestion to", workspace_id=actor.workspace_id,
           target=preview(comment.suggestion), piece=piece, version=version, comment=f"suggested by {by}")
    notify.send(db, [comment.author_id], f"{actor.email} applied your suggested edit to the {notify.post_name(piece)}",
                notify.post_link(piece), skip=actor.id)
    return _post(db, piece)


@router.post(
    "/pieces/{piece_id}/refine", response_model=PostOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US5"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Rewrite the post one way: shorter, punchier, more formal or with a stat",
)
def refine(piece_id: int, body: RefineIn, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    text, note = generation.refine(db, llm, piece.campaign, piece.channel, _current_body(piece), body.kind)
    _add_version(db, piece, text, note, actor)
    return _post(db, piece)


@router.post(
    "/pieces/{piece_id}/regenerate", response_model=PostOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US5"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="New options for this post only, optionally following feedback",
    description="The other channels' posts don't change. The first new option becomes a new version.",
)
def regenerate(piece_id: int, body: RegenerateIn, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    campaign = piece.campaign
    core = campaign.core_message or generation.offline_core(campaign)
    feedback = body.feedback.strip()
    options = generation.channel_options(db, llm, campaign, [piece.channel], core, feedback=feedback,
                                         attempt=len(piece.versions))[piece.channel]
    piece.options, piece.selected_option = options, 0
    _add_version(db, piece, options[0], "regenerated with feedback" if feedback else "regenerated", actor)
    return _post(db, piece)


@router.post(
    "/pieces/{piece_id}/submit", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US8"]}, summary="Send the post for review",
    description="The workspace's Approvers are notified (its Managers when it has no Approver). A post that was "
                "sent back must change first (409).",
)
def submit(piece_id: int, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    last_decision = db.scalar(
        select(AuditLog).where(AuditLog.piece_id == piece.id, AuditLog.verb.in_(list(ACTION_OF_VERB)))
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    )
    if last_decision is not None and last_decision.version_id == piece.current_version_id:
        raise HTTPException(409, "Make a change before sending it back for review")
    record(db, actor.user, "sent for review", workspace_id=actor.workspace_id, target=preview(_current_body(piece)),
           piece=piece, version=piece.current_version, from_status=piece.status, to_status="in_review")
    piece.status = "in_review"
    piece.submitted_at = utcnow()
    notify.send(db, notify.reviewers(db, actor.workspace_id), f"{actor.email} sent the {notify.post_name(piece)} for review",
                f"/review?post={piece.id}", skip=actor.id)
    return _post(db, piece)


# ---------- post images ----------


def _set_image(db, piece: ContentPiece, data: bytes, actor: Actor, verb: str) -> PostOut:
    """Store ``data`` as the post's image, replacing (and deleting) any old one."""
    old, piece.image_key = piece.image_key, image_gen.save(data)
    record(db, actor.user, verb, workspace_id=actor.workspace_id, target=piece.campaign.title, piece=piece)
    try:
        result = _post(db, piece)
    except Exception:
        db.rollback()
        image_gen.delete(piece.image_key)
        raise
    if old:
        image_gen.delete(old)
    return result


@router.post(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409, 429, 502, 503),
    openapi_extra={"x-user-stories": ["US2"], "x-integrated-apis": ["Cloudflare Workers AI"]},
    summary="Generate (or replace) the post's image from the brief and the post's text",
    description="Uses FLUX.1 schnell on Cloudflare Workers AI and one of the workspace's generations. "
                "503 when the server has no Cloudflare keys; 502 when the image service fails.",
)
def generate_image(piece_id: int, body: ImageIn, actor: Member, db: DB, images: Images):
    piece = _editable_piece(db, actor, piece_id)
    campaign = piece.campaign
    prompt = image_gen.build_prompt(campaign, piece.channel, _current_body(piece), body.style.strip())
    data = images.generate(db, campaign.workspace, prompt, campaign_id=campaign.id)
    return _set_image(db, piece, data, actor, "generated an image")


@router.post(
    "/pieces/{piece_id}/image/background", response_class=Response,
    responses={**errors(401, 403, 404, 409, 429, 502, 503), 200: {"content": {"image/jpeg": {}, "image/png": {}}}},
    openapi_extra={"x-user-stories": ["US2"], "x-integrated-apis": ["Cloudflare Workers AI"]},
    summary="Draw a background picture for the studio's visual editor, without saving it",
    description="The same picture as POST /image, returned as the image itself: the visual editor puts the "
                "headline on top and saves the result with PUT /image. Uses one of the workspace's generations.",
)
def image_background(piece_id: int, body: ImageIn, actor: Member, db: DB, images: Images):
    piece = _editable_piece(db, actor, piece_id)
    campaign = piece.campaign
    prompt = image_gen.build_prompt(campaign, piece.channel, _current_body(piece), body.style.strip())
    data = images.generate(db, campaign.workspace, prompt, campaign_id=campaign.id)
    db.commit()
    return Response(data, media_type=image_gen.media_type(data),
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.put(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409, 413, 415),
    openapi_extra={"x-user-stories": ["US2"]},
    summary="Upload the post's image, e.g. the visual editor's gradient with the headline on it",
    description=f"PNG or JPEG, up to {image_gen.MAX_UPLOAD_BYTES // (1024 * 1024)} MB; the type is checked from the "
                "file's content. Replaces any image the post had.",
)
async def upload_image(piece_id: int, actor: Member, db: DB,
                       file: UploadFile = File(description="The image, PNG or JPEG")):
    piece = _editable_piece(db, actor, piece_id)
    data = await file.read(image_gen.MAX_UPLOAD_BYTES + 1)
    if len(data) > image_gen.MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"Images can be at most {image_gen.MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    if image_gen.suffix(data) is None:
        raise HTTPException(415, "Upload a PNG or JPEG image")
    return _set_image(db, piece, data, actor, "added an image")


@router.delete(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US2"]},
    summary="Remove the post's image",
)
def remove_image(piece_id: int, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    old, piece.image_key = piece.image_key, None
    if old:
        record(db, actor.user, "removed the image", workspace_id=actor.workspace_id, target=piece.campaign.title,
               piece=piece)
    result = _post(db, piece)
    if old:
        image_gen.delete(old)
    return result


@router.get(
    "/pieces/{piece_id}/image", response_class=FileResponse, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US2"]},
    summary="Download the post's generated image",
)
def download_image(piece_id: int, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, piece_id)
    if not piece.image_key:
        raise HTTPException(404, "This post has no image yet")
    path = image_gen.path_for(piece.image_key)
    if not path.is_file():
        raise HTTPException(404, "Image file is missing")
    return FileResponse(path, media_type=image_gen.media_type(path.suffix),
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=86400"})
