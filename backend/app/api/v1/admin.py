from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import settings
from ...core.deps import get_db, require_role
from ...models.content import LLMCall
from ...models.user import User
from ...schemas.common import LLMCallOut, LLMHealthOut, LLMHealthTier
from ...services.llm.router import llm_router

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/llm-health", response_model=LLMHealthOut)
async def llm_health(
    user: User = Depends(require_role("admin")),
):
    tiers = [
        LLMHealthTier(**t) for t in llm_router.get_health()
    ]
    return LLMHealthOut(mode=settings.LLM_MODE, tiers=tiers)


@router.get("/llm-calls", response_model=list[LLMCallOut])
async def llm_calls(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role("admin")),
):
    result = await db.execute(
        select(LLMCall).order_by(LLMCall.created_at.desc()).limit(limit)
    )
    return list(result.scalars().all())
