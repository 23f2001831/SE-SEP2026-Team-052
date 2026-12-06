"""Writing notifications (US9): who gets told what, in one place.

Each function adds rows to the session; the route that calls it commits, so a
notification is saved only if the action it describes is saved too. Nobody is
notified about their own action.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ContentPiece, Membership, Notification, User

REVIEWER_ROLES = ("approver", "manager")


def send(db: Session, user_ids: set[int], text: str, link: str, *, skip: int | None = None) -> None:
    """One notification for each person in user_ids, except `skip` (whoever did the action)."""
    for user_id in sorted(user_ids - {skip, None}):
        db.add(Notification(user_id=user_id, text=text[:300], link=link))


def author_id(piece: ContentPiece) -> int | None:
    """Who wrote the post's first version."""
    return piece.versions[0].created_by_id if piece.versions else None


def post_decided(db: Session, piece: ContentPiece, reviewer: User, verb: str, reason: str) -> None:
    """Tell the author an Approver approved, rejected or asked for changes, with the reason."""
    text = f"{reviewer.email} {verb} your {piece.channel} post in {piece.campaign.title}: “{reason}”"
    send(db, {author_id(piece)}, text, f"/campaigns/{piece.campaign_id}", skip=reviewer.id)


def post_commented(db: Session, piece: ContentPiece, commenter: User) -> None:
    """Tell the author someone commented on their post."""
    text = f"{commenter.email} commented on your {piece.channel} post in {piece.campaign.title}"
    send(db, {author_id(piece)}, text, "/review", skip=commenter.id)


def post_submitted(db: Session, piece: ContentPiece, author: User) -> None:
    """Tell every Approver and Manager in the workspace a post is waiting for review."""
    reviewers = set(db.scalars(
        select(Membership.user_id).where(Membership.workspace_id == piece.campaign.workspace_id,
                                         Membership.role.in_(REVIEWER_ROLES))
    ))
    text = f"{author.email} sent a {piece.channel} post in {piece.campaign.title} for review"
    send(db, reviewers, text, "/review", skip=author.id)
