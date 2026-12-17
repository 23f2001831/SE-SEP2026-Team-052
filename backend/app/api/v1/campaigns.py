"""Campaign briefs and their posts (US1).

A Manager creates a campaign: the brief, constraints every draft must keep,
notes for the Creator, and which Creator drafts it. That Creator, or any
Manager, then edits the brief and works on the posts; only Managers change the
notes, reassign the campaign or delete it. Every member can read campaigns. The
brief check lists what generation still needs, so gaps are flagged before
anything is generated (US1's acceptance criterion).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DB, Actor, Member, campaign_in_workspace, can_edit_campaign, require_roles
from app.core.errors import errors
from app.core.ids import DatabasePathId, MAX_DATABASE_ID
from app.core.paging import BEFORE, DOCUMENTED, NEXT_CURSOR, limit_query, page
from app.models import PIECE_STATUSES, BrandKit, BrandLogo, Campaign, ContentPiece, ContentVersion, Membership
from app.schemas.campaigns import (
    REQUIRED_FOR_GENERATION,
    BrandKitRef,
    BriefCheckOut,
    CampaignFields,
    CampaignIn,
    CampaignOut,
    CampaignSummaryOut,
    PieceSummaryOut,
    campaign_summary,
    piece_summary,
)
from app.api.v1.copilot import messages_out
from app.api.v1.review import posts_out
from app.services import generation, image_gen, notify
from app.services.audit import record

router = APIRouter(prefix="/api/v1", tags=["campaigns"])

PieceStatus = Literal[PIECE_STATUSES]  # type: ignore[valid-type]
US1 = {"x-user-stories": ["US1"]}
LOCKED_STATUSES = ("scheduled", "published")
MANAGER_ONLY = ("notes", "creator_id")
DRAFTING_ROLES = ("creator", "manager")


def brief_check(campaign: Campaign) -> BriefCheckOut:
    missing = [name for name in REQUIRED_FOR_GENERATION if not getattr(campaign, name)]
    messages = [f"Add {REQUIRED_FOR_GENERATION[name]}." for name in missing]
    if campaign.brand_kit is None:
        messages.append("No brand kit is linked, so drafts won't follow brand guidelines.")
    elif campaign.logo_id is None and len(campaign.brand_kit.logos) > 1:
        # M1, C3: a brand can have several logos; ask instead of guessing.
        messages.append("The brand kit has several logos; choose which one this campaign uses.")
    return BriefCheckOut(ready=not missing, missing=missing, messages=messages)


def brand_kit_ref(kit: BrandKit | None) -> BrandKitRef | None:
    if kit is None:
        return None
    return BrandKitRef(id=kit.id, name=kit.name, tone=kit.tone, cta_style=kit.cta_style,
                       hashtags=list(kit.hashtags), banned_words=list(kit.banned_words), palette=list(kit.palette),
                       fonts=[f["name"] for f in kit.fonts or [] if f.get("name")])


def campaign_out(db, campaign: Campaign, actor: Actor) -> CampaignOut:
    """Everything the studio shows for one campaign: the brief, the chat and every post in full."""
    return CampaignOut(
        **campaign_summary(campaign).model_dump(),
        logo_id=campaign.logo_id,
        brand_kit=brand_kit_ref(campaign.brand_kit),
        core_message=campaign.core_message,
        pinned=list(campaign.pinned),
        can_edit=can_edit_campaign(actor, campaign),
        brief_check=brief_check(campaign),
        chat=messages_out(db, campaign),
        pieces=posts_out(db, list(campaign.pieces), actor),
    )


def _apply(db, actor: Actor, campaign: Campaign, fields: CampaignFields) -> list[str]:
    """Copy the sent fields onto the campaign after checking the kit and logo belong to this workspace."""
    data = fields.model_dump(exclude_unset=True, exclude={"constraints"})
    if actor.role != "manager" and any(name in data for name in MANAGER_ONLY):
        raise HTTPException(403, "Only a Manager can change the notes or who drafts the campaign")
    if "creator_id" in data:
        creator_id = data.pop("creator_id")
        if creator_id is None:
            raise HTTPException(422, "creator_id: pick who drafts the campaign")
        role = db.scalar(select(Membership.role).where(Membership.workspace_id == actor.workspace_id,
                                                       Membership.user_id == creator_id))
        if role not in DRAFTING_ROLES:
            raise HTTPException(422, "creator_id: pick a Creator or Manager in your workspace")
        data["owner_id"] = creator_id
    for name in ("title", "brief"):
        if name in data and data[name] is None:
            raise HTTPException(422, f"{name} can't be removed")
    if data.get("brand_kit_id") is not None:
        kit = db.get(BrandKit, data["brand_kit_id"])
        if kit is None or kit.workspace_id != actor.workspace_id:
            raise HTTPException(422, "That brand kit isn't in your workspace")
    kit_id = data.get("brand_kit_id", campaign.brand_kit_id)
    if "brand_kit_id" in data and "logo_id" not in data and data["brand_kit_id"] != campaign.brand_kit_id:
        data["logo_id"] = None  # a logo from the old kit can't stay
    if data.get("logo_id") is not None:
        logo = db.get(BrandLogo, data["logo_id"])
        if logo is None or logo.brand_kit_id != kit_id:
            raise HTTPException(422, "That logo isn't in the campaign's brand kit")
    for name, value in data.items():
        setattr(campaign, name, value if value is not None or name in ("brand_kit_id", "logo_id") else "")
    return sorted(data)


def _add_template_drafts(db, actor: Actor, campaign: Campaign) -> None:
    """Give each channel that has no post yet a template draft built from the brief, with no AI call.

    The studio opens with something to edit at once; "generate drafts" swaps them for AI drafts.
    A dropped post doesn't count, so its channel gets a fresh template too.
    """
    have = {piece.channel for piece in campaign.pieces if piece.status != "rejected"}
    for channel in campaign.channels:
        if channel in have:
            continue
        options = generation.template_options(campaign, channel)
        piece = ContentPiece(channel=channel, status="draft", options=options, selected_option=0)
        campaign.pieces.append(piece)
        # Credited to the campaign's Creator, who owns the drafts, so the Manager can still review them.
        version = ContentVersion(number=1, body=options[0], note=generation.TEMPLATE_NOTE,
                                 created_by_id=campaign.owner_id or actor.id)
        piece.versions.append(version)
        db.flush()  # gives the version its id
        piece.current_version = version


def _tell_creator(db, actor: Actor, campaign: Campaign) -> None:
    if campaign.owner_id and campaign.owner_id != actor.id:
        notify.send(db, [campaign.owner_id], f"{actor.email} assigned you the campaign {campaign.title}",
                    link=f"/campaigns/{campaign.id}")


@router.get(
    "/campaigns", response_model=list[CampaignSummaryOut], responses={**errors(401, 403, 422), **DOCUMENTED},
    openapi_extra=US1, summary="Campaigns in your workspace, newest first",
    description=f"The whole list, or a page with ?limit=; {NEXT_CURSOR} then holds the cursor for `before`.",
)
def list_campaigns(actor: Member, db: DB, response: Response, limit: int | None = limit_query(None),
                   before: str | None = BEFORE):
    campaigns = page(db, select(Campaign).where(Campaign.workspace_id == actor.workspace_id)
                     .options(selectinload(Campaign.owner)), key=Campaign.created_at, key_of=lambda c: c.created_at,
                     id_col=Campaign.id, limit=limit, before=before, response=response)
    return [campaign_summary(c) for c in campaigns]


@router.post(
    "/campaigns", status_code=201, response_model=CampaignOut, responses=errors(401, 403, 422), openapi_extra=US1,
    summary="Create a campaign from a brief and assign it to a Creator (Manager)",
    description="Title, brief and at least one channel are required to save. creator_id picks who drafts the "
                "posts (the Manager themselves when left out); constraints start as the campaign's pinned "
                "context. Each channel starts with a template draft built from the brief (no AI call), so the "
                "studio opens with something to edit; generating replaces them with AI drafts. Generation also "
                "needs the audience, offer and call to action; the response's brief_check lists anything still "
                "missing.",
)
def create_campaign(body: CampaignIn, db: DB, actor: Actor = require_roles("manager")):
    campaign = Campaign(workspace_id=actor.workspace_id, owner_id=actor.id, title=body.title, brief=body.brief,
                        channels=list(body.channels), pinned=list(body.constraints))
    _apply(db, actor, campaign, body)
    db.add(campaign)
    db.flush()
    _add_template_drafts(db, actor, campaign)
    record(db, actor.user, "created campaign", workspace_id=actor.workspace_id, target=campaign.title,
           campaign=campaign)
    _tell_creator(db, actor, campaign)
    db.commit()
    db.refresh(campaign)
    return campaign_out(db, campaign, actor)


@router.get(
    "/campaigns/{campaign_id}", response_model=CampaignOut, responses=errors(401, 403, 404), openapi_extra=US1,
    summary="One campaign with its brief check and posts",
)
def get_campaign(campaign_id: DatabasePathId, actor: Member, db: DB):
    return campaign_out(db, campaign_in_workspace(db, actor, campaign_id), actor)


@router.patch(
    "/campaigns/{campaign_id}", response_model=CampaignOut, responses=errors(401, 403, 404, 422), openapi_extra=US1,
    summary="Edit a campaign's brief (Manager only)",
    description="Send only the fields to change. The brief is the Manager's: a Creator drafts the posts but asks "
                "the Manager to change the brief (403). Changing the brand kit clears a logo from the old kit; "
                "reassigning (creator_id) tells the new Creator.",
)
def update_campaign(campaign_id: DatabasePathId, body: CampaignFields, actor: Member, db: DB):
    campaign = campaign_in_workspace(db, actor, campaign_id)
    if actor.role != "manager":
        raise HTTPException(403, "Only a Manager can edit the brief; ask them for the change")
    before = campaign.owner_id
    changed = _apply(db, actor, campaign, body)
    if changed:
        record(db, actor.user, "edited campaign", workspace_id=actor.workspace_id, target=campaign.title,
               campaign=campaign, comment=", ".join(changed))
        if campaign.owner_id != before:
            _tell_creator(db, actor, campaign)
        if "channels" in changed:
            _add_template_drafts(db, actor, campaign)  # a channel just added gets its template draft
        db.commit()
        db.refresh(campaign)
    return campaign_out(db, campaign, actor)


@router.delete(
    "/campaigns/{campaign_id}", status_code=204, response_class=Response, responses=errors(401, 403, 404, 409),
    openapi_extra=US1,
    summary="Delete a campaign and its posts (Manager)",
    description="Not allowed (409) once any post is scheduled or published, so the record of what went out "
                "stays. The audit log keeps the campaign's history either way.",
)
def delete_campaign(campaign_id: DatabasePathId, actor: Member, db: DB):
    campaign = campaign_in_workspace(db, actor, campaign_id)
    if actor.role != "manager":
        raise HTTPException(403, "Only a Manager can delete a campaign")
    if any(p.status in LOCKED_STATUSES for p in campaign.pieces):
        raise HTTPException(409, "This campaign has scheduled or published posts, so it can't be deleted")
    image_keys = [p.image_key for p in campaign.pieces if p.image_key]
    record(db, actor.user, "deleted campaign", workspace_id=actor.workspace_id, target=campaign.title)
    db.delete(campaign)
    db.commit()
    for key in image_keys:
        image_gen.delete_image(key)
    return Response(status_code=204)


@router.get(
    "/campaigns/{campaign_id}/brief-check", response_model=BriefCheckOut, responses=errors(401, 403, 404),
    openapi_extra=US1,
    summary="What the brief still needs before generation",
    description="Lists missing goal, audience, offer, call to action or channels, and warns when no brand kit "
                "is linked or the kit has several logos and none is chosen.",
)
def check_brief(campaign_id: DatabasePathId, actor: Member, db: DB):
    return brief_check(campaign_in_workspace(db, actor, campaign_id))


@router.get(
    "/content", response_model=list[PieceSummaryOut], responses={**errors(401, 403, 422), **DOCUMENTED},
    openapi_extra={"x-user-stories": ["US1", "US8"]},
    summary="Posts in your workspace, optionally for one campaign or in one status",
    description=f"Oldest first. The whole list, or a page with ?limit=; {NEXT_CURSOR} then holds the cursor for "
                "`before`.",
)
def list_content(
    actor: Member,
    db: DB,
    response: Response,
    campaign_id: int | None = Query(
        default=None, ge=1, le=MAX_DATABASE_ID, description="Only this campaign's posts"
    ),
    status: PieceStatus | None = Query(default=None, description="Only posts in this status"),
    limit: int | None = limit_query(None),
    before: str | None = BEFORE,
):
    query = (
        select(ContentPiece).join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id).options(selectinload(ContentPiece.current_version))
    )
    if campaign_id is not None:
        query = query.where(ContentPiece.campaign_id == campaign_id)
    if status is not None:
        query = query.where(ContentPiece.status == status)
    pieces = page(db, query, key=ContentPiece.id, key_of=lambda p: p.id, id_col=ContentPiece.id, limit=limit,
                  before=before, response=response, newest_first=False, is_time=False)
    return [piece_summary(p) for p in pieces]
