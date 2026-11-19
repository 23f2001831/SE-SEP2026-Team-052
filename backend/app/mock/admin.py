"""In-memory sample workspace settings for the admin tab, one copy per workspace."""

import copy

from app.mock import is_demo_workspace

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

# Settings per workspace id; the brand-kit PR moves them onto the database.
SETTINGS: dict[int, dict] = {}


def settings_for(workspace_id: int, workspace_name: str) -> dict:
    """The demo workspace starts from the sample settings; any other starts blank."""
    if workspace_id not in SETTINGS:
        if is_demo_workspace(workspace_id):
            settings = copy.deepcopy(DEFAULT_SETTINGS)
        else:
            settings = {
                "workspace": {"name": workspace_name, "approval_mode": "single", "region": "eu-west", "plan": "starter"},
                "brand": {"name": workspace_name, "tone": "", "hashtags": [], "banned_words": [], "palette": []},
                "socials": [{"id": c, "handle": "", "connected": False} for c in ("linkedin", "instagram", "facebook")],
            }
        SETTINGS[workspace_id] = settings
    return SETTINGS[workspace_id]


def reset() -> None:
    SETTINGS.clear()
