"""In-memory mock data for the M2 skeleton.

Nothing here is persisted: the store resets on every restart. A real
database, password hashing and JWTs replace this in a later milestone.
"""

import secrets
from datetime import datetime, timezone

DEMO_PASSWORD = "123456"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


USERS: dict[str, dict] = {}
PASSWORDS: dict[str, str] = {}
TOKENS: dict[str, str] = {}  # access token -> user id
REFRESH_TOKENS: dict[str, str] = {}  # refresh token -> user id (never valid as access)


def add_user(email: str, role: str, password: str = DEMO_PASSWORD) -> dict:
    user = {
        "id": f"u_{len(USERS) + 1}",
        "email": email,
        "role": role,
        "is_active": True,
        "created_at": _now(),
    }
    USERS[user["id"]] = user
    PASSWORDS[email.lower()] = password
    return user


def find_by_email(email: str) -> dict | None:
    return next((u for u in USERS.values() if u["email"].lower() == email.lower()), None)


def issue_tokens(user: dict) -> dict:
    access, refresh = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    TOKENS[access] = user["id"]
    REFRESH_TOKENS[refresh] = user["id"]
    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer", "user": user}


for _email, _role in [
    ("rishav+creator@demo.dev", "creator"),
    ("rishav+reviewer@demo.dev", "reviewer"),
    ("rishav+admin@demo.dev", "admin"),
]:
    add_user(_email, _role)

CAMPAIGNS: list[dict] = [
    {
        "id": "c_1",
        "title": "Spring launch",
        "brief": "Announce the new spring collection across every channel.",
        "channels": ["blog", "linkedin", "instagram"],
        "owner_id": "u_1",
        "created_at": _now(),
    },
    {
        "id": "c_2",
        "title": "Customer stories",
        "brief": "Monthly spotlight on how teams use the studio.",
        "channels": ["linkedin", "email"],
        "owner_id": "u_1",
        "created_at": _now(),
    },
]

PIECES: list[dict] = [
    {"id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "draft",
     "body_preview": "Spring is here, and so is our freshest collection yet...", "scheduled_at": None, "created_at": _now()},
    {"id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "in_review",
     "body_preview": "We're thrilled to unveil our spring line.", "scheduled_at": None, "created_at": _now()},
    {"id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "approved",
     "body_preview": "How Acme ships content 3x faster", "scheduled_at": None, "created_at": _now()},
]
