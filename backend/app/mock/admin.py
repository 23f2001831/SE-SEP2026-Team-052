"""In-memory mock workspace settings for the admin tab."""

import copy

DEFAULT_SETTINGS: dict = {
    "workspace": {"name": "Vibe Studio", "approval_mode": "single", "region": "eu-west", "plan": "pro"},
    "brand": {
        "name": "Vibe Studio",
        "tone": "playful, confident, no corporate speak",
        "hashtags": ["#vibestudio", "#shipit", "#genz"],
        "banned_words": ["synergy", "leverage"],
        "palette": ["#6D4AFF", "#C6FF3D", "#FF4FA3", "#4FC3FF", "#FF8A3D"],
    },
    "socials": [
        {"id": "linkedin", "handle": "@vibestudio", "connected": True},
        {"id": "instagram", "handle": "@vibe.studio", "connected": True},
        {"id": "facebook", "handle": "Vibe Studio", "connected": False},
        {"id": "x", "handle": "@vibestudio", "connected": False},
    ],
}

SETTINGS: dict = copy.deepcopy(DEFAULT_SETTINGS)


def reset() -> None:
    SETTINGS.clear()
    SETTINGS.update(copy.deepcopy(DEFAULT_SETTINGS))
