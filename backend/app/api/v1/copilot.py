"""The campaign copilot, pinned facts and the generation context (US1, US12).

The copilot helps a creator refine a brief. It sees the brand kit, saved
corrections, the brief and pinned facts, and the last ten turns of the chat.
Facts pinned here are reused in every later generation for the campaign, so
nobody has to repeat them (US12). GET /context shows exactly what a model
receives, which makes "why did it write that?" answerable.
"""

from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.core.deps import DB, Actor, Member, campaign_in_workspace, can_edit_campaign
from app.core.errors import errors
from app.models import Campaign, ChatMessage, ContentPiece, LLMCall, User
from app.schemas.campaigns import preview
from app.schemas.copilot import BriefSuggestion, ChatIn, ChatMessageOut, ChatReplyOut, ContextOut, PinIn, PinsOut
from app.services import campaign_context
from app.services.audit import record
from app.services.llm import LLMRouter, Message, get_llm


def draft_posts(*args, **kwargs):
    # Imported when called: campaigns and generation import this module, so a top-level import would loop.
    from app.api.v1.generation import draft_posts as _draft_posts
    return _draft_posts(*args, **kwargs)


def brief_ready(campaign) -> bool:
    from app.api.v1.campaigns import brief_check
    return brief_check(campaign).ready

router = APIRouter(prefix="/api/v1/campaigns", tags=["copilot"])
US12 = {"x-user-stories": ["US12"]}
HISTORY_TURNS = 10
MAX_PINS = 20
REPLY_TOKENS = 700  # room for models that think before answering, so replies aren't cut off mid-sentence

# A suggestion line in a copilot reply, e.g. "BRIEF audience: ML engineers building RAG agents".
# Models sometimes wrap it in ** or backticks, so those are allowed around it.
SUGGESTION_LINE = re.compile(
    r"^[\s*`>-]*BRIEF\s+(brief|objectives|audience|offer|cta)\s*:\s*(.+?)[\s*`]*$", re.IGNORECASE
)
# The longest value each field accepts (as in CampaignFields), so a suggestion always saves.
SUGGESTION_LIMITS = {"brief": 4000, "objectives": 2000, "audience": 1000, "offer": 1000, "cta": 200}

SYSTEM_PROMPT = """You are the campaign copilot in a marketing team's content studio.
Your job is to get the campaign brief ready. When the creator asks for a post, the studio drafts it
for them right away (and so does the "generate drafts" button), so you don't write posts in the chat.

How to answer:
- At most 80 words, in plain language. Short lines or a short list; no headings.
- Ask at most two questions, and only about the brief fields listed as "Missing" below. Ask nothing else.
- The brand guidelines are style rules (tone, hashtags, fonts, banned words), not facts about this
  campaign. Follow them, but never ask the creator about them.
- Use only facts from the context and this chat. Never invent prices, dates, links or claims.
- When nothing is missing, say the brief is ready and tell the creator to press "generate drafts".
- If asked to write a post, say in one line that you'll draft it as soon as the brief is complete.
- If asked to change a post, say what you'd change in a line or two, and point to the post's Refine and
  Regenerate buttons, or tell them to ask "write a new <channel> post" for a fresh draft.
- Questions about the drafted posts are answered from "Current posts" below.
- When the creator gives a fact every post must keep that is not a brief field (a date, a speaker,
  a venue), suggest pinning their message.

Filling the brief:
When the creator's messages give a value for a brief field, put it at the very end of your reply,
each on its own line, exactly in this form:
BRIEF <field>: <value>
<field> is one of: brief (the goal), objectives, audience, offer, cta (the call to action).
Write the value as it should read in the brief, in one sentence. Suggest each field at most once,
and never a value the brief already has.

{context}"""


# "write a linkedin post", "draft posts for instagram and x", "create a tweet", "generate content"...
DRAFT_VERBS = re.compile(r"\b(write|create|draft|make|generate|produce|prepare|come up with|give me)\b", re.IGNORECASE)
DRAFT_NOUNS = re.compile(r"\b(posts?|drafts?|captions?|copy|tweets?|content|newsletter|article|blog)\b", re.IGNORECASE)
# "don't write posts yet", "no need to draft", "before you write anything": the creator is not asking for drafts.
NEGATION = re.compile(r"\b(don'?t|do not|doesn'?t|not yet|no need|never|without|before (?:you |we )?(?:write|draft))\b",
                      re.IGNORECASE)
# "what content should we create?", "should the post mention the price?": a question, not a request.
# "can/could/would you write..." is a polite request and still drafts.
QUESTION_START = re.compile(r"^\s*(what|which|why|how|when|where|who|whom|whose|should|shall|is|are|was|were|does|do|"
                            r"did|has|have|will|would (?!you)|could (?!you)|can (?!you))\b", re.IGNORECASE)
# "make the copy shorter", "tweak the caption": a change to the current post, which the studio's refine does.
EDITING = re.compile(r"\b(shorter|longer|softer|punchier|warmer|formal|casual|rephrase|reword|tweak|edit|change|fix|"
                     r"improve|polish|shorten|lengthen|tone)\b", re.IGNORECASE)
CHANNEL_WORDS = {
    "linkedin": r"linked\s?in",
    "instagram": r"instagram|insta|\big\b",
    "facebook": r"facebook|\bfb\b",
    "x": r"\bx\b|twitter|tweets?",
    "blog": r"\bblog",
    "email": r"e-?mail|newsletter",
}


def draft_request(message: str, campaign: Campaign) -> list[str] | None:
    """The campaign channels the message asks to draft (all of them if it names none); None if it isn't a request.

    A request is a drafting verb followed by something to draft ("write a LinkedIn post"). A negation, a question
    ("what should we create?") or a change to the current post ("make the copy shorter") goes to the copilot
    instead, which answers it in the chat.
    """
    verb = DRAFT_VERBS.search(message)
    noun = DRAFT_NOUNS.search(message, verb.end()) if verb else None
    if not (verb and noun):
        return None
    if NEGATION.search(message) or QUESTION_START.search(message) or EDITING.search(message):
        return None
    named = [ch for ch, pattern in CHANNEL_WORDS.items() if re.search(pattern, message, re.IGNORECASE)]
    return [ch for ch in campaign.channels if ch in named] or list(campaign.channels)


def _drafted_reply(pieces: list[ContentPiece]) -> str:
    lines = [f"Done: I drafted {len(pieces)} post{'s' if len(pieces) != 1 else ''}. Each has three options to choose from."]
    for piece in pieces:
        body = piece.current_version.body if piece.current_version else ""
        lines.append(f"- {CHANNEL_NAMES.get(piece.channel, piece.channel)}: {preview(body)}")
    lines.append("Pick an option, edit or refine it, then send it for review.")
    return "\n".join(lines)


CHANNEL_NAMES = {"linkedin": "LinkedIn", "instagram": "Instagram", "facebook": "Facebook", "x": "X", "blog": "Blog",
                 "email": "Email"}


POST_CONTEXT_CHARS = 400  # per post, so a long blog post doesn't crowd out the brief


def posts_context(campaign: Campaign) -> str:
    """The campaign's posts as the copilot sees them, so it can answer follow-up questions about the drafts."""
    lines = []
    for piece in campaign.pieces:
        body = " ".join((piece.current_version.body if piece.current_version else "").split())
        if body:
            body = body if len(body) <= POST_CONTEXT_CHARS else body[: POST_CONTEXT_CHARS - 1] + "…"
            lines.append(f"- {CHANNEL_NAMES.get(piece.channel, piece.channel)} ({piece.status}): {body}")
    return "\n\nCurrent posts:\n" + "\n".join(lines) if lines else ""


def _editable(db, actor: Actor, campaign_id: int) -> Campaign:
    campaign = campaign_in_workspace(db, actor, campaign_id)
    if not can_edit_campaign(actor, campaign):
        raise HTTPException(403, "Only the campaign's Creator or a Manager can do this")
    return campaign


def split_suggestions(text: str) -> tuple[str, list[BriefSuggestion]]:
    """Take the "BRIEF field: value" lines out of a reply: the text to show, and one suggestion per field."""
    shown, found = [], {}
    for line in text.splitlines():
        match = SUGGESTION_LINE.match(line)
        if not match:
            shown.append(line)
            continue
        field, value = match.group(1).lower(), match.group(2).strip()
        if value and len(value) <= SUGGESTION_LIMITS[field]:
            found[field] = value  # a later line for the same field wins
    content = "\n".join(shown).strip() or "Here's what I'd add to the brief:"
    return content, [BriefSuggestion(field=f, value=v) for f, v in found.items()]


def messages_out(db, campaign: Campaign) -> list[ChatMessageOut]:
    authors = {u.id: u.email for u in db.scalars(
        select(User).where(User.id.in_({m.author_id for m in campaign.messages if m.author_id}))
    )}
    out = []
    for m in campaign.messages:
        # Replies are stored as the model wrote them; suggestions are split out when they're read.
        content, suggestions = split_suggestions(m.content) if m.role == "assistant" else (m.content, [])
        out.append(ChatMessageOut(id=m.id, role=m.role, content=content, suggestions=suggestions,
                                  author=authors.get(m.author_id), at=m.created_at))
    return out


@router.get(
    "/{campaign_id}/chat", response_model=list[ChatMessageOut], responses=errors(401, 403, 404), openapi_extra=US12,
    summary="The copilot conversation for a campaign, oldest first",
)
def get_chat(campaign_id: int, actor: Member, db: DB):
    return messages_out(db, campaign_in_workspace(db, actor, campaign_id))


@router.post(
    "/{campaign_id}/chat", response_model=ChatReplyOut, responses=errors(401, 403, 404, 429),
    openapi_extra={"x-user-stories": ["US12", "US1"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Ask the copilot about the brief (the campaign's Creator or a Manager)",
    description="Calls the first available model provider (OpenRouter, then Groq, then Gemini; an offline model "
                "answers if none works). Uses one of the workspace's generations; 429 when the quota is used up.",
)
def chat(campaign_id: int, body: ChatIn, actor: Member, db: DB, llm: Annotated[LLMRouter, Depends(get_llm)]):
    campaign = _editable(db, actor, campaign_id)
    channels = draft_request(body.message, campaign)
    if channels is not None and brief_ready(campaign):
        return _draft_from_chat(db, actor, campaign, channels, body.message, llm)
    context = campaign_context.build(campaign)
    history = [Message(m.role, m.content) for m in campaign.messages[-HISTORY_TURNS:]]
    system = SYSTEM_PROMPT.format(context=context.text) + posts_context(campaign)
    prompt = [Message("system", system), *history, Message("user", body.message)]
    reply = llm.complete(db, actor.workspace, prompt, purpose="copilot", campaign_id=campaign.id,
                         max_tokens=REPLY_TOKENS)
    campaign.messages.append(ChatMessage(role="user", content=body.message, author_id=actor.id))
    campaign.messages.append(ChatMessage(role="assistant", content=reply.text))
    db.commit()
    return ChatReplyOut(messages=messages_out(db, campaign), provider=reply.provider, model=reply.model,
                        fallback_used=reply.fallback_used)


def _draft_from_chat(db, actor: Actor, campaign: Campaign, channels: list[str], message: str,
                     llm: LLMRouter) -> ChatReplyOut:
    """Draft the posts the creator asked for, and answer in the chat with what was written."""
    try:
        pieces = draft_posts(db, llm, actor, campaign, channels, request=message)
        reply = _drafted_reply(pieces)
    except HTTPException as exc:
        if exc.status_code not in (409, 422, 429):
            raise
        pieces, reply = [], f"I couldn't draft that: {exc.detail}"
    campaign.messages.append(ChatMessage(role="user", content=message, author_id=actor.id))
    campaign.messages.append(ChatMessage(role="assistant", content=reply))
    db.commit()
    last = db.scalars(select(LLMCall).where(LLMCall.campaign_id == campaign.id, LLMCall.success.is_(True))
                      .order_by(LLMCall.id.desc())).first()
    return ChatReplyOut(messages=messages_out(db, campaign), provider=last.provider if last and pieces else "none",
                        model=last.model if last and pieces else "", fallback_used=bool(last and last.fallback_used),
                        drafted=[p.id for p in pieces])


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
