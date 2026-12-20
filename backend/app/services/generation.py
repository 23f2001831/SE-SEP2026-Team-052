"""Writing posts with a language model (US2, US5, US6, US7).

Two stages, as in the M2 design:

  Stage 1, core_message(): one call turns the brief into a core message
  (a headline, three key points, the audience and the call to action). It is
  kept on the campaign and reused until the brief changes.
  Stage 2, channel_post(): one call per channel writes that channel's post from
  the core message, so every channel says the same thing. One post per call
  keeps the answer small enough for a free model to write in full.

After that, refine() rewrites one post in one way (shorter, punchier, more
formal, add a stat), and regenerating one post calls channel_post() again.

Every prompt starts from campaign_context, so the brand kit, saved corrections
and pinned facts reach the model (US3, US12). The model is asked for JSON. When
no model writes a post (no key, an unreadable answer, or the model declined),
the post keeps its text and notice() tells the route why, which tells the
creator: nothing changes silently. Whatever writes the text, fit() keeps it
within the channel's hashtag and length limits.

A version is a real change to the text, labelled by what made it (see the
NOTE constants): the template, the AI, a refinement, an edit or a suggestion.
"""

from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Campaign
from app.services import campaign_context, formatting
from app.services.brand_check import CHANNEL_LIMITS
from app.services.llm import LLMRouter, Message

SYSTEM_PROMPT = """You write marketing posts for a brand's content team.
- Follow the brand guidelines and the saved corrections exactly.
- Use only facts from the context. Never invent prices, dates, numbers or claims.
- Keep every pinned fact.
- Reply with JSON only, no other text.

{context}"""

# How long each channel's post should be, in words. The prompts ask for it and the critic checks it in code.
CHANNEL_WORDS = {"blog": (400, 700), "linkedin": (150, 300), "instagram": (60, 150), "facebook": (80, 150),
                 "bluesky": (20, 40)}

CHANNEL_RULES = {
    "blog": 'a title line starting with "# ", then {} to {} words: an opening that names the reader\'s problem, '
            'two or three short sections with their own "## " headings, and a closing paragraph with the call to '
            "action; no hashtags",
    "linkedin": "professional and specific, {} to {} words; a first line that makes people stop scrolling, short "
                "paragraphs, the call to action, then up to 5 hashtags at the end",
    "instagram": "friendly and visual, {} to {} words; one or two emoji are fine, the call to action, then up to 3 "
                 "hashtags at the end",
    "facebook": "conversational, {} to {} words; ask the reader something, give the call to action, then up to 3 "
                "hashtags at the end",
    "bluesky": "short and punchy, like a post on X: {} to {} words and under 300 characters counting hashtags; one "
               "idea, the call to action, then up to 2 hashtags at the end",
}
CHANNEL_RULES = {ch: rule.format(*CHANNEL_WORDS[ch]) for ch, rule in CHANNEL_RULES.items()}

# Room for the answer, in tokens, for one post of each channel (a word is about 1.4 tokens).
CHANNEL_TOKENS = {"blog": 1100, "linkedin": 500, "instagram": 300, "facebook": 300, "bluesky": 150}

OFFLINE_NOTICE = ("No AI model answered (no API key is set, or every provider failed), so the text wasn't "
                  "rewritten. Add a key in backend/.env for real AI drafts.")
UNREADABLE_NOTICE = "The AI's answer couldn't be read, so the text wasn't rewritten. Try again."
DECLINED_NOTICE = ("The AI declined this: “{}” Reword the instruction or the brief and try again. "
                   "Until then the text below is unchanged or built from the brief.")

# What each version's label says made it
TEMPLATE_NOTE = "template"  # built from the brief with no AI call, so the studio can say it isn't AI yet
AI_NOTE = "written by AI"
EDIT_NOTE = "edited"
LEGACY_REGENERATED = "regenerated"  # versions saved before the labels above


def rewritten_note(instruction: str) -> str:
    """The label of an AI rewrite that followed the creator's instruction."""
    return f"rewritten by AI: “{_clip(instruction, 50)}”" if instruction else AI_NOTE


def was_regenerated(notes: list[str]) -> bool:
    """Whether the AI rewrote a post after its first AI draft (the insights' regeneration rate)."""
    return sum(n == AI_NOTE or n.startswith("rewritten by AI") for n in notes) > 1 or any(
        n.startswith(LEGACY_REGENERATED) for n in notes)


REFINEMENTS = {
    "shorter": ("about half as long", "shorter"),
    "punchier": ("punchier: a stronger first line and shorter sentences", "punchier"),
    "formal": ("more formal, without slang or exclamation marks", "more formal"),
    "stat": ("include one number from the context; if there is none, write [add a stat] instead of inventing one",
             "added a stat"),
}


# ---------- the three things the routes call ----------


def core_message(db: Session, llm: LLMRouter, campaign: Campaign) -> dict | None:
    """Stage 1: the campaign's core message, as {"headline", "key_points", "audience", "cta"}, or None when no
    model wrote a usable one (the caller then works from offline_core for this request, without keeping it)."""
    ask = ('Write the core message for this campaign as JSON: {"headline": "...", "key_points": ["...", "...", '
           '"..."], "audience": "...", "cta": "..."}. The headline is under 12 words. Give exactly 3 key points, '
           "each under 15 words.")
    answer = _ask_json(db, llm, campaign, ask, purpose="core_message", max_tokens=400)
    return _clean_core(answer) if answer else None


def channel_post(db: Session, llm: LLMRouter, campaign: Campaign, channel: str, core: dict,
                 feedback: str = "") -> str | None:
    """Stage 2: one post for one channel from the core message, within the channel's limits, or None when no
    model wrote it (the notice says why, and the post keeps its text)."""
    ask = (f"Core message: {json.dumps(core)}\n\n"
           f"Write one {channel} post: {CHANNEL_RULES[channel]}. Keep the core message and the pinned facts, and "
           "end with the call to action.\n")
    if feedback:
        ask += f'\nThe creator\'s instruction, which you must follow: "{feedback}"\n'
    ask += '\nReply as JSON: {"text": "..."}'
    answer = _ask_json(db, llm, campaign, ask, purpose="draft", max_tokens=CHANNEL_TOKENS[channel] + 200)
    text = answer.get("text") if answer else None
    if not isinstance(text, str) or not text.strip():
        if answer is not None:
            note_offline(db, UNREADABLE_NOTICE)
        return None
    return fit(text.strip(), channel)


def refine(db: Session, llm: LLMRouter, campaign: Campaign, channel: str, body: str,
           kind: str) -> tuple[str, str] | None:
    """One post rewritten in one way: the new text and the version's label (e.g. "refined: shorter"), or None
    when no model rewrote it (the notice says why, and the post keeps its text)."""
    instruction, how = REFINEMENTS[kind]
    note = f"refined: {how}"
    ask = (f'Rewrite this {channel} post to be {instruction}. Keep its facts, the pinned facts and the call to '
           f'action. Reply as JSON: {{"text": "..."}}\n\nPost:\n{body}')
    answer = _ask_json(db, llm, campaign, ask, purpose="refine", max_tokens=900)
    text = answer.get("text") if answer else None
    if not isinstance(text, str) or not text.strip():
        if answer is not None:
            note_offline(db, UNREADABLE_NOTICE)
        return None
    return fit(text.strip(), channel), note


# ---------- talking to the model ----------


def _ask_json(db: Session, llm: LLMRouter, campaign: Campaign, ask: str, *, purpose: str,
              max_tokens: int) -> dict | None:
    """Ask the model and read the JSON object in its answer. None if only the offline model answered or no JSON."""
    context = campaign_context.build(campaign).text
    messages = [Message("system", SYSTEM_PROMPT.format(context=context)), Message("user", ask)]
    # Drafts are the writer's job, so ask the writer's providers first (a slow one last), like "write with AI".
    reply = llm.complete(db, campaign.workspace, messages, purpose=purpose, campaign_id=campaign.id,
                         max_tokens=max_tokens, prefer=settings.writer_providers, json_mode=True)
    if reply.provider == "fake":
        note_offline(db, OFFLINE_NOTICE)
        return None  # the offline model chats; it doesn't write JSON, so the offline writer takes over
    return read_answer(db, reply.text)


def read_answer(db: Session, text: str) -> dict | None:
    """The JSON in a model's answer, or None. When the model declined (a refusal instead of the asked-for
    JSON), the creator is told in the model's own words rather than "couldn't be read"."""
    answer = parse_json(text)
    why = declined(text, answer)
    if why:
        note_offline(db, DECLINED_NOTICE.format(why))
        return None
    return answer


def declined(text: str, answer: dict | None) -> str | None:
    """The model's refusal, if its answer is one: {"error": "I can't…"} or a short line with no JSON."""
    if answer is not None:
        said = answer.get("error") or answer.get("refusal")
        return _clip(str(said), 200) if isinstance(said, str) and said.strip() and len(answer) == 1 else None
    plain = text.strip()
    return _clip(plain, 200) if plain and len(plain) <= 300 else None


# ---------- saying when the offline writer stepped in ----------
# The note lives on the request's database session (a fresh one per request), so the route can read it
# after the writing is done without every function returning an extra value.


def note_offline(db: Session, message: str) -> None:
    """Remember that this request's text came from the offline writer. The first reason given is kept."""
    db.info.setdefault("ai_notice", message)


def notice(db: Session) -> str | None:
    """Why the offline writer was used in this request, or None if a real model wrote everything."""
    return db.info.pop("ai_notice", None)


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
    """Make Markdown show on social channels, drop hashtags beyond the limit, then cut to the length limit at a word."""
    limit = CHANNEL_LIMITS[channel]
    if channel != "blog":
        text = formatting.social_text(text)  # **bold** -> real bold letters; a blog keeps its Markdown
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


# ---------- template drafts: what a new campaign opens with ----------

def template_post(campaign: Campaign, channel: str) -> str:
    """A channel's draft built from the brief with no AI call, within the channel's limits.

    A new campaign opens with these at once; "write drafts with AI" replaces them with AI posts as new versions.
    """
    return fit(offline_post(campaign, channel, offline_core(campaign)), channel)


# ---------- the offline writer: same shapes, built from the brief ----------


def offline_core(campaign: Campaign) -> dict:
    # The offer is the headline, so the key points come from everything else (never repeating the headline).
    points = [p for p in [*campaign.pinned, campaign.brief, campaign.objectives] if p][:3]
    return {"headline": _clip(campaign.offer or campaign.title, 80),
            "key_points": [_clip(p, 100) for p in points] or [campaign.title],
            "audience": campaign.audience or "our audience",
            "cta": campaign.cta or "Find out more"}


def offline_post(campaign: Campaign, channel: str, core: dict) -> str:
    """A simple draft for a channel, built from the core message with no AI call."""
    head, cta = core["headline"], core["cta"]
    points = core["key_points"]
    kit = campaign.brand_kit
    tags = " ".join(t if t.startswith("#") else f"#{t}" for t in (kit.hashtags if kit else []))
    if channel == "blog":
        return f"# {head}\n\n" + "\n\n".join(points) + f"\n\n{cta}."
    if channel == "bluesky":  # 300 characters: one point only
        return f"{head}\n\n{points[0]}\n\n{cta} {tags}".strip()
    lines = "\n".join(f"• {p}" for p in points)
    return f"{head}\n\n{lines}\n\n{cta} {tags}".strip()


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"
