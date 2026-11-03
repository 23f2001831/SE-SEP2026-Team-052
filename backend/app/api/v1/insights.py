from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.api.v1.router import require_member
from app.mock import insights as mock

router = APIRouter(prefix="/api/v1/insights")


@router.get("/overview")
def overview(range_: Literal["7d", "30d"] = Query(default="7d", alias="range"), user: dict = Depends(require_member)):
    """Sample analytics for the chosen range (stub data).

    Managers and Approvers see the whole workspace; Creators see their own work.
    In the mock every post belongs to the one demo creator, so the numbers match.
    """
    return {**mock.overview(range_), "scope": "own" if user["role"] == "creator" else "workspace"}
