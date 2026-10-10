"""Deterministic brand/channel checks run on every draft.

Each flag: {"code", "severity": "error"|"warn", "message", "fix"} where `fix`
is an instruction the UI can send to the tweak endpoint.
"""

import re

from ..models.brand_kit import BrandKit

# (min chars, max chars, max hashtags)
CHANNEL_LIMITS: dict[str, tuple[int, int, int]] = {
    "blog": (600, 12000, 5),
    "linkedin": (150, 3000, 3),
    "facebook": (40, 1500, 3),
    "instagram": (20, 2200, 30),
    "x": (10, 280, 2),
    "email": (150, 4000, 0),
}

_HASHTAG = re.compile(r"(?<!\w)#\w+")


def brand_flags(channel: str, body: str, brand: BrandKit | None) -> list[dict]:
    flags: list[dict] = []
    lo, hi, max_tags = CHANNEL_LIMITS.get(channel, (0, 100000, 10))
    n = len(body.strip())
    if n > hi:
        flags.append({
            "code": "too_long", "severity": "error",
            "message": f"{n} chars — {channel} limit is {hi}",
            "fix": f"Shorten to under {hi} characters, keep the hook.",
        })
    elif n < lo:
        flags.append({
            "code": "too_short", "severity": "warn",
            "message": f"{n} chars — aim for at least {lo} on {channel}",
            "fix": f"Expand to at least {lo} characters with one concrete detail.",
        })
    tags = _HASHTAG.findall(body)
    if len(tags) > max_tags:
        flags.append({
            "code": "hashtags", "severity": "warn",
            "message": f"{len(tags)} hashtags — keep it to {max_tags} on {channel}",
            "fix": f"Use at most {max_tags} hashtags.",
        })
    if brand is not None:
        lower = body.lower()
        for word in brand.banned_words or []:
            if word and re.search(rf"\b{re.escape(word.lower())}\b", lower):
                flags.append({
                    "code": "banned_word", "severity": "error",
                    "message": f"Uses banned word “{word}”",
                    "fix": f"Remove the word “{word}” and rephrase naturally.",
                })
    return flags
