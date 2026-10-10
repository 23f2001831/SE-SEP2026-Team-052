from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.access import is_staff
from ...core.deps import get_current_user, get_db
from ...models.campaign import Campaign
from ...models.content import AuditLog
from ...models.user import User
from ...schemas.content import AuditOut

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=list[AuditOut])
async def list_audit(
    piece_id: str | None = None,
    campaign_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if not is_staff(user):
        stmt = stmt.join(Campaign, Campaign.id == AuditLog.campaign_id).where(
            Campaign.owner_id == user.id
        )
    if piece_id:
        stmt = stmt.where(AuditLog.piece_id == piece_id)
    if campaign_id:
        stmt = stmt.where(AuditLog.campaign_id == campaign_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
