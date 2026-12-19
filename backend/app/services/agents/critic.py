"""The critic: plain-code checks first, then a second model's scores and what to fix."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Campaign
from app.services import brand_check
from app.services.agents.base import ask_json
from app.services.generation import CHANNEL_WORDS
from app.services.llm import SCORING_TEMPERATURE, LLMRouter

# What the critic scores, each from 1 (poor) to 5 (ready to publish)
RUBRIC = {
    "on_brand_tone": "sounds like the brand guidelines describe",
    "clarity": "easy to follow, one clear message",
    "channel_fit": "the length, format and style the channel expects",
    "facts_only_from_brief": "every fact, number and claim comes from the context",
    "cta": "ends with the campaign's call to action",
}
PASS_MARK = 4  # every score must reach this
WORD_SLACK = (0.8, 1.2)  # a draft may be 20% outside the channel's word range before it is flagged


@dataclass
class Verdict:
    scores: dict[str, int] | None  # None when no model scored it (only the code checks ran)
    passed: bool
    fix: list[str]
    flags: list[dict[str, str]]
    provider: str
    model: str
    offline: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def score(self) -> int | None:
        """The scores as one number out of 100, for the rounds panel and the scorecard."""
        return total(self.scores)


def total(scores: dict[str, int] | None) -> int | None:
    return round(100 * sum(scores.values()) / (5 * len(scores))) if scores else None


def code_checks(text: str, channel: str, campaign: Campaign) -> list[dict[str, str]]:
    """The brand checker (banned words, characters, hashtags) plus the channel's word range."""
    flags = brand_check.check(text, channel, campaign.brand_kit)
    low, high = CHANNEL_WORDS[channel]
    words = len(text.split())
    if words < low * WORD_SLACK[0]:
        flags.append({"kind": "length", "message": f"{words} words; {channel} posts should have {low} to {high}"})
    elif words > high * WORD_SLACK[1]:
        flags.append({"kind": "length", "message": f"{words} words; {channel} posts should have {low} to {high}"})
    return flags


def passes(scores: dict[str, int] | None, flags: list[dict]) -> bool:
    """The pass rule, in code: no flags from the checks, and every score at least PASS_MARK.

    A draft no model scored never passes: the code checks alone can't say it reads well.
    """
    if flags or scores is None:
        return False
    return all(value >= PASS_MARK for value in scores.values())


def rubric_for(feedback: str) -> dict[str, str]:
    """RUBRIC, plus a sixth point when the creator gave an instruction: did the draft do what they asked?"""
    if not feedback:
        return dict(RUBRIC)
    return {**RUBRIC, "follows_instruction": f'does what the creator asked: "{feedback}"'}


def review(db: Session, llm: LLMRouter, campaign: Campaign, channel: str, text: str,
           writer_provider: str, feedback: str = "") -> Verdict:
    """Check ``text``, then ask a model other than the writer's to score it against the rubric.

    With ``feedback`` the critic also scores whether the draft follows that instruction, so a draft that
    ignores what the creator asked can't pass.
    """
    flags = code_checks(text, channel, campaign)
    points = rubric_for(feedback)
    rubric = "\n".join(f'- "{key}": {meaning}' for key, meaning in points.items())
    ask = (f"Score this {channel} post from 1 to 5 on each point below. {PASS_MARK} or more means ready to publish.\n"
           f"{rubric}\n\nThen list at most three changes that would raise the lowest scores, each one specific "
           "enough to act on (quote the words to change). If a fact isn't in the context, say so.\n\n"
           f"Post:\n{text}\n\n"
           'Reply as JSON: {"scores": {' + ", ".join(f'"{k}": 1-5' for k in points) + '}, "fix": ["...", "..."]}')
    # Ask a different provider from the writer's first, so a model doesn't grade its own writing.
    prefer = [p for p in settings.critic_providers if p != writer_provider] + [writer_provider]
    answer, reply = ask_json(db, llm, campaign, "You are a strict editor reviewing another writer's post.", ask,
                             purpose="ai_critic", max_tokens=900, prefer=prefer, temperature=SCORING_TEMPERATURE)

    scores = _scores(answer, points)
    fix = [str(f).strip() for f in (answer or {}).get("fix", []) if str(f).strip()][:3] if scores else []
    fix += [flag["message"] for flag in flags]  # the checks' findings go to the writer too
    notes = []
    if scores is None:
        notes.append("No second model scored this draft, so only the code checks ran.")
    elif reply.provider == writer_provider:
        notes.append("The critic used the same provider as the writer; add a second provider's key for an "
                     "independent review.")
    return Verdict(scores=scores, passed=passes(scores, flags), fix=fix, flags=flags,
                   provider=reply.provider, model=reply.model, offline=scores is None, notes=notes)


NOT_WRITTEN = "No model wrote this draft, so it wasn't sent to the critic; only the code checks ran."
CHECKS_FAILED = "The code checks found problems, so the draft can't pass and wasn't sent to the critic."


def checks_only(campaign: Campaign, channel: str, text: str, note: str = NOT_WRITTEN) -> Verdict:
    """The code checks without a model, for a draft where a critic's scores would change nothing: no model wrote
    it (offline, or the model declined), or the checks already failed it. Their findings go back to the writer."""
    flags = code_checks(text, channel, campaign)
    return Verdict(scores=None, passed=False, fix=[flag["message"] for flag in flags], flags=flags,
                   provider="fake", model="offline", offline=True, notes=[note])


def _scores(answer: dict | None, points: dict[str, str]) -> dict[str, int] | None:
    """Every rubric score as a whole number from 1 to 5, or None if the answer doesn't have them all."""
    raw = (answer or {}).get("scores")
    if not isinstance(raw, dict):
        return None
    scores = {}
    for key in points:
        try:
            scores[key] = min(5, max(1, int(raw[key])))
        except (KeyError, TypeError, ValueError):
            return None
    return scores
