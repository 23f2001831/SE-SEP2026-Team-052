"""The context every model call for a campaign starts from (US3, US12).

It joins the brand kit's guidelines and saved corrections, the campaign brief
and the facts pinned in the copilot into one block of text, so a correction
saved once is reused in every later generation for that brand. The brand part
is kept under a budget (about 1,000 tokens, M1 A8): long lists are cut, and the
result says what was left out instead of silently dropping it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models import BrandKit, Campaign

BRAND_BUDGET_TOKENS = 1000

BRIEF_FIELDS = [
    ("brief", "Goal"),
    ("objectives", "Objectives"),
    ("audience", "Audience"),
    ("offer", "Offer"),
    ("cta", "Call to action"),
    ("notes", "The Manager's notes (follow them)"),
]
NEEDED = {"brief": "the goal", "audience": "the audience", "offer": "the offer", "cta": "the call to action"}


def approx_tokens(text: str) -> int:
    """A rough token count (about 4 characters a token), good enough for budgeting."""
    return (len(text) + 3) // 4


@dataclass
class CampaignContext:
    brand_lines: list[str]
    campaign_lines: list[str]
    pinned: list[str]
    corrections: list[str]
    missing: list[str]
    left_out: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        parts = []
        if self.brand_lines:
            parts.append("Brand guidelines:\n" + "\n".join(f"- {line}" for line in self.brand_lines))
        if self.corrections:
            parts.append("Saved corrections (always follow):\n" + "\n".join(f"- {c}" for c in self.corrections))
        parts.append("Campaign brief:\n" + "\n".join(f"- {line}" for line in self.campaign_lines))
        if self.pinned:
            parts.append("Pinned facts (keep in every draft):\n" + "\n".join(f"- {p}" for p in self.pinned))
        if self.missing:
            parts.append("\n".join(f"Missing: {m}" for m in self.missing))
        if self.left_out:
            parts.append("Left out to fit the budget: " + "; ".join(self.left_out))
        return "\n\n".join(parts)

    @property
    def tokens(self) -> int:
        return approx_tokens(self.text)


def _kit_lines(kit: BrandKit) -> list[tuple[str, list[str]]]:
    """Each guideline as (label, items), in the order they matter most."""
    return [
        ("Brand", [kit.name]),
        ("Tone", [kit.tone] if kit.tone else []),
        ("Never use", list(kit.banned_words)),
        ("Call-to-action style", [kit.cta_style] if kit.cta_style else []),
        ("Glossary", list(kit.glossary)),
        ("Hashtags", list(kit.hashtags)),
        ("Colours", list(kit.palette)),
        ("Fonts", [f"{f.get('name', '')} ({f.get('usage', '')})".replace(" ()", "") for f in kit.fonts]),
    ]


def _fit(groups: list[tuple[str, list[str]]], budget: int) -> tuple[list[str], list[str]]:
    """Lines within the token budget, cutting items from the end of each group, and what was cut."""
    lines, left_out, used = [], [], 0
    for label, items in groups:
        kept: list[str] = []
        for item in items:
            candidate = f"{label}: {', '.join(kept + [item])}"
            if used + approx_tokens(candidate) > budget:
                break
            kept.append(item)
        if kept:
            line = f"{label}: {', '.join(kept)}"
            lines.append(line)
            used += approx_tokens(line)
        if len(kept) < len(items):
            left_out.append(f"{len(items) - len(kept)} {label.lower()} item(s)")
    return lines, left_out


def build(campaign: Campaign, kit: BrandKit | None = None) -> CampaignContext:
    kit = kit if kit is not None else campaign.brand_kit
    brand_lines, left_out = _fit(_kit_lines(kit), BRAND_BUDGET_TOKENS) if kit else ([], [])
    corrections = [c.text for c in kit.corrections] if kit else []
    campaign_lines = [f"Title: {campaign.title}"]
    campaign_lines += [f"{label}: {getattr(campaign, name)}" for name, label in BRIEF_FIELDS if getattr(campaign, name)]
    campaign_lines.append(f"Channels: {', '.join(campaign.channels)}")
    missing = [label for name, label in NEEDED.items() if not getattr(campaign, name)]
    return CampaignContext(brand_lines=brand_lines, campaign_lines=campaign_lines, pinned=list(campaign.pinned),
                           corrections=corrections, missing=missing, left_out=left_out)
