from typing import Literal

from fastapi import APIRouter, Query

from app.core.deps import Member
from app.core.errors import errors
from app.mock import insights as mock
from app.mock import is_demo_workspace

router = APIRouter(prefix="/api/v1/insights", tags=["insights"])


@router.get("/overview", responses=errors(401, 403), openapi_extra={"x-user-stories": [], "x-sample-data": True},
            summary="Reach, engagement and output for the last 7 or 30 days")
def overview(actor: Member, range_: Literal["7d", "30d"] = Query(default="7d", alias="range")):
    """Sample analytics for the chosen range (stub data).

    Managers and Approvers see the whole workspace; Creators see their own work.
    In the mock every post belongs to the one demo creator, so the numbers match.
    """
    data = mock.overview(range_) if is_demo_workspace(actor.workspace_id) else mock.empty(range_)
    return {**data, "scope": "own" if actor.role == "creator" else "workspace"}
