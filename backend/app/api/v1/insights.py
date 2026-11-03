from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.v1.router import current_user
from app.mock import insights as mock

router = APIRouter(prefix="/api/v1/insights")


@router.get("/overview")
def overview(range_: Literal["7d", "30d"] = Query(default="7d", alias="range"), _: dict = Depends(current_user)):
    """Sample analytics for the chosen range (stub data)."""
    return mock.overview(range_)
