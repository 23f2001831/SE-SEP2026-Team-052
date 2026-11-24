"""The campaign copilot, pinned facts and the generation context (US1, US12).

The copilot helps a creator refine a brief. It sees the brand kit, saved
corrections, the brief and pinned facts, and the last ten turns of the chat.
Facts pinned here are reused in every later generation for the campaign, so
nobody has to repeat them (US12). GET /context shows exactly what a model
receives, which makes "why did it write that?" answerable.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.deps import DB, Actor, Member, campaign_in_workspace, can_edit_campaign
from app.core.errors import errors
from app.models import Campaign, ChatMessage, User
from app.schemas.copilot import ChatIn, ChatMessageOut, ChatReplyOut, ContextOut, PinIn, PinsOut
from app.services import campaign_context
from app.services.audit import record
from app.services.llm import LLMRouter, Message, get_llm

router = APIRouter(prefix="/api/v1/campaigns", tags=["copilot"])
US12 = {"x-user-stories": ["US12"]}
HISTORY_TURNS = 10
MAX_PINS = 20

SYSTEM_PROMPT = """You are the campaign copilot in a marketing team's content studio.
Help the creator sharpen this campaign's brief before drafts are generated.
- Answer in under 120 words, in plain language.
- Use only facts from the context below. If something needed is missing, ask for it; never invent prices, dates or claims.
- Follow the brand guidelines and saved corrections.
- When the creator states something every draft must keep, suggest pinning it.

{context}"""


def _editable(db, actor: Actor, campaign_id: int) -> Campaign:
    campaign = campaign_in_workspace(db, actor, campaign_id)
    if not can_edit_campaign(actor, campaign):
        raise HTTPException(403, "Only the campaign's Creator or a Manager can do this")
    return campaign


def _messages_out(db, campaign: Campaign) -> list[ChatMessageOut]:
    authors = {u.id: u.email for u in db.scalars(
        select(User).where(User.id.in_({m.author_id for m in campaign.messages if m.author_id}))
    )}
    return [ChatMessageOut(id=m.id, role=m.role, content=m.content, author=authors.get(m.author_id),
                           at=m.created_at) for m in campaign.messages]


@router.get(
    "/{campaign_id}/chat", response_model=list[ChatMessageOut], responses=errors(401, 403, 404), openapi_extra=US12,
    summary="The copilot conversation for a campaign, oldest first",
)
def get_chat(campaign_id: int, actor: Member, db: DB):
    return _messages_out(db, campaign_in_workspace(db, actor, campaign_id))


@router.post(
    "/{campaign_id}/chat", response_model=ChatReplyOut, responses=errors(401, 403, 404, 429),
    openapi_extra={"x-user-stories": ["US12", "US1"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Ask the copilot about the brief (the campaign's Creator or a Manager)",
    description="Calls the first available model provider (OpenRouter, then Groq, then Gemini; an offline model "
                "answers if none works). Uses one of the workspace's generations; 429 when the quota is used up.",
)
def chat(campaign_id: int, body: ChatIn, actor: Member, db: DB, llm: Annotated[LLMRouter, Depends(get_llm)]):
    campaign = _editable(db, actor, campaign_id)
    context = campaign_context.build(campaign)
    history = [Message(m.role, m.content) for m in campaign.messages[-HISTORY_TURNS:]]
    prompt = [Message("system", SYSTEM_PROMPT.format(context=context.text)), *history, Message("user", body.message)]
    reply = llm.complete(db, actor.workspace, prompt, purpose="copilot", campaign_id=campaign.id)
    campaign.messages.append(ChatMessage(role="user", content=body.message, author_id=actor.id))
    campaign.messages.append(ChatMessage(role="assistant", content=reply.text))
    db.commit()
    return ChatReplyOut(messages=_messages_out(db, campaign), provider=reply.provider, model=reply.model,
                        fallback_used=reply.fallback_used)


@router.post(
    "/{campaign_id}/pins", status_code=201, response_model=PinsOut, responses=errors(401, 403, 404, 409),
    openapi_extra=US12,
    summary="Pin a fact every later draft keeps (the campaign's Creator or a Manager)",
    description=f"At most {MAX_PINS} pins per campaign. Pinning the same text twice is 409.",
)
def add_pin(campaign_id: int, body: PinIn, actor: Member, db: DB):
    campaign = _editable(db, actor, campaign_id)
    text = " ".join(body.text.split())
    if text.lower() in {p.lower() for p in campaign.pinned}:
        raise HTTPException(409, "That fact is already pinned")
    if len(campaign.pinned) >= MAX_PINS:
        raise HTTPException(409, f"A campaign can have at most {MAX_PINS} pins; remove one first")
    campaign.pinned = [*campaign.pinned, text]
    record(db, actor.user, "pinned a fact", workspace_id=actor.workspace_id, target=campaign.title,
           campaign=campaign, comment=text)
    db.commit()
    return PinsOut(pinned=campaign.pinned)


@router.delete(
    "/{campaign_id}/pins/{position}", response_model=PinsOut, responses=errors(401, 403, 404), openapi_extra=US12,
    summary="Unpin a fact by its position, counting from 0 (the campaign's Creator or a Manager)",
)
def remove_pin(campaign_id: int, position: int, actor: Member, db: DB):
    campaign = _editable(db, actor, campaign_id)
    if not 0 <= position < len(campaign.pinned):
        raise HTTPException(404, "No pinned fact at that position")
    removed = campaign.pinned[position]
    campaign.pinned = [p for i, p in enumerate(campaign.pinned) if i != position]
    record(db, actor.user, "unpinned a fact", workspace_id=actor.workspace_id, target=campaign.title,
           campaign=campaign, comment=removed)
    db.commit()
    return PinsOut(pinned=campaign.pinned)


@router.get(
    "/{campaign_id}/context", response_model=ContextOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US12", "US3"]},
    summary="Exactly what a model is given for this campaign",
    description="The brand kit's guidelines (within about 1,000 tokens), saved corrections, the brief and "
                "pinned facts, with anything cut to fit listed in left_out.",
)
def get_context(campaign_id: int, actor: Member, db: DB):
    ctx = campaign_context.build(campaign_in_workspace(db, actor, campaign_id))
    return ContextOut(brand=ctx.brand_lines, corrections=ctx.corrections, campaign=ctx.campaign_lines,
                      pinned=ctx.pinned, missing=ctx.missing, left_out=ctx.left_out, approx_tokens=ctx.tokens,
                      text=ctx.text)
