"""Object-level access rules.

Read: campaign owner, reviewers and admins.
Write (edit, generate, submit, schedule): campaign owner or admin.
Rule (approve / reject / request changes): reviewer or admin who does NOT own
the campaign — nobody approves their own work.
"""

from fastapi import HTTPException, status
from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.campaign import Campaign
from ..models.content import ContentPiece
from ..models.user import User

STAFF = ("reviewer", "admin")


def is_staff(user: User) -> bool:
    return user.role in STAFF


def can_read(user: User, campaign: Campaign) -> bool:
    return is_staff(user) or campaign.owner_id == user.id


def can_write(user: User, campaign: Campaign) -> bool:
    return user.role == "admin" or campaign.owner_id == user.id


def scope_campaigns(stmt: Select, user: User) -> Select:
    return stmt if is_staff(user) else stmt.where(Campaign.owner_id == user.id)


def scope_pieces(stmt: Select, user: User) -> Select:
    if is_staff(user):
        return stmt
    return stmt.join(Campaign, Campaign.id == ContentPiece.campaign_id).where(
        Campaign.owner_id == user.id
    )


async def campaign_for(
    db: AsyncSession, campaign_id: str, user: User, *, write: bool = False
) -> Campaign:
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None or not can_read(user, campaign):
        raise HTTPException(status_code=404, detail="Campaign not found")
    if write and not can_write(user, campaign):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the campaign owner or an admin can do this",
        )
    return campaign


async def piece_for(
    db: AsyncSession, piece_id: str, user: User, *, write: bool = False
) -> ContentPiece:
    piece = await db.get(ContentPiece, piece_id)
    if piece is None:
        raise HTTPException(status_code=404, detail="Content piece not found")
    await campaign_for(db, piece.campaign_id, user, write=write)
    return piece


async def assert_can_rule(db: AsyncSession, piece: ContentPiece, user: User) -> None:
    if not is_staff(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    campaign = await db.get(Campaign, piece.campaign_id)
    if campaign is not None and campaign.owner_id == user.id:
        raise HTTPException(
            status_code=403, detail="You cannot review your own content"
        )
