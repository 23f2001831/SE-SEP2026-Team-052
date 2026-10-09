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
            f"Write the {channel} variant now."
        )
        body = await llm.generate(
            variant_prompt,
            system=f"You are a {channel} copywriter.",
            campaign_id=campaign.id,
            db=db,
        )
        grounding: dict = {"citations": [], "flags": []}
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
        grounding={"citations": [], "flags": []},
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
