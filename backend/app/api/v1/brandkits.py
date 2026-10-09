from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user, get_db, require_role
from ...models.brand_kit import BrandKit
from ...models.user import User
from ...schemas.brandkit import BrandKitCreate, BrandKitOut, BrandKitUpdate

router = APIRouter(prefix="/brandkits", tags=["brandkits"])


@router.get("", response_model=list[BrandKitOut])
async def list_brandkits(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(select(BrandKit).order_by(BrandKit.created_at))
    return list(result.scalars().all())


@router.post("", response_model=BrandKitOut, status_code=201)
async def create_brandkit(
    payload: BrandKitCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("creator", "admin")),
):
    kit = BrandKit(**payload.model_dump(), created_by=user.id)
    db.add(kit)
    await db.commit()
    await db.refresh(kit)
    return kit


@router.get("/{kit_id}", response_model=BrandKitOut)
async def get_brandkit(
    kit_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kit = await db.get(BrandKit, kit_id)
    if kit is None:
        raise HTTPException(status_code=404, detail="Brand kit not found")
    return kit


def _check_owner_or_admin(kit: BrandKit, user: User) -> None:
    if user.role != "admin" and kit.created_by != user.id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")


@router.put("/{kit_id}", response_model=BrandKitOut)
async def update_brandkit(
    kit_id: str,
    payload: BrandKitUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kit = await db.get(BrandKit, kit_id)
    if kit is None:
        raise HTTPException(status_code=404, detail="Brand kit not found")
    _check_owner_or_admin(kit, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(kit, field, value)
    await db.commit()
    await db.refresh(kit)
    return kit


@router.patch("/{kit_id}", response_model=BrandKitOut)
async def patch_brandkit(
    kit_id: str,
    payload: BrandKitUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await update_brandkit(kit_id, payload, db, user)


@router.delete("/{kit_id}", status_code=204)
async def delete_brandkit(
    kit_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kit = await db.get(BrandKit, kit_id)
    if kit is None:
        raise HTTPException(status_code=404, detail="Brand kit not found")
    _check_owner_or_admin(kit, user)
    await db.delete(kit)
    await db.commit()
    return None
