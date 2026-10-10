import asyncio
import json
import re
from typing import Awaitable, Callable

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.brand_kit import BrandKit
from ..models.campaign import Campaign
from ..models.content import ContentPiece, ContentVersion, LLMCall
from . import context_memory
from .brand_check import brand_flags
from .llm.router import LLMRouter
from .workflow import IllegalTransition, log_audit, transition

CHANNEL_CONSTRAINTS = {
    "blog": "long-form article style (600+ words), clear headings, SEO-friendly.",
    "linkedin": "professional tone, 150-300 words, hook in the first line, no more than 3 hashtags.",
    "facebook": "casual friendly tone, 80-150 words, conversational, one clear CTA.",
    "instagram": "short and punchy, under 60 words, energetic, end with relevant hashtags.",
    "x": "a single post under 270 characters, sharp hook, at most 2 hashtags.",
    "email": "newsletter email: a 'Subject:' line first, then a short greeting, 120-250 words, one CTA.",
}

OPTION_COUNT = 3
OPTION_DELIM = "---OPTION---"
_DELIM_RE = re.compile(r"^\s*-{2,}\s*OPTION\s*\d*\s*-{2,}\s*$", re.IGNORECASE | re.MULTILINE)
_LABEL_RE = re.compile(r"^\s*(?:\*\*)?option\s*\d+\s*[:.)-]?(?:\*\*)?\s*", re.IGNORECASE)
SELECTABLE_STATUSES = ("draft", "changes_requested", "rejected")

Progress = Callable[[str, str], Awaitable[None] | None]


def split_options(text: str) -> list[str]:
    """Split an LLM response into copy options; falls back to one option."""
    parts = [_LABEL_RE.sub("", p, count=1).strip() for p in _DELIM_RE.split(text)]
    parts = [p for p in parts if p]
    return parts[:OPTION_COUNT] or [text.strip()]


def default_visual(body: str, gradient: int = 0) -> dict:
    """Overlay text for the gradient image card: first sentence of the copy."""
    for line in body.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line or line.lower().startswith("subject:"):
            continue
        m = re.match(r"(.+?[.!?])(\s|$)", line)
        text = m.group(1) if m and len(m.group(1)) >= 12 else line
        if len(text) > 90:
            text = text[:90].rsplit(" ", 1)[0] + "…"
        return {"gradient": gradient, "text": text}
    return {"gradient": gradient, "text": ""}


def parse_core(text: str) -> dict:
    """Best-effort parse of the core-message JSON; keeps raw text either way."""
    core: dict = {"text": text.strip(), "key_points": [], "facts": [], "cta": "", "audience": ""}
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
        except ValueError:
            data = None
        if isinstance(data, dict):
            for key in ("key_points", "facts"):
                val = data.get(key)
                if isinstance(val, str):
                    val = [val]
                if isinstance(val, list):
                    core[key] = [str(v) for v in val if v][:8]
            for key in ("cta", "audience", "headline"):
                if isinstance(data.get(key), str):
                    core[key] = data[key]
    return core


def core_prompt_text(core: dict) -> str:
    if not core.get("key_points"):
        return core.get("text", "")
    lines = [f"Headline: {core.get('headline', '')}"] if core.get("headline") else []
    lines.append("Key points: " + "; ".join(core["key_points"]))
    if core.get("facts"):
        lines.append("Facts: " + "; ".join(core["facts"]))
    if core.get("audience"):
        lines.append(f"Audience: {core['audience']}")
    if core.get("cta"):
        lines.append(f"CTA: {core['cta']}")
    return "\n".join(lines)


def _brand_brief(brand: BrandKit | None) -> str:
    if brand is None:
        return "No brand kit. Use a neutral, clear tone."
    parts = [f"Brand: {brand.name}."]
    if brand.tone:
        parts.append(f"Tone: {brand.tone}.")
    if brand.banned_words:
        parts.append(f"Avoid these words: {', '.join(brand.banned_words)}.")
    if brand.glossary:
        terms = ", ".join(f"{k}={v}" for k, v in brand.glossary.items())
        parts.append(f"Glossary: {terms}.")
    if brand.hashtags:
        parts.append(f"Preferred hashtags: {' '.join(brand.hashtags)}.")
    if brand.cta_style:
        parts.append(f"CTA style: {brand.cta_style}.")
    return " ".join(parts)


def _grounding(channel: str, options: list[str], selected: int, brand: BrandKit | None,
               citations: list[str], visual: dict) -> dict:
    return {
        "citations": citations,
        "flags": brand_flags(channel, options[selected], brand),
        "options": options,
        "selected": selected,
        "visual": visual,
    }


async def _notify(progress: Progress | None, key: str, state: str) -> None:
    if progress is None:
        return
    res = progress(key, state)
    if asyncio.iscoroutine(res):
        await res


async def _brand_for(db: AsyncSession, campaign_id: str) -> BrandKit | None:
    campaign = await db.get(Campaign, campaign_id)
    if campaign and campaign.brand_kit_id:
        return await db.get(BrandKit, campaign.brand_kit_id)
    return None


async def _persist_attempts(db: AsyncSession, attempts: list[dict]) -> None:
    for a in attempts:
        db.add(LLMCall(**a))


async def generate_campaign_content(
    db: AsyncSession,
    campaign: Campaign,
    channels: list[str],
    user_id: str,
    llm: LLMRouter,
    progress: Progress | None = None,
) -> tuple[dict, list[ContentPiece]]:
    """Two-stage generation: one structured core message, then all channels
    in parallel (each returns OPTION_COUNT options). Replaces earlier drafts."""
    brand = await db.get(BrandKit, campaign.brand_kit_id) if campaign.brand_kit_id else None
    ctx = context_memory.get_context(campaign)
    pinned = list(ctx.get("pinned_facts", []))
    facts = "\n".join(f"- {f}" for f in pinned)
    attempts: list[dict] = []

    await _notify(progress, "core", "running")
    core_text = await llm.generate(
        f"Campaign: {campaign.title}\n"
        f"Brief: {campaign.brief or ''}\n"
        f"Objectives: {campaign.objectives or ''}\n"
        f"Conversation summary: {ctx.get('summary', '')}\n"
        f"Known facts:\n{facts or '(none)'}\n"
        "Return ONLY a JSON object with keys: headline (string), key_points "
        "(3-5 strings), facts (strings, only from Known facts), audience "
        "(string), cta (string).",
        system="You are a content strategist. Be concise and factual.",
        campaign_id=campaign.id,
        attempts=attempts,
    )
    core_message = parse_core(core_text)
    await _notify(progress, "core", "done")
    core_for_prompt = core_prompt_text(core_message)

    async def one(channel: str) -> list[str]:
        await _notify(progress, channel, "running")
        raw = await llm.generate(
            f"Core message:\n{core_for_prompt}\n"
            f"Channel: {channel}\n"
            f"Constraint: {CHANNEL_CONSTRAINTS.get(channel, 'concise, on-brand copy.')}\n"
            f"{_brand_brief(brand)}\n"
            f"Write {OPTION_COUNT} distinct {channel} options, each with a different hook or angle. "
            f"Separate options with a line containing only {OPTION_DELIM}. "
            "No preamble, no numbering, no commentary.",
            system=f"You are a {channel} copywriter.",
            campaign_id=campaign.id,
            attempts=attempts,
        )
        await _notify(progress, channel, "done")
        return split_options(raw)

    results = await asyncio.gather(*(one(c) for c in channels), return_exceptions=True)
    await _persist_attempts(db, attempts)
    failed = [c for c, r in zip(channels, results) if isinstance(r, BaseException)]
    if len(failed) == len(channels):
        await db.commit()
        raise results[0]  # type: ignore[misc]

    # Earlier untouched drafts for these channels are superseded.
    old = await db.execute(
        select(ContentPiece).where(
            ContentPiece.campaign_id == campaign.id,
            ContentPiece.status == "draft",
            ContentPiece.channel.in_(channels),
        )
    )
    for piece in old.scalars().all():
        piece.status = "archived"
        await log_audit(db, piece_id=piece.id, campaign_id=campaign.id, actor_id=user_id,
                        from_status="draft", to_status="archived", comment="superseded by new generation")

    pieces: list[ContentPiece] = []
    for i, (channel, options) in enumerate(zip(channels, results)):
        if isinstance(options, BaseException):
            continue
        piece = ContentPiece(campaign_id=campaign.id, channel=channel, status="draft")
        db.add(piece)
        await db.flush()
        version = ContentVersion(
            piece_id=piece.id,
            version_number=1,
            body=options[0],
            core_message=core_message,
            grounding=_grounding(channel, options, 0, brand, pinned, default_visual(options[0], i)),
            created_by=user_id,
        )
        db.add(version)
        await db.flush()
        piece.current_version_id = version.id
        await log_audit(db, piece_id=piece.id, campaign_id=campaign.id, actor_id=user_id,
                        from_status=None, to_status="draft", comment="created")
        pieces.append(piece)

    note = f"Generated {len(pieces)} channel drafts × {OPTION_COUNT} options."
    if failed:
        note += f" Failed: {', '.join(failed)}."
    ctx = context_memory.append_turn(ctx, "assistant", note)
    campaign.context = dict(ctx)
    await db.commit()
    for piece in pieces:
        await db.refresh(piece)
    return core_message, pieces


async def _new_version(
    db: AsyncSession, piece: ContentPiece, user_id: str, llm: LLMRouter, instruction: str, system: str
) -> ContentVersion:
    current = await db.get(ContentVersion, piece.current_version_id) if piece.current_version_id else None
    brand = await _brand_for(db, piece.campaign_id)
    core = (current.core_message if current else None) or {}
    raw = await llm.generate(
        f"Core message:\n{core_prompt_text(core)}\n"
        f"Channel: {piece.channel}\n"
        f"Constraint: {CHANNEL_CONSTRAINTS.get(piece.channel, '')}\n"
        f"{_brand_brief(brand)}\n"
        f"Previous version:\n{current.body if current else '(none)'}\n"
        f"Instruction: {instruction}\n"
        f"Write {OPTION_COUNT} revised options that keep the core message and follow the instruction. "
        f"Separate options with a line containing only {OPTION_DELIM}. No commentary.",
        system=system,
        campaign_id=piece.campaign_id,
        db=db,
    )
    options = split_options(raw)
    max_vn = (
        await db.execute(
            select(func.max(ContentVersion.version_number)).where(ContentVersion.piece_id == piece.id)
        )
    ).scalar() or 0
    prev_visual = ((current.grounding or {}).get("visual") if current else None) or {"gradient": 0}
    visual = {**prev_visual, "text": default_visual(options[0])["text"]}
    citations = list(((current.grounding or {}).get("citations") or [])) if current else []
    version = ContentVersion(
        piece_id=piece.id,
        version_number=max_vn + 1,
        body=options[0],
        core_message=core or None,
        grounding=_grounding(piece.channel, options, 0, brand, citations, visual),
        created_by=user_id,
    )
    db.add(version)
    await db.flush()
    piece.current_version_id = version.id
    await db.commit()
    await db.refresh(version)
    return version


async def regenerate_piece(
    db: AsyncSession,
    piece: ContentPiece,
    user_id: str,
    llm: LLMRouter,
    feedback: str | None = None,
) -> ContentVersion:
    if piece.status not in ("changes_requested", "rejected"):
        raise IllegalTransition(
            f"Regenerate allowed only from changes_requested/rejected, not '{piece.status}'"
        )
    await transition(db, piece, "regenerating", actor_id=user_id, comment=feedback)
    version = await _new_version(
        db, piece, user_id, llm,
        f"Reviewer feedback: {feedback or '(none)'}",
        f"You are a {piece.channel} copywriter revising a draft.",
    )
    await transition(db, piece, "in_review", actor_id=user_id, comment="regenerated")
    return version


async def tweak_piece(
    db: AsyncSession, piece: ContentPiece, user_id: str, llm: LLMRouter, instruction: str
) -> ContentVersion:
    """Quick remix ('shorter', 'punchier', a brand-flag fix…) before review."""
    if piece.status not in SELECTABLE_STATUSES:
        raise IllegalTransition(f"Tweaks are only allowed before review, not '{piece.status}'")
    return await _new_version(
        db, piece, user_id, llm, instruction,
        f"You are a {piece.channel} copywriter revising a draft.",
    )


async def select_option(
    db: AsyncSession,
    piece: ContentPiece,
    index: int | None,
    visual: dict | None,
    body: str | None = None,
) -> None:
    """Pick an option, hand-edit the copy, and/or restyle the visual (in place)."""
    if piece.status not in SELECTABLE_STATUSES:
        raise IllegalTransition(f"Options can only be changed before review, not '{piece.status}'")
    version = await db.get(ContentVersion, piece.current_version_id)
    if version is None:
        raise IllegalTransition("Piece has no version yet")
    grounding = dict(version.grounding or {})
    options = list(grounding.get("options") or [version.body])
    selected = grounding.get("selected", 0)
    if index is not None:
        if not 0 <= index < len(options):
            raise IllegalTransition(f"Option {index} does not exist")
        selected = index
        version.body = options[index]
        grounding["visual"] = {
            **(grounding.get("visual") or {"gradient": 0}),
            "text": default_visual(options[index])["text"],
        }
    if body is not None:
        if not body.strip():
            raise IllegalTransition("Copy cannot be empty")
        version.body = body
        options[selected] = body
    if visual is not None:
        grounding["visual"] = {**(grounding.get("visual") or {}), **visual}
    grounding["options"] = options
    grounding["selected"] = selected
    grounding["flags"] = brand_flags(piece.channel, version.body, await _brand_for(db, piece.campaign_id))
    version.grounding = grounding
    await db.commit()
