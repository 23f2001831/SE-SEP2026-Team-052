import re

from sqlalchemy.ext.asyncio import AsyncSession

from ..models.brand_kit import BrandKit
from ..models.campaign import Campaign
from ..models.content import ContentPiece, ContentVersion
from . import context_memory
from .llm.router import LLMRouter
from .workflow import log_audit

CHANNEL_CONSTRAINTS = {
    "blog": "long-form article style (600+ words), clear headings, SEO-friendly.",
    "linkedin": "professional tone, 150-300 words, hook in the first line, no more than 3 hashtags.",
    "facebook": "casual friendly tone, 80-150 words, conversational, one clear CTA.",
    "instagram": "short and punchy, under 60 words, energetic, end with relevant hashtags.",
}


OPTION_COUNT = 3
OPTION_DELIM = "---OPTION---"
_DELIM_RE = re.compile(r"^\s*-{2,}\s*OPTION\s*\d*\s*-{2,}\s*$", re.IGNORECASE | re.MULTILINE)
_LABEL_RE = re.compile(r"^\s*(?:\*\*)?option\s*\d+\s*[:.)-]?(?:\*\*)?\s*", re.IGNORECASE)


def split_options(text: str) -> list[str]:
    """Split an LLM response into copy options; falls back to one option."""
    parts = [_LABEL_RE.sub("", p, count=1).strip() for p in _DELIM_RE.split(text)]
    parts = [p for p in parts if p]
    return parts[:OPTION_COUNT] or [text.strip()]


def default_visual(body: str, gradient: int = 0) -> dict:
    """Overlay text for the gradient image card: first meaningful line."""
    for line in body.splitlines():
        line = line.strip().lstrip("#").strip()
        if not line:
            continue
        m = re.match(r"(.+?[.!?])(\s|$)", line)
        text = m.group(1) if m and len(m.group(1)) >= 12 else line
        if len(text) > 90:
            text = text[:90].rsplit(" ", 1)[0] + "…"
        return {"gradient": gradient, "text": text}
    return {"gradient": gradient, "text": ""}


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


async def generate_campaign_content(
    db: AsyncSession,
    campaign: Campaign,
    channels: list[str],
    user_id: str,
    llm: LLMRouter,
) -> tuple[dict, list[ContentPiece]]:
    brand = None
    if campaign.brand_kit_id:
        brand = await db.get(BrandKit, campaign.brand_kit_id)

    ctx = context_memory.get_context(campaign)
    facts = "\n".join(f"- {f}" for f in ctx.get("pinned_facts", []))

    core_prompt = (
        f"Campaign: {campaign.title}\n"
        f"Brief: {campaign.brief or ''}\n"
        f"Objectives: {campaign.objectives or ''}\n"
        f"Known facts:\n{facts or '(none)'}\n"
        "Extract the core message as JSON-ish text with keys: "
        "key_points, facts, cta."
    )
    core_text = await llm.generate(
        core_prompt,
        system="You are a content strategist. Be concise and factual.",
        campaign_id=campaign.id,
        db=db,
    )
    core_message = {"text": core_text}

    pieces: list[ContentPiece] = []
    for channel in channels:
        constraint = CHANNEL_CONSTRAINTS.get(channel, "concise, on-brand copy.")
        variant_prompt = (
            f"Core message: {core_text}\n"
            f"Channel: {channel}\n"
            f"Constraint: {constraint}\n"
            f"{_brand_brief(brand)}\n"
            f"Write {OPTION_COUNT} distinct {channel} options, each with a different hook or angle. "
            f"Separate options with a line containing only {OPTION_DELIM}. "
            "No preamble, no numbering, no commentary."
        )
        raw = await llm.generate(
            variant_prompt,
            system=f"You are a {channel} copywriter.",
            campaign_id=campaign.id,
            db=db,
        )
        options = split_options(raw)
        body = options[0]
        grounding: dict = {
            "citations": [],
            "flags": [],
            "options": options,
            "selected": 0,
            "visual": default_visual(body, len(pieces)),
        }
        if facts:
            grounding["citations"] = list(ctx.get("pinned_facts", []))
        piece = ContentPiece(
            campaign_id=campaign.id, channel=channel, status="draft"
        )
        db.add(piece)
        await db.flush()
        version = ContentVersion(
            piece_id=piece.id,
            version_number=1,
            body=body,
            core_message=core_message,
            grounding=grounding,
            created_by=user_id,
        )
        db.add(version)
        await db.flush()
        piece.current_version_id = version.id
        await log_audit(
            db,
            piece_id=piece.id,
            campaign_id=campaign.id,
            actor_id=user_id,
            from_status=None,
            to_status="draft",
            comment="created",
        )
        pieces.append(piece)

    ctx = context_memory.append_turn(
        ctx, "assistant", f"Generated {len(pieces)} variants: {', '.join(channels)}."
    )
    campaign.context = dict(ctx)
    await db.commit()
    for piece in pieces:
        await db.refresh(piece)
    return core_message, pieces


async def regenerate_piece(
    db: AsyncSession,
    piece: ContentPiece,
    user_id: str,
    llm: LLMRouter,
    feedback: str | None = None,
) -> ContentVersion:
    from sqlalchemy import func, select

    from .workflow import transition

    if piece.status not in ("changes_requested", "rejected"):
        from .workflow import IllegalTransition

        raise IllegalTransition(
            f"Regenerate allowed only from changes_requested/rejected, "
            f"not '{piece.status}'"
        )
    await transition(
        db, piece, "regenerating", actor_id=user_id, comment=feedback
    )
    current = None
    if piece.current_version_id:
        current = await db.get(ContentVersion, piece.current_version_id)
    max_vn = (
        await db.execute(
            select(func.max(ContentVersion.version_number)).where(
                ContentVersion.piece_id == piece.id
            )
        )
    ).scalar() or 0
    prompt = (
        f"Rewrite this {piece.channel} copy.\n"
        f"Previous version:\n{current.body if current else '(none)'}\n"
        f"Reviewer feedback: {feedback or '(none)'}\n"
        "Keep the core message, address the feedback."
    )
    body = await llm.generate(
        prompt,
        system=f"You are a {piece.channel} copywriter revising a draft.",
        campaign_id=piece.campaign_id,
        db=db,
    )
    version = ContentVersion(
        piece_id=piece.id,
        version_number=max_vn + 1,
        body=body,
        core_message=current.core_message if current else None,
        grounding={
            "citations": [],
            "flags": [],
            "options": [body],
            "selected": 0,
            "visual": {
                **((current.grounding or {}).get("visual") or default_visual(body)),
                "text": default_visual(body)["text"],
            }
            if current
            else default_visual(body),
        },
        created_by=user_id,
    )
    db.add(version)
    await db.flush()
    piece.current_version_id = version.id
    await db.commit()
    await db.refresh(piece)
    await transition(
        db, piece, "in_review", actor_id=user_id, comment="regenerated"
    )
    await db.refresh(version)
    return version


SELECTABLE_STATUSES = ("draft", "changes_requested", "rejected")


async def select_option(
    db: AsyncSession,
    piece: ContentPiece,
    index: int | None,
    visual: dict | None,
) -> None:
    """Pick one generated option and/or update the image overlay (in place)."""
    from .workflow import IllegalTransition

    if piece.status not in SELECTABLE_STATUSES:
        raise IllegalTransition(
            f"Options can only be changed before review, not '{piece.status}'"
        )
    version = await db.get(ContentVersion, piece.current_version_id)
    if version is None:
        raise IllegalTransition("Piece has no version yet")
    grounding = dict(version.grounding or {})
    options = list(grounding.get("options") or [version.body])
    if index is not None:
        if not 0 <= index < len(options):
            raise IllegalTransition(f"Option {index} does not exist")
        version.body = options[index]
        grounding["selected"] = index
        grounding["visual"] = {
            **(grounding.get("visual") or {"gradient": 0}),
            "text": default_visual(options[index])["text"],
        }
    if visual is not None:
        grounding["visual"] = {**(grounding.get("visual") or {}), **visual}
    grounding["options"] = options
    version.grounding = grounding
    await db.commit()
