"""Sample review-board posts. In-memory only; resets on restart. Replaced by the review PR."""

import copy
from datetime import datetime, timedelta, timezone


def _ago(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


_DEFAULT_POSTS: list[dict] = [
    {"id": "p_2", "campaign_id": "c_1", "campaign_title": "Spring launch", "channel": "linkedin",
     "status": "in_review", "author": "creator@demo.dev",
     "body": "We're thrilled to unveil our spring line. Fresh fits, softer fabrics and a palette that feels like the first warm day of the year.",
     "submitted_at": _ago(3), "history": []},
    {"id": "p_3", "campaign_id": "c_2", "campaign_title": "Customer stories", "channel": "email",
     "status": "approved", "author": "creator@demo.dev",
     "body": "How Acme ships content 3x faster: a peek at the workflow their four-person team runs every Monday.",
     "submitted_at": _ago(30),
     "history": [{"action": "approve", "status": "approved", "reason": "Clear story, strong subject line.",
                  "by": "approver@demo.dev", "at": _ago(26)}]},
    {"id": "p_4", "campaign_id": "c_1", "campaign_title": "Spring launch", "channel": "instagram",
     "status": "changes_requested", "author": "creator@demo.dev",
     "body": "spring drop is LIVE 🌸 tap the link in bio before your bestie does",
     "submitted_at": _ago(20),
     "history": [{"action": "request_changes", "status": "changes_requested",
                  "reason": "Love the energy, but add the launch date and alt text.",
                  "by": "approver@demo.dev", "at": _ago(18)}]},
    {"id": "p_5", "campaign_id": "c_1", "campaign_title": "Spring launch", "channel": "blog",
     "status": "in_review", "author": "creator@demo.dev",
     "body": "Behind the seams: how our design team picked five colours for spring and why sage made the cut.",
     "submitted_at": _ago(6), "history": []},
    {"id": "p_6", "campaign_id": "c_2", "campaign_title": "Customer stories", "channel": "linkedin",
     "status": "rejected", "author": "creator@demo.dev",
     "body": "Our customers are the best customers in the world, full stop.",
     "submitted_at": _ago(50),
     "history": [{"action": "reject", "status": "rejected",
                  "reason": "No actual story or customer here; pick a real spotlight.",
                  "by": "manager@demo.dev", "at": _ago(48)}]},
]

POSTS: list[dict] = copy.deepcopy(_DEFAULT_POSTS)


def reset() -> None:
    POSTS[:] = copy.deepcopy(_DEFAULT_POSTS)
