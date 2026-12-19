"""Writing notifications (US9): who gets told what, in one place.

Each function adds rows to the session; the route that calls it commits, so a
notification is saved only if the action it describes is saved too. Nobody is
notified about their own action.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Campaign, ContentPiece, Membership, Notification, User

def send(db: Session, user_ids: Iterable[int | None], text: str, link: str = "", *, skip: int | None = None) -> None:
    """One notification for each person in user_ids, except `skip` (whoever did the action)."""
    for user_id in dict.fromkeys(i for i in user_ids if i is not None and i != skip):
        db.add(Notification(user_id=user_id, text=text[:300], link=link[:200]))


def members(db: Session, workspace_id: int, roles: Iterable[str]) -> list[int]:
    """Members of a workspace holding one of ``roles`` whose accounts are active."""
    return list(db.scalars(
        select(Membership.user_id).join(User)
        .where(Membership.workspace_id == workspace_id, Membership.role.in_(list(roles)), User.status == "active")
    ))


def reviewers(db: Session, campaign: Campaign) -> list[int]:
    """Who reviews a post sent for review: the campaign's Approvers (main and helping) who are still active
    Approvers in the workspace, or the Managers when it has none."""
    assigned = {campaign.approver_id} | {h.user_id for h in campaign.helpers if h.role == "approver"}
    approvers = [i for i in members(db, campaign.workspace_id, ["approver"]) if i in assigned]
    return approvers or members(db, campaign.workspace_id, ["manager"])


def managers(db: Session, workspace_id: int) -> list[int]:
    return members(db, workspace_id, ["manager"])


def post_link(piece: ContentPiece) -> str:
    """The campaign studio, opened on this post."""
    return f"/campaigns/{piece.campaign_id}?post={piece.id}"


def post_name(piece: ContentPiece) -> str:
    return f"{piece.channel.capitalize()} post in {piece.campaign.title}"


def author_id(piece: ContentPiece) -> int | None:
    """Who wrote the post's first version."""
    return piece.versions[0].created_by_id if piece.versions else None
