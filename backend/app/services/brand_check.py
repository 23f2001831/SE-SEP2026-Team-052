"""Deterministic brand and channel checks (the BrandChecker in the M2 class diagram).

The same text and brand kit always give the same flags, so a reviewer can
trust them and a test can pin them down. Flags warn; they never block a
decision on their own. Each flag is ``{"kind", "message"}``, the shape the
frontend shows on review cards and in the studio.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ChannelLimit:
    chars: int
    hashtags: int


CHANNEL_LIMITS: dict[str, ChannelLimit] = {
    "blog": ChannelLimit(chars=6000, hashtags=0),
    "linkedin": ChannelLimit(chars=3000, hashtags=5),
    "facebook": ChannelLimit(chars=2000, hashtags=3),
    "instagram": ChannelLimit(chars=2200, hashtags=3),
    "bluesky": ChannelLimit(chars=300, hashtags=2),  # Bluesky refuses longer posts
}

_HASHTAG = re.compile(r"(?<![\w#])#\w+")


class BrandRules(Protocol):
    """What the check needs from a brand kit (a BrandKit row or any object with these)."""

    banned_words: list[str]


def check(body: str, channel: str, kit: BrandRules | None = None) -> list[dict[str, str]]:
    """Flags for ``body`` posted on ``channel`` under ``kit``'s rules, in a stable order."""
    flags: list[dict[str, str]] = []
    plain = unicodedata.normalize("NFKC", body)  # bold letters (𝗳𝗿𝗲𝗲) read as plain ones (free)
    for word in (kit.banned_words if kit else []) or []:
        word = word.strip()
        if word and _contains_word(plain, word):
            flags.append({"kind": "banned_word", "message": f"Uses the banned word “{word}”"})
    limit = CHANNEL_LIMITS.get(channel)
    if limit is None:
        return flags
    if len(body) > limit.chars:
        flags.append({"kind": "length", "message": f"{len(body)} characters; {channel} allows {limit.chars}"})
    tags = len(_HASHTAG.findall(body))
    if tags > limit.hashtags:
        flags.append({"kind": "hashtags", "message": f"{tags} hashtags; the limit for {channel} is {limit.hashtags}"})
    return flags


def _contains_word(text: str, word: str) -> bool:
    """Whole-word, case-insensitive match. Works for phrases and hyphenated words too."""
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags=re.IGNORECASE) is not None
