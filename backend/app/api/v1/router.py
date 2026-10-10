from fastapi import APIRouter

from .admin import router as admin_router
from .audit import router as audit_router
from .auth import router as auth_router
from .brandkits import router as brandkits_router
from .campaigns import router as campaigns_router
from .content import router as content_router
from .review import router as review_router
from .schedule import router as schedule_router
from .insights import router as insights_router
from .team import router as team_router

router = APIRouter(prefix="/api/v1")

router.include_router(auth_router)
router.include_router(brandkits_router)
router.include_router(campaigns_router)
router.include_router(content_router)
router.include_router(review_router)
router.include_router(schedule_router)
router.include_router(audit_router)
router.include_router(admin_router)
router.include_router(team_router)
router.include_router(insights_router)
