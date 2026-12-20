"""Image ideas: three picture descriptions suggested from the post, so the creator doesn't start from an empty box.

One fast text call (the critic's quick model first) reads the post, the brief's audience and offer, and the brand
tone, and writes three ideas from different angles. Each one is a description for the image box: a concrete
subject, a setting, and the light and mood, 15 to 40 words. The image prompt then adds the rest (where the empty
space goes, the style, the brand colours by name), so the ideas leave those out.

With no model, one idea is built from the brief in code, so the button always gives something.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ContentPiece
from app.services import generation
from app.services.agents.base import ask_json
from app.services.llm import LLMRouter

ANGLES = {
    "people": "a person from the audience using or enjoying it, in a real everyday place",
    "product": "the product or offer up close, as the hero of the picture",
    "idea": "a simple graphic or symbolic scene that stands for the post's main idea",
}
MAX_WORDS = 40
OFFLINE_NOTICE = "No AI model answered, so this idea was built from the brief. Add a key in backend/.env for more."
UNREADABLE_NOTICE = "The AI's answer couldn't be read, so this idea was built from the brief. Try again."


def suggest(db: Session, llm: LLMRouter, piece: ContentPiece) -> tuple[list[dict[str, str]], str | None]:
    """Up to three ideas as [{"angle", "description"}], and a notice when they came from the brief alone."""
    campaign = piece.campaign
    post = piece.current_version.body if piece.current_version else ""
    angles = "\n".join(f'- "{key}": {meaning}' for key, meaning in ANGLES.items())
    ask = (f"Suggest three pictures for this {piece.channel} post, one for each angle:\n{angles}\n\n"
           "Each is one description for an image model, 15 to 40 words, most important first: a concrete subject "
           "doing something, the setting, then the light and mood. Only things a camera could see. Leave out "
           "text, words, logos, colours, the style and the layout (those are added later).\n\n"
           f"Post:\n{post}\n\n"
           'Reply as JSON: {"ideas": [{"angle": "people", "description": "..."}, '
           '{"angle": "product", "description": "..."}, {"angle": "idea", "description": "..."}]}')
    answer, reply = ask_json(db, llm, campaign, "You are an art director who briefs image models.", ask,
                             purpose="image_ideas", max_tokens=500, prefer=settings.critic_providers)
    ideas = _clean(answer)
    if ideas:
        return ideas, None
    if reply.provider == "fake":
        return [offline_idea(piece)], OFFLINE_NOTICE
    # The model declined (its reason is noted by ask_json) or wrote something else
    return [offline_idea(piece)], generation.notice(db) or UNREADABLE_NOTICE


def _clean(answer: dict | None) -> list[dict[str, str]]:
    """The ideas with a known angle and a description, each cut to MAX_WORDS, in the order of ANGLES."""
    raw = (answer or {}).get("ideas")
    if not isinstance(raw, list):
        return []
    found: dict[str, str] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        angle, text = item.get("angle"), item.get("description")
        if angle in ANGLES and isinstance(text, str) and text.strip() and angle not in found:
            found[angle] = " ".join(text.split()[:MAX_WORDS]).rstrip(".,;") + "."
    return [{"angle": angle, "description": found[angle]} for angle in ANGLES if angle in found]


def offline_idea(piece: ContentPiece) -> dict[str, str]:
    """One "people" idea from the brief alone: who the audience is and what the offer is about."""
    campaign = piece.campaign
    who = generation._clip(campaign.audience or "a happy customer", 60).rstrip(".")
    about = generation._clip(campaign.offer or campaign.title, 60).rstrip(".")
    return {"angle": "people",
            "description": f"{who[0].upper()}{who[1:]}, smiling and relaxed, enjoying {about[0].lower()}{about[1:]}, "
                           "in a bright everyday setting, warm natural light, upbeat mood."}
