"""Writing posts with a language model (US2, US5, US6, US7).

Two stages, as in the M2 design:

  Stage 1, core_message(): one call turns the brief into a core message
  (a headline, three key points, the audience and the call to action).
  Stage 2, channel_options(): one call writes three options for every channel,
  all from that core message, so every channel says the same thing.

After that, refine() rewrites one post in one way (shorter, punchier, more
formal, add a stat), and regenerating one post reuses stage 2 for its channel.

Every prompt starts from campaign_context, so the brand kit, saved corrections
and pinned facts reach the model (US3, US12). The model is asked for JSON. If
the answer isn't usable, or only the offline model answered, the offline
writer at the bottom builds the same shape from the brief, so the studio
always gets drafts (M1 A7) and tests never need the network. Whatever writes
the text, fit() keeps it within the channel's hashtag and length limits.
"""

from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

from app.models import Campaign
from app.services import campaign_context
from app.services.brand_check import CHANNEL_LIMITS
from app.services.llm import LLMRouter, Message

OPTIONS_PER_CHANNEL = 3

SYSTEM_PROMPT = """You write marketing posts for a brand's content team.
- Follow the brand guidelines and the saved corrections exactly.
- Use only facts from the context. Never invent prices, dates, numbers or claims.
- Keep every pinned fact.
- Reply with JSON only, no other text.

{context}"""

CHANNEL_RULES = {
    "blog": 'a title line starting with "# ", then 150 to 250 words in short paragraphs, no hashtags',
    "linkedin": "professional, 60 to 150 words, up to 5 hashtags at the end",
    "instagram": "friendly, under 80 words, one or two emoji are fine, up to 3 hashtags at the end",
    "facebook": "conversational, under 100 words, up to 3 hashtags at the end",
}

REFINEMENTS = {
    "shorter": ("about half as long", "shorter"),
    "punchier": ("punchier: a stronger first line and shorter sentences", "punchier"),
    "formal": ("more formal, without slang or exclamation marks", "more formal"),
    "stat": ("include one number from the context; if there is none, write [add a stat] instead of inventing one",
             "added a stat"),
}


# ---------- the three things the routes call ----------


def core_message(db: Session, llm: LLMRouter, campaign: Campaign) -> dict:
    """Stage 1: the campaign's core message, as {"headline", "key_points", "audience", "cta"}."""
    ask = ('Write the core message for this campaign as JSON: {"headline": "...", "key_points": ["...", "...", '
           '"..."], "audience": "...", "cta": "..."}. The headline is under 12 words. Give exactly 3 key points, '
           "each under 15 words.")
    answer = _ask_json(db, llm, campaign, ask, purpose="core_message", max_tokens=400)
    core = _clean_core(answer) if answer else None
    return core or offline_core(campaign)


def channel_options(db: Session, llm: LLMRouter, campaign: Campaign, channels: list[str], core: dict,
                    feedback: str = "", attempt: int = 0) -> dict[str, list[str]]:
    """Stage 2: three options for each channel, all from the core message, each within its channel's limits."""
    rules = "\n".join(f"- {ch}: {CHANNEL_RULES[ch]}" for ch in channels)
    shape = ", ".join(f'"{ch}": ["...", "...", "..."]' for ch in channels)
    ask = (f"Core message: {json.dumps(core)}\n\n"
           f"Write {OPTIONS_PER_CHANNEL} different options for each channel below. Each option keeps the core "
           f"message and the pinned facts and ends with the call to action. Give each option a different angle.\n"
           f"{rules}\n")
    if feedback:
        ask += f'\nThe creator\'s feedback on the last draft, which you must follow: "{feedback}"\n'
    ask += f"\nReply as JSON: {{{shape}}}"
    answer = _ask_json(db, llm, campaign, ask, purpose="variants", max_tokens=600 + 700 * len(channels)) or {}

    result = {}
    for channel in channels:
        written = answer.get(channel)
        if isinstance(written, list) and len([t for t in written if isinstance(t, str) and t.strip()]) >= 2:
            options = [t.strip() for t in written if isinstance(t, str) and t.strip()][:OPTIONS_PER_CHANNEL]
        else:
            options = offline_options(campaign, channel, core, attempt)
        result[channel] = [fit(text, channel) for text in options]
    return result


def refine(db: Session, llm: LLMRouter, campaign: Campaign, channel: str, body: str, kind: str) -> tuple[str, str]:
    """One post rewritten in one way. Returns the new text and the version note, e.g. "shorter"."""
    instruction, note = REFINEMENTS[kind]
    ask = (f'Rewrite this {channel} post to be {instruction}. Keep its facts, the pinned facts and the call to '
           f'action. Reply as JSON: {{"text": "..."}}\n\nPost:\n{body}')
    answer = _ask_json(db, llm, campaign, ask, purpose="refine", max_tokens=900)
    text = answer.get("text") if answer else None
    if not isinstance(text, str) or not text.strip():
        text = offline_refine(body, kind)
    return fit(text.strip(), channel), note


# ---------- talking to the model ----------


def _ask_json(db: Session, llm: LLMRouter, campaign: Campaign, ask: str, *, purpose: str,
              max_tokens: int) -> dict | None:
    """Ask the model and read the JSON object in its answer. None if only the offline model answered or no JSON."""
    context = campaign_context.build(campaign).text
    messages = [Message("system", SYSTEM_PROMPT.format(context=context)), Message("user", ask)]
    reply = llm.complete(db, campaign.workspace, messages, purpose=purpose, campaign_id=campaign.id,
                         max_tokens=max_tokens)
    if reply.provider == "fake":
        return None  # the offline model chats; it doesn't write JSON, so the offline writer takes over
    return parse_json(reply.text)


def parse_json(text: str) -> dict | None:
    """The first JSON object in a model's answer, even inside ```json fences or after a sentence."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _clean_core(answer: dict) -> dict | None:
    points = [str(p).strip() for p in answer.get("key_points", []) if str(p).strip()] if isinstance(
        answer.get("key_points"), list) else []
    headline = str(answer.get("headline", "")).strip()
    if not headline or not points:
        return None
    return {"headline": headline, "key_points": points[:3],
            "audience": str(answer.get("audience", "")).strip(), "cta": str(answer.get("cta", "")).strip()}


# ---------- keeping text within a channel's limits ----------

_HASHTAG = re.compile(r"(?<![\w#])#\w+")


def fit(text: str, channel: str) -> str:
    """Drop hashtags beyond the channel's limit, then cut to its length limit at a word."""
    limit = CHANNEL_LIMITS[channel]
    seen = 0

    def keep_or_drop(match: re.Match) -> str:
        nonlocal seen
        seen += 1
        return match.group(0) if seen <= limit.hashtags else ""

    text = _HASHTAG.sub(keep_or_drop, text)
    text = re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", text)).strip()
    if len(text) > limit.chars:
        cut = text.rfind(" ", 0, limit.chars - 1)
        text = text[: cut if cut > 0 else limit.chars - 1].rstrip(",.;: ") + "…"
    return text


# ---------- the offline writer: same shapes, built from the brief ----------


def offline_core(campaign: Campaign) -> dict:
    # The offer is the headline, so the key points come from everything else (never repeating the headline).
    points = [p for p in [*campaign.pinned, campaign.brief, campaign.objectives] if p][:3]
    return {"headline": _clip(campaign.offer or campaign.title, 80),
            "key_points": [_clip(p, 100) for p in points] or [campaign.title],
            "audience": campaign.audience or "our audience",
            "cta": campaign.cta or "Find out more"}


def offline_options(campaign: Campaign, channel: str, core: dict, attempt: int = 0) -> list[str]:
    """Three simple drafts for a channel. `attempt` rotates their order, so regenerating gives a new first option."""
    head, cta, audience = core["headline"], core["cta"], core["audience"]
    points = core["key_points"]
    kit = campaign.brand_kit
    tags = " ".join(t if t.startswith("#") else f"#{t}" for t in (kit.hashtags if kit else []))
    if channel == "blog":
        body = "\n\n".join(points)
        drafts = [f"# {head}\n\n{body}\n\n{cta}.",
                  f"# What's new for {audience}\n\n{head}.\n\n{body}\n\n{cta}.",
                  f"# {len(points)} things to know\n\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(points, 1))
                  + f"\n\n{cta}."]
    else:
        lines = "\n".join(f"• {p}" for p in points)
        drafts = [f"{head}\n\n{lines}\n\n{cta} {tags}",
                  f"For {audience}: {head.rstrip('.')}.\n\n{points[0]}\n\n{cta} {tags}",
                  f"{points[0]}\n\n{head}. {cta}. {tags}"]
    shift = attempt % len(drafts)
    return [d.strip() for d in drafts[shift:] + drafts[:shift]]


def offline_refine(body: str, kind: str) -> str:
    if kind == "shorter":
        tags = " ".join(_HASHTAG.findall(body))
        sentences = re.split(r"(?<=[.!?])\s+", _HASHTAG.sub("", body).strip())
        return " ".join(sentences[: max(1, (len(sentences) + 1) // 2)]) + (f" {tags}" if tags else "")
    if kind == "punchier":
        return re.sub(r"(?<=[.!?]) +", "\n", body)  # one sentence per line
    if kind == "formal":
        for informal, formal in {"we're": "we are", "it's": "it is", "don't": "do not", "can't": "cannot",
                                 "you're": "you are", "here's": "here is", "!": "."}.items():
            # Keep a capital letter at the start of a sentence: "It's" becomes "It is".
            body = re.sub(re.escape(informal), lambda m, f=formal: f[0].upper() + f[1:] if m.group(0)[0].isupper()
                          else f, body, flags=re.IGNORECASE)
        return body
    return f"{body}\n\n[add a stat]"  # "stat": never invent a number


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
