"""Running the loop for one post: write, check, critique, revise, at most MAX_ROUNDS times."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AgentStep, ContentPiece
from app.services import generation
from app.services.agents import critic, writer
from app.services.llm import LLMRouter

MAX_ROUNDS = 3
CALLS_PER_ROUND = 2  # the writer and the critic


@dataclass
class Round:
    number: int
    draft: writer.Draft
    verdict: critic.Verdict
    critic_step: AgentStep


@dataclass
class Run:
    number: int
    rounds: list[Round]
    kept: Round  # the round whose draft becomes the new version
    stopped: str  # "passed", "max_rounds", "offline" or "quota"


def run(db: Session, llm: LLMRouter, piece: ContentPiece, user_id: int | None, feedback: str = "") -> Run:
    """Draft ``piece`` with the loop and save every step. The caller saves the kept draft as a version."""
    campaign = piece.campaign
    core = campaign.core_message or generation.offline_core(campaign)
    number = (db.scalar(select(func.max(AgentStep.run)).where(AgentStep.piece_id == piece.id)) or 0) + 1
    # With feedback, the writer revises the current text; without, it starts from the core message.
    previous = piece.current_version.body if feedback and piece.current_version else ""
    fix: list[str] = []
    rounds: list[Round] = []
    stopped = "max_rounds"

    for n in range(1, MAX_ROUNDS + 1):
        draft = writer.write(db, llm, campaign, piece.channel, core, previous=previous, fix=fix, feedback=feedback)
        db.add(AgentStep(piece_id=piece.id, run=number, round=n, role="writer", provider=draft.provider,
                         model=draft.model, output=draft.text, feedback=feedback if n == 1 else "",
                         created_by_id=user_id))
        # A critic call only when its scores could matter: not for a draft no model wrote (offline, or the model
        # declined), and not when the code checks already failed it (it can't pass whatever the critic says).
        if draft.offline:
            verdict = critic.checks_only(campaign, piece.channel, draft.text)
        elif critic.code_checks(draft.text, piece.channel, campaign):
            verdict = critic.checks_only(campaign, piece.channel, draft.text, critic.CHECKS_FAILED)
        else:
            verdict = critic.review(db, llm, campaign, piece.channel, draft.text, draft.provider, feedback)
        step = AgentStep(piece_id=piece.id, run=number, round=n, role="critic", provider=verdict.provider,
                         model=verdict.model, output=" ".join(verdict.notes), scores=verdict.scores,
                         passed=verdict.passed, fix=verdict.fix, flags=verdict.flags, created_by_id=user_id)
        db.add(step)
        rounds.append(Round(n, draft, verdict, step))

        if verdict.passed:
            stopped = "passed"
            break
        if draft.offline:
            stopped = "offline"  # the offline writer can't revise, so another round would repeat itself
            break
        workspace = campaign.workspace
        if n < MAX_ROUNDS and workspace.generation_quota - workspace.generations_used < CALLS_PER_ROUND:
            stopped = "quota"
            break
        previous, fix = draft.text, verdict.fix

    db.flush()
    return Run(number, rounds, _best(rounds), stopped)


def _best(rounds: list[Round]) -> Round:
    """The passing round, or else the best-scoring one (the later one on a tie)."""
    passing = [r for r in rounds if r.verdict.passed]
    if passing:
        return passing[0]
    return max(reversed(rounds), key=lambda r: r.verdict.score or 0)
