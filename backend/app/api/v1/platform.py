"""The platform console: the platform admin's view across every workspace (US11).

The platform admin runs the service but belongs to no workspace, so this
console shows counts, accounts and metadata only, never campaign content:
the audit log names a post by channel and id, not by its text. Suspending an
account or a workspace takes effect on its next request.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.v1.review import ACTION_OF_VERB, POSITIVE_VERBS
from app.core.config import settings
from app.core.deps import DB, PlatformAdmin
from app.core.errors import errors
from app.core.ids import DatabasePathId, NotBool
from app.core.paging import BEFORE, DOCUMENTED, NEXT_CURSOR, limit_query, page
from app.models import (
    AuditLog,
    Campaign,
    ContentPiece,
    LLMCall,
    Membership,
    PublishAttempt,
    User,
    Workspace,
    utcnow,
)
from app.schemas.auth import UserOut, user_out
from app.services import brand_check, generation, publishing
from app.services.audit import record
from app.services.llm import get_llm

router = APIRouter(prefix="/api/v1/platform", tags=["platform"])
US11 = {"x-user-stories": ["US11"]}
Status = Literal["active", "suspended"]


class CountRow(BaseModel):
    key: str
    count: int


class LLMUsage(BaseModel):
    calls_30d: int
    tokens_30d: int
    avg_latency_ms: int
    fallback_rate: float


class OverviewOut(BaseModel):
    workspaces: dict[str, int] = Field(description="active and suspended")
    users: dict[str, int] = Field(description="total and suspended")
    content_by_channel: list[CountRow]
    first_pass_approval_rate: float
    regeneration_rate: float
    brand_flag_rate: float = Field(description="Share of posts whose current version has a brand-kit warning")
    llm: LLMUsage
    publish_success_rate: float | None = Field(description="Null until something has been published")
    sample: bool = False


class StatusIn(BaseModel):
    status: Status


class PlatformWorkspaceOut(BaseModel):
    id: int
    name: str
    status: Status
    plan: str
    generation_quota: int
    generations_used: int
    members: int
    campaigns: int
    created_at: datetime


class WorkspacePatch(BaseModel):
    status: Status | None = None
    generation_quota: Annotated[int, Field(ge=0, le=100_000), NotBool] | None = None


class AuditRowOut(BaseModel):
    id: int
    at: datetime
    actor: str
    verb: str
    workspace: str
    subject: str = Field(description="What it was about, without any campaign content")
    from_status: str | None
    to_status: str | None


class ProviderHealth(BaseModel):
    name: str
    model: str
    status: str = Field(description='healthy, cooling down, failing, no key, or idle')
    latency_ms: int
    calls_24h: int
    failures_24h: int


class SchedulerHealth(BaseModel):
    status: str
    last_run: datetime | None
    due_now: int
    next_post: datetime | None


class PublisherHealth(BaseModel):
    name: str
    status: str
    attempts_30d: int
    success_rate: float | None


class HealthOut(BaseModel):
    providers: list[ProviderHealth]
    scheduler: SchedulerHealth
    publisher: PublisherHealth
    sample: bool = False


def _rate(part: int, whole: int) -> float:
    return round(part / whole, 3) if whole else 0.0


@router.get("/overview", response_model=OverviewOut, responses=errors(401, 403), openapi_extra=US11,
            summary="Counts across every workspace: accounts, posts, review, AI use and publishing")
def overview(admin: PlatformAdmin, db: DB):
    month = utcnow() - timedelta(days=30)
    workspaces = Counter(db.scalars(select(Workspace.status)))
    users = Counter(db.scalars(select(User.status)))
    # Each post's versions, current version and campaign's brand kit are read below: load them up front.
    pieces = list(db.scalars(select(ContentPiece).options(
        selectinload(ContentPiece.versions), selectinload(ContentPiece.current_version),
        selectinload(ContentPiece.campaign).selectinload(Campaign.brand_kit))))
    first: dict[int, str] = {}
    for piece_id, verb in db.execute(
        select(AuditLog.piece_id, AuditLog.verb).where(AuditLog.verb.in_(list(ACTION_OF_VERB)))
        .order_by(AuditLog.created_at, AuditLog.id)
    ):
        first.setdefault(piece_id, verb)
    calls = list(db.scalars(select(LLMCall).where(LLMCall.created_at >= month)))
    answered = [c for c in calls if c.success]
    attempts = list(db.scalars(select(PublishAttempt).where(PublishAttempt.attempted_at >= month)))
    flagged = [p for p in pieces if p.current_version
               and brand_check.check(p.current_version.body, p.channel, p.campaign.brand_kit)]
    return OverviewOut(
        workspaces={"active": workspaces["active"], "suspended": workspaces["suspended"]},
        users={"total": sum(users.values()), "suspended": users["suspended"]},
        content_by_channel=[CountRow(key=k, count=n) for k, n in Counter(p.channel for p in pieces).most_common()],
        first_pass_approval_rate=_rate(sum(v in POSITIVE_VERBS for v in first.values()), len(first)),
        regeneration_rate=_rate(sum(generation.was_regenerated([v.note for v in p.versions]) for p in pieces),
                                len(pieces)),
        brand_flag_rate=_rate(len(flagged), len(pieces)),
        llm=LLMUsage(calls_30d=len(answered),
                     tokens_30d=sum(c.prompt_tokens + c.completion_tokens for c in answered),
                     avg_latency_ms=round(sum(c.latency_ms for c in answered) / len(answered)) if answered else 0,
                     fallback_rate=_rate(sum(c.fallback_used for c in answered), len(answered))),
        publish_success_rate=_rate(sum(a.success for a in attempts), len(attempts)) if attempts else None,
    )


@router.get("/users", response_model=list[UserOut], responses={**errors(401, 403, 422), **DOCUMENTED}, openapi_extra=US11,
            summary="Every account, with its role and workspace")
def users(admin: PlatformAdmin, db: DB, response: Response, limit: int | None = limit_query(None),
          before: str | None = BEFORE):
    rows = page(db, select(User), key=User.id, key_of=lambda r: r.id, id_col=User.id, limit=limit, before=before,
                response=response, newest_first=False, is_time=False)
    return [user_out(user) for user in rows]


@router.post(
    "/users/{user_id}/status", response_model=UserOut, responses=errors(401, 403, 404, 409),
    openapi_extra=US11, summary="Suspend or reactivate an account",
    description="A suspended account can't sign in, and its tokens stop working on the next request. The "
                "platform admin can't suspend themselves (409).",
)
def set_user_status(user_id: DatabasePathId, body: StatusIn, admin: PlatformAdmin, db: DB):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id:
        raise HTTPException(409, "You can't suspend your own account")
    if user.status != body.status:
        record(db, admin, "suspended user" if body.status == "suspended" else "reactivated user", workspace_id=None,
               target=user.email, from_status=user.status, to_status=body.status)
        user.status = body.status
        db.commit()
        db.refresh(user)
    return user_out(user)


def _workspace_out(db, workspace: Workspace) -> PlatformWorkspaceOut:
    members = db.scalar(select(func.count(Membership.id)).where(Membership.workspace_id == workspace.id))
    campaigns = db.scalar(select(func.count(Campaign.id)).where(Campaign.workspace_id == workspace.id))
    return PlatformWorkspaceOut(id=workspace.id, name=workspace.name, status=workspace.status, plan=workspace.plan,
                                generation_quota=workspace.generation_quota,
                                generations_used=workspace.generations_used, members=members or 0,
                                campaigns=campaigns or 0, created_at=workspace.created_at)


@router.get("/workspaces", response_model=list[PlatformWorkspaceOut], responses={**errors(401, 403, 422), **DOCUMENTED},
            openapi_extra=US11, summary="Every workspace, with its plan, quota, members and campaigns")
def workspaces(admin: PlatformAdmin, db: DB, response: Response, limit: int | None = limit_query(None),
               before: str | None = BEFORE):
    rows = page(db, select(Workspace), key=Workspace.id, key_of=lambda r: r.id, id_col=Workspace.id, limit=limit,
                before=before, response=response, newest_first=False, is_time=False)
    return [_workspace_out(db, w) for w in rows]


@router.patch(
    "/workspaces/{workspace_id}", response_model=PlatformWorkspaceOut, responses=errors(401, 403, 404),
    openapi_extra=US11, summary="Suspend or reactivate a workspace, or change its generation quota",
    description="Members of a suspended workspace can still sign in but can't open its content.",
)
def update_workspace(workspace_id: DatabasePathId, body: WorkspacePatch, admin: PlatformAdmin, db: DB):
    workspace = db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if body.status is not None and body.status != workspace.status:
        record(db, admin, "suspended workspace" if body.status == "suspended" else "reactivated workspace",
               workspace_id=None, target=workspace.name, from_status=workspace.status, to_status=body.status)
        workspace.status = body.status
    if body.generation_quota is not None and body.generation_quota != workspace.generation_quota:
        record(db, admin, "set generation quota", workspace_id=None,
               target=f"{workspace.name}: {body.generation_quota}")
        workspace.generation_quota = body.generation_quota
    db.commit()
    db.refresh(workspace)
    return _workspace_out(db, workspace)


@router.get("/audit", response_model=list[AuditRowOut], responses={**errors(401, 403, 422), **DOCUMENTED},
            openapi_extra=US11, summary="Audit entries across the platform, newest first, without campaign content",
            description=f"40 at a time by default; while there are older ones, {NEXT_CURSOR} holds the cursor for "
                        "`before`.")
def audit(admin: PlatformAdmin, db: DB, response: Response, limit: int = limit_query(40), before: str | None = BEFORE):
    names = dict(db.execute(select(Workspace.id, Workspace.name)).all())
    rows = page(db, select(AuditLog).options(selectinload(AuditLog.actor)), key=AuditLog.created_at,
                key_of=lambda r: r.created_at, id_col=AuditLog.id, limit=limit, before=before, response=response)
    out = []
    for row in rows:
        if row.piece_id:
            subject = f"{row.channel} post #{row.piece_id}"
        elif row.workspace_id is None:
            subject = row.target  # the platform's own actions: an account or a workspace
        elif row.campaign_id:
            subject = f"campaign #{row.campaign_id}"
        else:
            subject = "workspace"
        out.append(AuditRowOut(id=row.id, at=row.created_at, actor=row.actor.email if row.actor else
                               "scheduler" if row.verb in publishing.SCHEDULER_VERBS else "deleted user",
                               verb=row.verb, workspace=names.get(row.workspace_id, "platform"), subject=subject,
                               from_status=row.from_status, to_status=row.to_status))
    return out


@router.get("/health", response_model=HealthOut, responses=errors(401, 403), openapi_extra=US11,
            summary="AI providers, the scheduler and the publisher")
def health(admin: PlatformAdmin, db: DB):
    now = utcnow()
    day = now - timedelta(days=1)
    recent = list(db.scalars(select(LLMCall).where(LLMCall.created_at >= day)))
    providers = []
    for entry in get_llm().health():
        name = entry["provider"]
        calls = [c for c in recent if c.provider == name]
        ok = [c for c in calls if c.success]
        failures = len(calls) - len(ok)
        if entry["cooling"]:
            status = "cooling down"
        elif failures and not ok:
            status = "failing"
        elif calls:
            status = "healthy"
        else:
            status = "idle"
        providers.append(ProviderHealth(name=name, model=entry["model"], status=status,
                                        latency_ms=round(sum(c.latency_ms for c in ok) / len(ok)) if ok else 0,
                                        calls_24h=len(calls), failures_24h=failures))
    scheduled = select(ContentPiece.scheduled_at).where(ContentPiece.status == "scheduled")
    due = db.scalar(select(func.count()).select_from(
        select(ContentPiece.id).where(ContentPiece.status == "scheduled", ContentPiece.scheduled_at <= now).subquery()))
    next_post = db.scalar(scheduled.where(ContentPiece.scheduled_at > now).order_by(ContentPiece.scheduled_at))
    attempts = list(db.scalars(select(PublishAttempt).where(PublishAttempt.attempted_at >= now - timedelta(days=30))))
    interval = settings.publish_interval_seconds
    last = publishing.last_run or db.scalar(select(func.max(PublishAttempt.attempted_at)))
    if interval <= 0:
        scheduler_status = "off (PUBLISH_INTERVAL_SECONDS=0)"
    elif publishing.last_run is None:
        scheduler_status = "starting"
    else:
        scheduler_status = "running" if now - publishing.last_run <= timedelta(seconds=3 * interval) else "stalled"
    return HealthOut(
        providers=providers,
        scheduler=SchedulerHealth(status=scheduler_status, last_run=last, due_now=due or 0, next_post=next_post),
        publisher=PublisherHealth(name="Vibe Studio (no social account connected)",
                                  status="healthy" if attempts else "idle",
                                  attempts_30d=len(attempts),
                                  success_rate=_rate(sum(a.success for a in attempts), len(attempts))
                                  if attempts else None),
    )
