"""The image critic: a vision model scores each AI image, and a weak one is drawn once more with its fixes.

Like the writer-critic loop for text, but shorter, as images are slow: at most two rounds.
1. An image service draws the image (services/images.py).
2. A vision model on OpenRouter looks at it and scores 1-5: does it show what was asked, does it sit
   with the brand colours, is it free of text and watermarks, is it clean (no warped hands or faces,
   room for a headline). For a change, it also scores whether the change was made.
3. Every score 4 or more passes. Otherwise the image is drawn again with the critic's fixes, checked
   again, and the better of the two is kept.

The critic never blocks: if no vision model answers, the image is kept and marked "not checked".
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass

import httpx2
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LLMCall, Workspace
from app.services.generation import parse_json
from app.services.images import ImageRouter, MadeImage, colour_names, small_copy

RUBRIC = {
    "matches_post": "shows what was asked for and suits a social post",
    "brand_colours": "uses the brand colours, or sits well with them",
    "no_text": "has no letters, words, logos or watermarks (5 = none at all)",
    "clean": "no warped faces, hands or objects, and a calm area where a headline could go",
}
PASS_AT = 4
MAX_ROUNDS = 2


@dataclass
class Verdict:
    model: str
    scores: dict[str, int]
    fix: list[str]

    @property
    def score(self) -> int:
        """Out of 100, like the text critic's."""
        return round(sum(self.scores.values()) / (5 * len(self.scores)) * 100)

    @property
    def passed(self) -> bool:
        return all(v >= PASS_AT for v in self.scores.values())


def rubric_for(change: str) -> dict[str, str]:
    """The points to score; a change request adds whether the change was made."""
    return {**RUBRIC, "follows_change": f'made the change that was asked for: "{change}"'} if change else dict(RUBRIC)


class ImageCritic:
    """Asks each vision model in turn to score an image, logging every attempt (purpose "image_critic")."""

    def __init__(self, models: list[str], key: str, client: httpx2.Client | None = None):
        self.models, self._key = models, key
        self._client = client or httpx2.Client(timeout=settings.image_timeout_seconds)

    def review(self, db: Session, workspace: Workspace, image: MadeImage, *, asked: str, palette: list[str],
               channel: str, change: str = "", campaign_id: int | None = None) -> Verdict | None:
        """The first vision model's scores and fixes, or None if none answered (or no generation is left)."""
        if not self._key or workspace.generations_used >= workspace.generation_quota:
            return None
        points = rubric_for(change)
        colours = ", ".join(f"{name}" for name in colour_names(palette)) or "none given"
        ask = (f"You are a strict art director checking an image made for a {channel} post.\n"
               f"It was asked to show: {asked}\nBrand colours: {colours}\n"
               f"Score each point from 1 (bad) to 5 (great):\n"
               + "\n".join(f"- {key}: {meaning}" for key, meaning in points.items())
               + "\nList up to 3 short fixes for the image maker, empty if none are needed.\n"
               'Reply as JSON only: {"scores": {' + ", ".join(f'"{k}": 1-5' for k in points) + '}, "fix": ["..."]}')
        small = small_copy(image)  # a 512 px copy: enough to judge, a fraction of the vision tokens
        data_url = f"data:{small.content_type};base64,{base64.b64encode(small.data).decode()}"
        for model in self.models:
            started = time.monotonic()
            error = ""
            try:
                res = self._client.post(
                    "https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": f"Bearer {self._key}"},
                    json={"model": model, "max_tokens": 1500, "reasoning": {"effort": "low", "exclude": True},
                          "messages": [{"role": "user", "content": [
                              {"type": "text", "text": ask}, {"type": "image_url", "image_url": {"url": data_url}}]}]})
                if res.status_code != 200:
                    error = f"openrouter answered {res.status_code}"
                else:
                    answer = parse_json(res.json()["choices"][0]["message"].get("content") or "")
                    verdict = _verdict(model, answer, points)
                    if verdict is None:
                        error = "the critic's answer had no usable scores"
            except (httpx2.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                error = f"openrouter: {type(exc).__name__}"
            db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose="image_critic",
                           provider="openrouter", model=model, latency_ms=int((time.monotonic() - started) * 1000),
                           fallback_used=model != self.models[0], success=not error, error=error[:500]))
            if not error:
                workspace.generations_used += 1
                return verdict
        return None


def _verdict(model: str, answer: dict | None, points: dict[str, str]) -> Verdict | None:
    """Scores for every point, each a whole number 1-5, or None if the answer doesn't have them."""
    raw = (answer or {}).get("scores")
    if not isinstance(raw, dict):
        return None
    scores = {}
    for key in points:
        value = raw.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 <= value <= 5:
            return None
        scores[key] = int(round(value))
    fix = [str(f).strip() for f in (answer or {}).get("fix") or [] if str(f).strip()][:3]
    return Verdict(model, scores, fix)


critic = ImageCritic(settings.image_critic_models, settings.provider_keys.get("openrouter", ""))


def get_image_critic() -> ImageCritic:
    """FastAPI dependency, so tests can swap in their own critic."""
    return critic


@dataclass
class Checked:
    image: MadeImage
    prompt: str  # the prompt of the kept image, so a later change builds on it
    critique: dict | None


def _round(number: int, made: MadeImage, verdict: Verdict | None) -> dict:
    return {"round": number, "maker": made.provider, "maker_model": made.model,
            "critic_model": verdict.model if verdict else None,
            "scores": verdict.scores if verdict else None, "score": verdict.score if verdict else None,
            "passed": verdict.passed if verdict else None, "fix": verdict.fix if verdict else []}


def make_checked(db: Session, makers: ImageRouter, judge: ImageCritic, workspace: Workspace, prompt: str,
                 size: tuple[int, int], *, asked: str, palette: list[str], channel: str, base: bytes | None = None,
                 change: str = "", campaign_id: int | None = None) -> Checked:
    """Draw the image, have it checked, and draw it once more with the fixes if it didn't pass."""
    made = makers.make(db, workspace, prompt, size, base=base, change=change, campaign_id=campaign_id)
    prompt_used = f"{prompt} Change: {change}." if change else prompt
    review = dict(asked=asked, palette=palette, channel=channel, change=change, campaign_id=campaign_id)
    verdict = judge.review(db, workspace, made, **review)
    rounds = [_round(1, made, verdict)]
    kept = (made, prompt_used, verdict, 1)
    redraw_failed = False

    if verdict and not verdict.passed and _worth_redrawing(made, verdict):
        fixes = "; ".join(verdict.fix) or "follow the brief more closely"
        try:
            again = makers.make(db, workspace, prompt_used, size, base=made.data, change=fixes, campaign_id=campaign_id)
        except HTTPException:
            again, redraw_failed = None, True  # no service or no quota for a second try: keep the first image
        if again is not None:
            second = judge.review(db, workspace, again, **review)
            rounds.append(_round(2, again, second))
            if second is None or second.passed or second.score >= verdict.score:
                kept = (again, f"{prompt_used} Fix: {fixes}.", second, 2)

    image, kept_prompt, final, number = kept
    if not any(r["scores"] for r in rounds):
        return Checked(image, kept_prompt, {"rounds": rounds, "kept_round": number, "checked": False,
                                            "notes": "No vision model answered, so the image wasn't checked."})
    notes = []
    if redraw_failed:
        notes.append("The critic asked for a redraw, but no image service could make one, so the first image was kept.")
    if image.provider == "pollinations" and not settings.image_keys.get("pollinations"):
        notes.append("Pollinations without a key adds a watermark, so 'no text' can't pass; add a Cloudflare key.")
    return Checked(image, kept_prompt, {
        "rounds": rounds, "kept_round": number, "checked": final is not None,
        "critic_model": final.model if final else None, "scores": final.scores if final else None,
        "score": final.score if final else None, "passed": final.passed if final else None,
        "fix": final.fix if final else [], "notes": " ".join(notes),
    })


def _worth_redrawing(made: MadeImage, verdict: Verdict) -> bool:
    """A redraw can't remove keyless Pollinations' watermark, so don't spend one on that alone."""
    failing = [key for key, value in verdict.scores.items() if value < PASS_AT]
    watermark_only = failing == ["no_text"] and made.provider == "pollinations" \
        and not settings.image_keys.get("pollinations")
    return not watermark_only
