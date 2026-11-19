from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.deps import Actor, Member
from app.mock import is_demo_workspace
from app.mock.review import POSTS

router = APIRouter(prefix="/api/v1/review", tags=["review"])

STATUSES = {"in_review", "changes_requested", "approved", "rejected"}
ACTIONS = {"approve": "approved", "request_changes": "changes_requested", "reject": "rejected"}
REVIEWER_ROLES = {"approver", "manager"}


class DecisionIn(BaseModel):
    action: Literal["approve", "request_changes", "reject"]
    reason: str = Field(min_length=3, max_length=500)


def _posts(actor: Actor) -> list[dict]:
    return POSTS if is_demo_workspace(actor.workspace_id) else []


def _find(actor: Actor, post_id: str) -> dict:
    post = next((p for p in _posts(actor) if p["id"] == post_id), None)
    if not post:
        raise HTTPException(404, "Post not found")
    return post


@router.get("/posts")
def list_posts(actor: Member, status: str | None = None):
    if status is not None and status not in STATUSES:
        raise HTTPException(422, "Unknown status")
    return [p for p in _posts(actor) if status is None or p["status"] == status]


@router.get("/posts/{post_id}")
def get_post(post_id: str, actor: Member):
    return _find(actor, post_id)


@router.post("/posts/{post_id}/decision")
def decide(post_id: str, body: DecisionIn, actor: Member):
    if actor.role not in REVIEWER_ROLES:
        raise HTTPException(403, "Only an Approver or Manager can review posts")
    reason = body.reason.strip()
    if len(reason) < 3:
        raise HTTPException(422, "A reason is required")
    post = _find(actor, post_id)
    if post["status"] != "in_review":
        raise HTTPException(409, f"Only posts in review can be decided (status={post['status']})")
    if post["author"].lower() == actor.email:
        raise HTTPException(403, "You cannot review your own post")
    post["status"] = ACTIONS[body.action]
    post["history"].append({
        "action": body.action, "status": post["status"], "reason": reason,
        "by": actor.email, "at": datetime.now(timezone.utc).isoformat(),
    })
    return post
