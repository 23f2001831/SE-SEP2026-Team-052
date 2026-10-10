from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...services import jobs
from ...core.access import campaign_for, scope_campaigns
from ...core.deps import get_current_user, get_db
from ...models.campaign import Campaign
from ...models.chat_message import ChatMessage
from ...models.content import ContentPiece
from ...models.user import User
from ...schemas.campaign import (
    CampaignCreate,
    CampaignOut,
    CampaignUpdate,
    ChatIn,
    ChatMessageOut,
    ChatOut,
    PieceSummary,
)
from ...schemas.content import GenerateIn, GenerateOut, PieceOut
from ...services import context_memory
from ...services.generation import generate_campaign_content
from ...services.llm.router import llm_router

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.get("", response_model=list[CampaignOut])
async def list_campaigns(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        scope_campaigns(select(Campaign).order_by(Campaign.created_at.desc()), user)
    )
    return list(result.scalars().all())


@router.post("", response_model=CampaignOut, status_code=201)
async def create_campaign(
    payload: CampaignCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    campaign = Campaign(**payload.model_dump(), owner_id=user.id)
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    return campaign




@router.get("/{campaign_id}", response_model=CampaignOut)
async def get_campaign(
    campaign_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await campaign_for(db, campaign_id, user)


@router.put("/{campaign_id}", response_model=CampaignOut)
async def update_campaign(
    campaign_id: str,
    payload: CampaignUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    campaign = await campaign_for(db, campaign_id, user, write=True)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(campaign, field, value)
    await db.commit()
    await db.refresh(campaign)
    return campaign


@router.patch("/{campaign_id}", response_model=CampaignOut)
async def patch_campaign(
    campaign_id: str,
    payload: CampaignUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await update_campaign(campaign_id, payload, db, user)


@router.delete("/{campaign_id}", status_code=204)
async def delete_campaign(
    campaign_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    campaign = await campaign_for(db, campaign_id, user, write=True)
    await db.delete(campaign)
    await db.commit()
    return None


@router.post("/{campaign_id}/chat", response_model=ChatOut)
async def chat(
    campaign_id: str,
    payload: ChatIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    campaign = await campaign_for(db, campaign_id, user, write=True)
    ctx = context_memory.get_context(campaign)

    if payload.source_material:
        for line in payload.source_material.splitlines():
            line = line.strip()
            if line:
                ctx = context_memory.pin_fact(ctx, line)

    ctx = context_memory.append_turn(ctx, "user", payload.message)
    history = "\n".join(
        f"{t['role']}: {t['content']}" for t in ctx.get("turns", [])[-10:]
    )
    prompt = (
        f"Campaign: {campaign.title}\n"
        f"Brief: {campaign.brief or ''}\n"
        f"Summary so far: {ctx.get('summary', '')}\n"
        f"Pinned facts: {', '.join(ctx.get('pinned_facts', []))}\n"
        f"Conversation:\n{history}\n"
        "Respond helpfully as the campaign assistant."
    )
    reply = await llm_router.generate(
        prompt,
        system="You are a helpful multi-channel content strategist.",
        campaign_id=campaign.id,
        db=db,
    )
    ctx = context_memory.append_turn(ctx, "assistant", reply)
    ctx = await context_memory.summarize_with_llm(ctx, llm_router, campaign.id, db)
    campaign.context = dict(ctx)

    db.add(ChatMessage(campaign_id=campaign.id, role="user", content=payload.message))
    db.add(ChatMessage(campaign_id=campaign.id, role="assistant", content=reply))
    await db.commit()

    pieces_result = await db.execute(
        select(ContentPiece).where(ContentPiece.campaign_id == campaign.id)
    )
    pieces = [
        PieceSummary(id=p.id, channel=p.channel, status=p.status)
        for p in pieces_result.scalars().all()
    ]
    core_message = {"text": ctx.get("summary", "") or reply}
    return ChatOut(reply=reply, core_message=core_message, pieces=pieces)


@router.get("/{campaign_id}/messages", response_model=list[ChatMessageOut])
async def list_messages(
    campaign_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await campaign_for(db, campaign_id, user)
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.campaign_id == campaign_id)
        .order_by(ChatMessage.created_at)
    )
    return list(result.scalars().all())


@router.post("/{campaign_id}/generate/jobs", status_code=202)
async def generate_async(
    campaign_id: str,
    payload: GenerateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Start generation in the background; poll GET /jobs/{id} for progress."""
    campaign = await campaign_for(db, campaign_id, user, write=True)
    channels = payload.channels or list(campaign.channels or [])
    if not channels:
        raise HTTPException(status_code=400, detail="No channels provided or configured")
    return jobs.start_generation(campaign.id, channels, user.id).public()


@router.post("/{campaign_id}/generate", response_model=GenerateOut)
async def generate(
    campaign_id: str,
    payload: GenerateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    campaign = await campaign_for(db, campaign_id, user, write=True)
    channels = payload.channels or list(campaign.channels or [])
    if not channels:
        raise HTTPException(
            status_code=400, detail="No channels provided or configured"
        )
    core_message, pieces = await generate_campaign_content(
        db, campaign, channels, user.id, llm_router
    )
    return GenerateOut(
        core_message=core_message,
        pieces=[PieceOut.model_validate(p) for p in pieces],
    )
