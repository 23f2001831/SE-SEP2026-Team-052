"""The writer: one draft of one post, or a revision of the last draft."""

from __future__ import annotations

import json
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Campaign
from app.services import generation
from app.services.agents.base import ask_json
from app.services.llm import LLMRouter


@dataclass
class Draft:
    text: str
    provider: str
    model: str
    offline: bool  # True when the offline writer built it, because no model gave a usable answer


def write(db: Session, llm: LLMRouter, campaign: Campaign, channel: str, core: dict, *,
          previous: str = "", fix: list[str] | None = None, feedback: str = "") -> Draft:
    """A draft for ``channel``. With ``previous``, a revision of it that fixes ``fix`` and follows ``feedback``."""
    ask = (f"Core message: {json.dumps(core)}\n\n"
           f"Write one {channel} post: {generation.CHANNEL_RULES[channel]}. Keep the core message and every pinned "
           "fact, and end with the call to action.\n")
    if previous:
        ask += f"\nYour last draft:\n{previous}\n\nRevise it rather than starting again.\n"
    if fix:
        ask += "An editor asked for these changes, which you must make:\n" + "".join(f"- {f}\n" for f in fix)
    if feedback:
        ask += f'\nThe creator\'s instruction, which comes first: "{feedback}"\n'
    ask += '\nReply as JSON: {"text": "..."}'

    answer, reply = ask_json(db, llm, campaign, f"You are the brand's {channel} copywriter.", ask,
                             purpose="ai_writer", max_tokens=generation.CHANNEL_TOKENS[channel] + 200,
                             prefer=settings.writer_providers)
    text = answer.get("text") if answer else None
    if isinstance(text, str) and text.strip():
        return Draft(generation.fit(text.strip(), channel), reply.provider, reply.model, offline=False)

    # No usable answer: the offline writer, and the route says so (never a silent fallback).
    generation.note_offline(db, generation.OFFLINE_NOTICE if reply.provider == "fake"
                            else generation.UNREADABLE_NOTICE)
    text = previous or generation.offline_options(campaign, channel, core)[0]
    return Draft(generation.fit(text, channel), "fake", "offline", offline=True)
