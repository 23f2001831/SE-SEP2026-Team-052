"""Asking a model for JSON on behalf of one agent role."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Campaign
from app.services import campaign_context
from app.services.generation import read_answer
from app.services.llm import WRITING_TEMPERATURE, Completion, LLMRouter, Message


def ask_json(db: Session, llm: LLMRouter, campaign: Campaign, role: str, ask: str, *, purpose: str,
             max_tokens: int, prefer: list[str], temperature: float = WRITING_TEMPERATURE,
             ) -> tuple[dict | None, Completion]:
    """One call as ``role`` (the system prompt's first line), with the campaign's context.

    Returns the JSON object in the answer (None when only the offline model answered or there
    was no JSON) and the completion, so the caller can record which provider and model spoke.
    """
    context = campaign_context.build(campaign).text
    system = (f"{role}\n- Follow the brand guidelines and the saved corrections exactly.\n"
              "- Use only facts from the context. Never invent prices, dates, numbers or claims.\n"
              f"- Reply with JSON only, no other text.\n\n{context}")
    reply = llm.complete(db, campaign.workspace, [Message("system", system), Message("user", ask)],
                         purpose=purpose, campaign_id=campaign.id, max_tokens=max_tokens, prefer=prefer,
                         json_mode=True, temperature=temperature)
    if reply.provider == "fake":
        return None, reply
    return read_answer(db, reply.text), reply
