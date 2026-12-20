"""Draft with AI: the writer-critic loop for one post (app/services/agents does the work).

POST /pieces/{id}/ai-draft runs the loop: a writer drafts, plain-code checks and a second
model critique it, and the writer revises, for at most three rounds. The kept draft becomes
a new version, so it can be compared, edited or rolled back like any other. GET
/pieces/{id}/ai-steps shows every run's rounds. Same rules as the other studio actions:
only the campaign's Creator or a Manager, and only while the post can change.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.api.v1.generation import _add_version, _editable_piece, _post
from app.api.v1.review import scorecard
from app.core.deps import DB, Member, can_edit_campaign, piece_in_workspace
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.models import AgentStep, ContentVersion
from app.schemas.agents import AiDraftIn, AiDraftOut, RoundOut, RunOut, WriterStepOut
from app.schemas.campaigns import preview
from app.services import generation
from app.services.agents import orchestrator
from app.services.audit import record
from app.services.one_at_a_time import one_at_a_time
from app.services.llm import LLMRouter, get_llm

router = APIRouter(prefix="/api/v1", tags=["generation"])
LLM = Annotated[LLMRouter, Depends(get_llm)]


@router.post(
    "/pieces/{piece_id}/ai-draft", response_model=AiDraftOut, responses=errors(401, 403, 404, 409, 429),
    openapi_extra={"x-user-stories": ["US2", "US5"], "x-integrated-apis": ["OpenRouter", "Groq", "Gemini"]},
    summary="Draft the post with the writer-critic loop",
    description="A writer drafts the post, the brand checker and a second model critique it, and the writer revises, "
                "for at most three rounds, stopping early when a draft passes (every score at least 4, no flags). "
                "The kept draft becomes a new version labelled 'written by AI' (or 'rewritten by AI' with the "
                "instruction); a draft no model wrote makes no version. With feedback, the writer revises "
                "the current text. Uses two generations a round (429 when fewer than two are left). `notice` is set "
                "when no model answered and the offline writer stood in. 409 while the AI is already working on "
                "this post.",
)
def ai_draft(piece_id: DatabasePathId, body: AiDraftIn, actor: Member, db: DB, llm: LLM):
    piece = _editable_piece(db, actor, piece_id)
    workspace = piece.campaign.workspace
    if workspace.generation_quota - workspace.generations_used < orchestrator.CALLS_PER_ROUND:
        raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")

    with one_at_a_time(f"piece:{piece.id}", "The AI is already working on this post"):
        result = orchestrator.run(db, llm, piece, actor.id, body.feedback.strip())
    kept = result.kept
    feedback = body.feedback.strip()
    version = None if kept.draft.offline else _add_version(
        db, piece, kept.draft.text, generation.rewritten_note(feedback), actor)
    if version is not None:
        kept.critic_step.version_id = version.id
        record(db, actor.user, "drafted with AI", workspace_id=actor.workspace_id, target=preview(version.body),
               piece=piece, version=version, to_status=piece.status)

    notice = generation.notice(db)
    post = _post(db, piece, actor)  # commits
    post.ai_notice = notice
    run = runs_out(db, piece.id, only=result.number)[0]
    return AiDraftOut(post=post, run=run, notice=notice)


@router.get(
    "/pieces/{piece_id}/ai-steps", response_model=list[RunOut], responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US5"]}, summary="Every writer-critic run for the post, newest first",
    description="Each round's draft and the critic's verdict on it. Only the campaign's Creator or a Manager; "
                "reviewers see the verdict on the version they review, as the post's scorecard.",
)
def ai_steps(piece_id: DatabasePathId, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, piece_id)
    if not can_edit_campaign(actor, piece.campaign):
        raise HTTPException(403, "Only the campaign's Creator or a Manager can see the AI drafting steps")
    return runs_out(db, piece.id)


def runs_out(db, piece_id: int, only: int | None = None) -> list[RunOut]:
    """The post's steps grouped into runs and rounds, newest run first."""
    query = select(AgentStep).where(AgentStep.piece_id == piece_id)
    if only is not None:
        query = query.where(AgentStep.run == only)
    steps = db.scalars(query.order_by(AgentStep.run, AgentStep.round, AgentStep.id)).all()
    numbers = dict(db.execute(select(ContentVersion.id, ContentVersion.number)
                              .where(ContentVersion.piece_id == piece_id)).all())

    by_run: dict[int, dict[int, dict[str, AgentStep]]] = defaultdict(lambda: defaultdict(dict))
    for step in steps:
        by_run[step.run][step.round][step.role] = step

    out = []
    for number, rounds in sorted(by_run.items(), reverse=True):
        complete = [(n, r) for n, r in sorted(rounds.items()) if "writer" in r and "critic" in r]
        if not complete:
            continue
        kept = next(((n, r) for n, r in complete if r["critic"].version_id), None)
        last_writer, last_critic = complete[-1][1]["writer"], complete[-1][1]["critic"]
        if last_critic.passed:
            stopped = "passed"
        elif last_writer.provider == "fake":
            stopped = "offline"
        elif len(complete) >= orchestrator.MAX_ROUNDS:
            stopped = "max_rounds"
        else:
            stopped = "quota"
        out.append(RunOut(
            run=number,
            feedback=complete[0][1]["writer"].feedback,
            rounds=[RoundOut(round=n, writer=WriterStepOut(provider=r["writer"].provider, model=r["writer"].model,
                                                           text=r["writer"].output),
                             critic=scorecard(r["critic"])) for n, r in complete],
            kept_round=kept[0] if kept else None,
            version=numbers.get(kept[1]["critic"].version_id) if kept else None,
            passed=bool(kept and kept[1]["critic"].passed),
            stopped=stopped,
            created_at=complete[0][1]["writer"].created_at,
        ))
    return out
