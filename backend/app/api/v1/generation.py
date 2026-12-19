"""Generating posts and changing them in the studio (US2, US4, US5, US6, US7, US8).

POST /campaigns/{id}/generate writes the core message (once, until the brief
changes), then one post per channel, one call each (app/services/generation.py
does the writing). Then, for one post: edit the text, refine it, regenerate it,
or send it for review.

Rules, the same as the demo the frontend was built against:
- Only the campaign's Creator or a Manager can do these (403 otherwise).
- Only drafts and posts sent back (changes requested) can change; a post in
  review, approved, dropped (rejected), scheduled or published is locked (409).
- Every real change makes a new immutable version, labelled by what made it, so
  nothing is ever overwritten. Text that comes back unchanged (or that no model
  wrote) makes no version.
- A post sent back must change before it goes back to review (409).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.api.v1.campaigns import brief_check, campaign_out
from app.api.v1.review import ACTION_OF_VERB, posts_out
from app.core.config import settings
from app.core.deps import DB, Actor, Member, campaign_in_workspace, can_edit_campaign, piece_in_workspace
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.models import EDITABLE_STATUSES, AuditLog, Campaign, ContentPiece, ContentVersion, utcnow
from app.schemas.campaigns import CampaignOut, preview
from app.schemas.generation import EditIn, ImageIn, RefineIn, RegenerateIn
from app.schemas.review import PostOut
from app.services import generation, image_gen, logo_store, notify
from app.services.one_at_a_time import one_at_a_time
from app.services.audit import record
from app.services.llm import LLMRouter, get_llm

router = APIRouter(prefix="/api/v1", tags=["generation"])
LLM = Annotated[LLMRouter, Depends(get_llm)]
EDITABLE = EDITABLE_STATUSES  # drafts and posts sent back; a dropped post is final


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


def _add_version(db, piece: ContentPiece, body: str, note: str, actor: Actor) -> ContentVersion | None:
    """Add the next version and make it the current one; None (and no version) when the text didn't change."""
    if piece.current_version is not None and body == piece.current_version.body:
        return None
    number = piece.versions[-1].number + 1 if piece.versions else 1
    version = ContentVersion(number=number, body=body, note=note, created_by_id=actor.id,
                             core_message=piece.campaign.core_message)
    piece.versions.append(version)
    db.flush()  # gives the version its id
    piece.current_version = version
    return version


def _post(db, piece: ContentPiece, actor: Actor) -> PostOut:
    """The changed post. Its ai_notice says if the offline writer stood in for the AI in this request."""
    db.commit()
    post = posts_out(db, [piece], actor)[0]
    post.ai_notice = generation.notice(db)
    return post


def _current_body(piece: ContentPiece) -> str:
    return piece.current_version.body if piece.current_version else ""


# ---------- generating drafts for a campaign ----------


@router.post(
    "/campaigns/{campaign_id}/generate", response_model=CampaignOut, responses=errors(401, 403, 404, 409, 422, 429),
    openapi_extra={"x-user-stories": ["US2", "US6", "US7"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Write one AI post for each channel, from the campaign's core message",
    description="Needs a complete brief (422 lists what is missing). The core message is written once and reused "
                "until the brief changes. Then each channel's draft (or post sent back) gets one AI post as a new "
                "version labelled 'written by AI', one call per channel; a channel whose post was dropped gets a "
                "template first; posts in review or later are left alone. A channel no model wrote for keeps its "
                "text, and `ai_notice` names it. Uses one generation per call (429 when there aren't enough for "
                "every call). 409 while the campaign's drafts are already being generated.",
)
def generate(campaign_id: DatabasePathId, actor: Member, db: DB, llm: LLM):
    campaign = _editable_campaign(db, actor, campaign_id)
    check = brief_check(campaign)
    if not check.ready:
        raise HTTPException(422, " ".join(m for m in check.messages if m.startswith("Add ")))
    # For each channel: redraft its first editable post, or make a post if the channel has none yet.
    # A dropped post (rejected) doesn't count, so its channel gets a fresh draft.
    # A channel whose posts are all in review or later is left alone.
    targets: dict[str, ContentPiece | None] = {}
    for channel in campaign.channels:
        posts = [p for p in campaign.pieces if p.channel == channel and p.status != "rejected"]
        editable = next((p for p in posts if p.status in EDITABLE), None)
        if editable or not posts:
            targets[channel] = editable
    if not targets:
        raise HTTPException(409, "Every channel's post is in review or later, so there is nothing to redraft")
    calls = len(targets) + (0 if campaign.core_message else 1)
    workspace = campaign.workspace
    if workspace.generation_quota - workspace.generations_used < calls:
        raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")

    # A second click while this runs would add a second set of posts, so it gets 409 instead.
    with one_at_a_time(f"campaign:{campaign.id}", "Drafts for this campaign are already being generated"):
        if campaign.core_message is None:
            campaign.core_message = generation.core_message(db, llm, campaign)
        core = campaign.core_message or generation.offline_core(campaign)  # a failed one isn't kept
        kept_text = []
        for channel, piece in targets.items():
            if piece is None:
                piece = ContentPiece(channel=channel, status="draft")
                campaign.pieces.append(piece)
                _add_version(db, piece, generation.template_post(campaign, channel), generation.TEMPLATE_NOTE, actor)
            first = piece.current_version is not None and piece.current_version.note == generation.TEMPLATE_NOTE
            text = generation.channel_post(db, llm, campaign, channel, core)
            version = _add_version(db, piece, text, generation.AI_NOTE, actor) if text else None
            if version is None:
                kept_text.append(channel)
                continue
            record(db, actor.user, "drafted" if first else "regenerated", workspace_id=actor.workspace_id,
                   target=preview(version.body), piece=piece, version=version, to_status=piece.status)
        db.commit()
        out = campaign_out(db, campaign, actor)
        out.ai_notice = _kept_note(generation.notice(db), kept_text, len(targets))
        return out


def _kept_note(notice: str | None, kept: list[str], of: int) -> str | None:
    """The notice, saying which channels kept their text when only some of them got a new AI post."""
    if not kept or len(kept) == of:
        return notice
    channels = ", ".join(kept)
    return f"{notice or 'No new text came back for some channels.'} These kept their text: {channels}."


# ---------- changing one post ----------


@router.post(
    "/pieces/{piece_id}/edit", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US4"]}, summary="Edit the post's text (a new version)",
    description="Sending the same text as the current version changes nothing.",
)
def edit(piece_id: DatabasePathId, body: EditIn, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    _add_version(db, piece, body.body, generation.EDIT_NOTE, actor)
    return _post(db, piece, actor)


@router.post(
    "/pieces/{piece_id}/suggestions/{comment_id}/apply", response_model=PostOut,
    responses=errors(401, 403, 404, 409), openapi_extra={"x-user-stories": ["US9", "US4"]},
    summary="Apply a reviewer's suggested edit as a new version",
    description="Saves the suggestion's text as the post's next version and marks it applied; the suggester is "
                "told. Only drafts and posts sent back can change (409 otherwise). A suggestion applies once (409).",
)
def apply_suggestion(piece_id: DatabasePathId, comment_id: DatabasePathId, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    comment = next((c for c in piece.comments if c.id == comment_id and c.suggestion), None)
    if comment is None:
        raise HTTPException(404, "This post has no suggested edit with that id")
    if comment.applied_in is not None:
        raise HTTPException(409, f"That suggestion is already applied, in v{comment.applied_in}")
    by = comment.author.email if comment.author else "a reviewer"
    version = _add_version(db, piece, comment.suggestion, f"applied {by}'s suggestion", actor) or piece.current_version
    comment.applied_in = version.number
    record(db, actor.user, "applied a suggestion to", workspace_id=actor.workspace_id,
           target=preview(comment.suggestion), piece=piece, version=version, comment=f"suggested by {by}")
    notify.send(db, [comment.author_id], f"{actor.email} applied your suggested edit to the {notify.post_name(piece)}",
                notify.post_link(piece), skip=actor.id)
    return _post(db, piece, actor)


@router.post(
    "/pieces/{piece_id}/refine", response_model=PostOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US5"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Rewrite the post one way: shorter, punchier, more formal or with a stat",
)
def refine(piece_id: DatabasePathId, body: RefineIn, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    refined = generation.refine(db, llm, piece.campaign, piece.channel, _current_body(piece), body.kind)
    if refined:
        _add_version(db, piece, *refined, actor)
    return _post(db, piece, actor)


@router.post(
    "/pieces/{piece_id}/regenerate", response_model=PostOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US5"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="A new AI post for this channel only, optionally following feedback",
    description="The other channels' posts don't change. The new post becomes a new version, labelled "
                "'rewritten by AI' with the feedback, or 'written by AI'. When no model writes it the post keeps "
                "its text and `ai_notice` says why.",
)
def regenerate(piece_id: DatabasePathId, body: RegenerateIn, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    campaign = piece.campaign
    core = campaign.core_message or generation.offline_core(campaign)
    feedback = body.feedback.strip()
    text = generation.channel_post(db, llm, campaign, piece.channel, core, feedback=feedback)
    if text:
        _add_version(db, piece, text, generation.rewritten_note(feedback), actor)
    return _post(db, piece, actor)


@router.post(
    "/pieces/{piece_id}/submit", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US8"]}, summary="Send the post for review",
    description="The workspace's Approvers are notified (its Managers when it has no Approver). A post that was "
                "sent back must change first (409), and goes back to whoever sent it back: a post a Manager sent "
                "back from sign-off returns straight to awaiting_signoff, without a second Approver review.",
)
def submit(piece_id: DatabasePathId, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    last_decision = db.scalar(
        select(AuditLog).where(AuditLog.piece_id == piece.id, AuditLog.verb.in_(list(ACTION_OF_VERB)))
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    )
    if last_decision is not None and last_decision.version_id == piece.current_version_id:
        raise HTTPException(409, "Make a change before sending it back for review")
    # Back to whoever sent it back: a Manager who sent it back from sign-off gets it straight back,
    # since the Approver already approved it. Anything else starts at the Approver again.
    to_manager = last_decision is not None and last_decision.from_status == "awaiting_signoff"
    to_status = "awaiting_signoff" if to_manager else "in_review"
    record(db, actor.user, "sent for review", workspace_id=actor.workspace_id, target=preview(_current_body(piece)),
           piece=piece, version=piece.current_version, from_status=piece.status, to_status=to_status)
    piece.status = to_status
    piece.submitted_at = utcnow()
    name = notify.post_name(piece)
    if to_manager:
        notify.send(db, notify.managers(db, actor.workspace_id),
                    f"{actor.email} revised the {name} you sent back. It's ready for your sign-off",
                    f"/review?post={piece.id}", skip=actor.id)
    else:
        notify.send(db, notify.reviewers(db, piece.campaign), f"{actor.email} sent the {name} for review",
                    f"/review?post={piece.id}", skip=actor.id)
    return _post(db, piece, actor)


# ---------- post images ----------


@router.post(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409, 429, 502, 503),
    openapi_extra={"x-user-stories": ["US4", "US5"]},
    summary="Generate an image for the post (or render a brand-palette fallback)",
    description="Generates a channel-sized image via Cloudflare Workers AI when configured, or falls back to an "
                "offline brand-palette PNG so posts always have a visual ready to publish.",
)
def generate_image(piece_id: DatabasePathId, body: ImageIn, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    data, ctype, notice = image_gen.generate_for_piece(db, piece, body.style)
    old_key = piece.image_key
    piece.image_key = image_gen.save_bytes(data, ctype)
    record(db, actor.user, "generated post image", workspace_id=actor.workspace_id,
           target=piece.campaign.title, piece=piece, version=piece.current_version)
    post = _post(db, piece, actor)
    image_gen.delete_image(old_key)
    if notice and not post.ai_notice:
        post.ai_notice = notice
    return post


@router.put(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409, 413, 415),
    openapi_extra={"x-user-stories": ["US4"]},
    summary="Upload or save a rendered visual image for the post (PNG, JPEG or WebP, max 5 MB)",
)
async def upload_image(
    piece_id: DatabasePathId,
    actor: Member,
    db: DB,
    file: UploadFile = File(description="The post image (PNG, JPEG or WebP)"),
):
    piece = _editable_piece(db, actor, piece_id)
    limit = settings.max_post_image_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Post image is larger than {limit // (1024 * 1024)} MB")
    ctype = image_gen.detect_raster(data)
    if ctype is None:
        raise HTTPException(415, "Only PNG, JPEG and WebP images are allowed for posts")
    old_key = piece.image_key
    piece.image_key = image_gen.save_bytes(data, ctype)
    record(db, actor.user, "updated post image", workspace_id=actor.workspace_id,
           target=piece.campaign.title, piece=piece, version=piece.current_version)
    post = _post(db, piece, actor)
    image_gen.delete_image(old_key)
    return post


@router.get(
    "/pieces/{piece_id}/image", response_class=FileResponse, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US4"]},
    summary="Download the post's image",
)
def get_image(piece_id: DatabasePathId, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, piece_id)
    if not piece.image_key:
        raise HTTPException(404, "This post has no image yet")
    try:
        path = image_gen.path_for(piece.image_key)
    except ValueError as exc:
        raise HTTPException(404, "Image not found") from exc
    if not path.is_file():
        raise HTTPException(404, "Image file is missing")
    ctype = image_gen.detect_raster(path.read_bytes()) or "image/png"
    ext = logo_store.FORMATS[ctype][0]
    return FileResponse(path, media_type=ctype, filename=f"post-{piece.id}{ext}",
                        headers={"X-Content-Type-Options": "nosniff"})


@router.delete(
    "/pieces/{piece_id}/image", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US4"]},
    summary="Remove the post's image",
)
def delete_image(piece_id: DatabasePathId, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    old_key = piece.image_key
    if old_key:
        piece.image_key = None
        record(db, actor.user, "removed post image", workspace_id=actor.workspace_id,
               target=piece.campaign.title, piece=piece, version=piece.current_version)
    post = _post(db, piece, actor)
    image_gen.delete_image(old_key)
    return post


@router.post(
    "/pieces/{piece_id}/image/background", responses=errors(401, 403, 404, 409, 429, 502, 503),
    openapi_extra={"x-user-stories": ["US4", "US5"]},
    summary="Generate an AI background picture without saving it (requires Cloudflare Workers AI)",
)
def generate_background(piece_id: DatabasePathId, body: ImageIn, actor: Member, db: DB):
    piece = _editable_piece(db, actor, piece_id)
    cloud = image_gen.call_cloudflare(db, piece, body.style)
    if cloud is None:
        raise HTTPException(503, "Cloudflare Workers AI is not configured (set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN)")
    data, ctype = cloud
    db.commit()
    return Response(content=data, media_type=ctype, headers={"X-Content-Type-Options": "nosniff"})
