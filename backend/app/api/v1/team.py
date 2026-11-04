"""Team tab stub: members, overview, pending invites and activity (in-memory)."""

from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr

from app import store
from app.api.v1.router import require_member

router = APIRouter(prefix="/api/v1/team")

# Mirrors frontend lib/roles MANAGEABLE.
# Only Managers manage members.
MANAGEABLE: dict[str, list[str]] = {
    "manager": ["creator", "approver", "manager"],
    "approver": [],
    "creator": [],
}

# Per-user activity counts, keyed by seed email.
_STATS = {
    "rishav+creator@demo.dev": {"campaigns": 2, "pieces": 3, "reviews": 0},
    "rishav+approver@demo.dev": {"campaigns": 0, "pieces": 0, "reviews": 4},
    "rishav+manager@demo.dev": {"campaigns": 0, "pieces": 0, "reviews": 1},
}


def _ago(minutes: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


ACTIVITY: list[dict] = [
    {"id": "a_1", "actor": "rishav+creator@demo.dev", "verb": "drafted", "target": "Spring is here, and so is our freshest collection yet...",
     "piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "at": _ago(12)},
    {"id": "a_2", "actor": "rishav+creator@demo.dev", "verb": "sent for review", "target": "We're thrilled to unveil our spring line.",
     "piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "at": _ago(47)},
    {"id": "a_3", "actor": "rishav+approver@demo.dev", "verb": "approved", "target": "How Acme ships content 3x faster",
     "piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "at": _ago(180)},
    {"id": "a_4", "actor": "rishav+creator@demo.dev", "verb": "created campaign", "target": "Customer stories",
     "piece_id": None, "campaign_id": "c_2", "channel": None, "at": _ago(60 * 26)},
]

INVITES: list[dict] = []


Role = Literal["manager", "approver", "creator"]


class InviteIn(BaseModel):
    email: EmailStr
    role: Role


def _workspace_users(user: dict) -> list[dict]:
    return [u for u in store.USERS.values() if u["workspace_id"] == user["workspace_id"]]


@router.get("/members")
def members(user: dict = Depends(require_member)):
    return [
        {**u, **_STATS.get(u["email"], {"campaigns": 0, "pieces": 0, "reviews": 0})}
        for u in _workspace_users(user)
    ]


@router.get("/overview")
def overview(user: dict = Depends(require_member)):
    team = _workspace_users(user)
    roles: dict[str, int] = {}
    for u in team:
        roles[u["role"]] = roles.get(u["role"], 0) + 1
    count = lambda s: sum(1 for p in store.PIECES if p["status"] == s)  # noqa: E731
    return {
        "members": len(team),
        "roles": roles,
        "pending_invites": len(_workspace_invites(user)),
        "posts": {"in_review": count("in_review"), "approved": count("approved"), "scheduled": count("scheduled")},
    }


@router.get("/activity")
def activity(_: dict = Depends(require_member)):
    return sorted(ACTIVITY, key=lambda a: a["at"], reverse=True)


def _workspace_invites(user: dict) -> list[dict]:
    return [i for i in INVITES if i["workspace_id"] == user["workspace_id"]]


@router.get("/invites")
def list_invites(user: dict = Depends(require_member)):
    return _workspace_invites(user)


@router.post("/invites", status_code=201)
def invite(body: InviteIn, user: dict = Depends(require_member)):
    if body.role not in MANAGEABLE.get(user["role"], []):
        raise HTTPException(403, "Only a Manager can invite people")
    email = body.email.lower()
    if store.find_by_email(email) or any(i["email"] == email for i in INVITES):
        raise HTTPException(409, "Already on the team or invited")
    inv = {"id": f"i_{len(INVITES) + 1}", "email": email, "role": body.role, "workspace_id": user["workspace_id"],
           "invited_by": user["email"], "status": "pending", "created_at": _ago(0)}
    INVITES.append(inv)
    return inv
