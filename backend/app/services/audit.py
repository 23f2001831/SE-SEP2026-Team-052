"""Writing to the append-only audit log.

Call ``record`` in the same transaction as the change it describes, so the
change and its record are saved together or not at all.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditLog, Campaign, ContentPiece, ContentVersion, User


def record(
    db: Session,
    actor: User | None,
    verb: str,
    *,
    workspace_id: int | None,
    target: str = "",
    campaign: Campaign | None = None,
    piece: ContentPiece | None = None,
    version: ContentVersion | None = None,
    from_status: str | None = None,
    to_status: str | None = None,
    comment: str = "",
) -> AuditLog:
    if piece is not None and campaign is None:
        campaign = piece.campaign
    row = AuditLog(
        workspace_id=workspace_id,
        actor_id=actor.id if actor else None,
        verb=verb,
        target=target[:200],
        campaign_id=campaign.id if campaign else None,
        piece_id=piece.id if piece else None,
        version_id=version.id if version else None,
        channel=piece.channel if piece else None,
        from_status=from_status,
        to_status=to_status,
        comment=comment,
    )
    db.add(row)
    return row
