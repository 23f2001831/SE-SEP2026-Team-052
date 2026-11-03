from typing import Literal

from fastapi import APIRouter, Depends

from app.api.v1.router import current_user
from app.mock import insights as mock

router = APIRouter(prefix="/api/v1/insights")


@router.get("/overview")
def overview(range: Literal["7d", "30d"] = "7d", _: dict = Depends(current_user)):
    """Sample analytics for the chosen range (stub data)."""
    return mock.overview(range)
