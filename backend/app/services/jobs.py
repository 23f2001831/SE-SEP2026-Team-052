"""In-process background jobs for slow LLM generation.

Good enough for a single API process (college/demo scale). State is kept in
memory and lost on restart; clients poll GET /jobs/{id}.
"""

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from ..db import SessionLocal

SESSION_FACTORY = SessionLocal
_JOBS: dict[str, "Job"] = {}
_TTL_SECONDS = 3600


@dataclass
class Job:
    id: str
    kind: str
    owner_id: str
    campaign_id: str
    status: str = "queued"  # queued | running | done | failed
    steps: dict[str, str] = field(default_factory=dict)
    result: Any = None
    error: str | None = None
    created: float = field(default_factory=time.time)

    def public(self) -> dict:
        return {
            "id": self.id, "kind": self.kind, "campaign_id": self.campaign_id,
            "status": self.status, "steps": self.steps, "result": self.result,
            "error": self.error,
        }


def _gc() -> None:
    cutoff = time.time() - _TTL_SECONDS
    for jid in [j for j, job in _JOBS.items() if job.created < cutoff]:
        _JOBS.pop(jid, None)


def get(job_id: str) -> Job | None:
    return _JOBS.get(job_id)


def start_generation(campaign_id: str, channels: list[str], user_id: str) -> Job:
    _gc()
    job = Job(id=uuid.uuid4().hex, kind="generate", owner_id=user_id, campaign_id=campaign_id,
              steps={"core": "queued", **{c: "queued" for c in channels}})
    _JOBS[job.id] = job
    job.task = asyncio.create_task(_run_generation(job, channels))  # type: ignore[attr-defined]
    return job


async def _run_generation(job: Job, channels: list[str]) -> None:
    from ..models.campaign import Campaign
    from .generation import generate_campaign_content
    from .llm.router import llm_router

    job.status = "running"

    def progress(step: str, state: str) -> None:
        job.steps[step] = state

    try:
        async with SESSION_FACTORY() as db:
            campaign = await db.get(Campaign, job.campaign_id)
            if campaign is None:
                raise ValueError("Campaign not found")
            core, pieces = await generate_campaign_content(
                db, campaign, channels, job.owner_id, llm_router, progress=progress
            )
            job.result = {"core_message": core, "piece_ids": [p.id for p in pieces]}
            for c in channels:
                if job.steps.get(c) != "done":
                    job.steps[c] = "failed"
            job.status = "done"
    except Exception as exc:  # surfaced to the client, not swallowed
        job.status = "failed"
        job.error = str(exc) or exc.__class__.__name__
        for k, v in job.steps.items():
            if v != "done":
                job.steps[k] = "failed"
