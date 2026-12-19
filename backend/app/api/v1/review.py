"""The review board on the database (US8, US9).

A post sent for review goes to an Approver. When the Approver approves it, it
waits for a Manager's sign-off; only the sign-off makes it "approved", ready to
schedule. A Manager who reviews a post themselves signs it off in the same step.
Either reviewer can send it back to the Creator with a note (request_changes);
when it comes back revised it returns to whoever sent it back (see submit in
generation.py). Only a Manager can drop a post (reject): a dropped post is final
and can't be edited again. Every decision needs a reason (M1 C5). With a request for changes, or in a comment, a reviewer can suggest an
edit: the whole new text, which the author applies in one step, like a
suggestion in a code review. Nobody decides a post they wrote any version of, with one exception: a team's
only Manager may decide their own post once there is no one else to do it (see own_post_allowed).

Who sees what on the board: an Approver, the posts of campaigns they review (not dropped ones); a Creator,
the posts of campaigns they're on, dropped ones included so a post never silently disappears; a Manager,
everything. Each post says whether the viewer can decide it (can_decide) and whether it waits on them
(to_do), so the board, the post page and Home all follow the same rule.
Decisions are written to the audit log against the exact version they were made
on, which is also where the post's history comes from, so there is one record
of who decided what and when.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.deps import (
    DB,
    Actor,
    Member,
    approver_ids,
    assigned_campaigns,
    can_edit_campaign,
    creator_ids,
    piece_in_workspace,
)
from app.core.errors import errors
from app.core.ids import DatabasePathId
from app.core.paging import BEFORE, DOCUMENTED, NEXT_CURSOR, limit_query, page
from app.models import (
    EDITABLE_STATUSES,
    AgentStep,
    AuditLog,
    Campaign,
    ContentPiece,
    ContentVersion,
    PostImage,
    ReviewComment,
    User,
)
from app.schemas.campaigns import preview
from app.schemas.review import (
    CommentIn,
    CommentOut,
    DecisionIn,
    DecisionOut,
    FlagOut,
    ImageOut,
    PostOut,
    ReviewStatus,
    ScorecardOut,
    VersionOut,
)
from app.services import brand_check, notify
from app.services.agents.critic import total
from app.services.audit import record

router = APIRouter(prefix="/api/v1/review", tags=["review"])

# The review board. A dropped post (rejected) is listed under its own tab for Managers and for the
# Creators on its campaign (read-only); Approvers no longer see it there.
REVIEW_STATUSES = ("in_review", "awaiting_signoff", "changes_requested", "approved", "rejected")


def board_statuses(role: str) -> tuple[str, ...]:
    """What this role's review board lists: everything, except dropped posts for an Approver."""
    return tuple(s for s in REVIEW_STATUSES if s != "rejected") if role == "approver" else REVIEW_STATUSES
REVIEWER_ROLES = {"approver", "manager"}
OUTCOME = {"approve": "approved", "request_changes": "changes_requested", "reject": "rejected"}
VERB = {"approve": "approved", "request_changes": "requested changes on", "reject": "rejected"}
SIGNED_OFF = "signed off"
ACTION_OF_VERB = {**{verb: action for action, verb in VERB.items()}, SIGNED_OFF: "approve"}
POSITIVE_VERBS = ("approved", SIGNED_OFF)
# Posts that can still change, so a suggested edit can still be applied (a dropped post can't)
SUGGESTABLE = ("draft", "in_review", "awaiting_signoff", "changes_requested")


def sole_manager(db, actor: Actor) -> bool:
    """Whether this person is their workspace's only active Manager."""
    return actor.role == "manager" and notify.managers(db, actor.workspace_id) == [actor.id]


def own_post_allowed(piece: ContentPiece, actor: Actor, sole: bool) -> bool:
    """The one exception to "nobody reviews their own post": a team's only Manager may decide their own post
    once no one else can, which is when an Approver has passed it (awaiting sign-off) or when the campaign
    has no Approver other than them. With an Approver, the Approver still reviews it first."""
    if not sole:
        return False
    return piece.status == "awaiting_signoff" or not (approver_ids(piece.campaign) - {actor.id})


def may_decide(piece: ContentPiece, actor: Actor, sole: bool) -> bool:
    """Whether this person can approve, send back or drop the post right now (the same checks as decide)."""
    if actor.role not in REVIEWER_ROLES:
        return False
    if piece.status != "in_review" and not (piece.status == "awaiting_signoff" and actor.role == "manager"):
        return False
    wrote = actor.id in {v.created_by_id for v in piece.versions}
    return not wrote or own_post_allowed(piece, actor, sole)


def on_to_do(piece: ContentPiece, actor: Actor, can_decide: bool) -> bool:
    """Whether the post waits on this person. A Manager can also step in early on a post that waits for an
    Approver, but that one is the Approver's to do, not the Manager's."""
    if actor.role == "creator":
        return piece.status == "changes_requested" and actor.id in creator_ids(piece.campaign)
    if not can_decide:
        return False
    if actor.role == "approver":
        return True
    return piece.status == "awaiting_signoff" or not (approver_ids(piece.campaign) - {actor.id})


def check_suggestion(piece: ContentPiece, current: ContentVersion | None, suggestion: str) -> None:
    if piece.status not in SUGGESTABLE:
        raise HTTPException(409, f"This post is {piece.status.replace('_', ' ')}, so edits can't be suggested")
    if current is not None and suggestion == current.body.strip():
        raise HTTPException(422, "suggestion: it's the same as the current text; change something first")


def _with_details(query):
    return query.options(
        selectinload(ContentPiece.campaign).selectinload(Campaign.brand_kit),
        selectinload(ContentPiece.campaign).selectinload(Campaign.helpers),
        selectinload(ContentPiece.versions),
        selectinload(ContentPiece.comments),
        selectinload(ContentPiece.images),
    )


def posts_out(db, pieces: list[ContentPiece], actor: Actor) -> list[PostOut]:
    """Pieces as review posts, with four queries in all instead of a few per piece.

    The generated options are the Creator's scratch paper: only someone who can edit the post, while it can
    still change, gets them. Reviewers see the one version that was sent, with the critic's scorecard.
    """
    if not pieces:
        return []
    decisions = db.scalars(
        select(AuditLog)
        .where(AuditLog.piece_id.in_([p.id for p in pieces]), AuditLog.verb.in_(list(ACTION_OF_VERB)))
        .order_by(AuditLog.created_at, AuditLog.id)
    ).all()
    history: dict[int, list[AuditLog]] = defaultdict(list)
    for row in decisions:
        history[row.piece_id].append(row)
    numbers = {v.id: v.number for p in pieces for v in p.versions}
    user_ids = {v.created_by_id for p in pieces for v in p.versions}
    user_ids |= {c.author_id for p in pieces for c in p.comments} | {row.actor_id for row in decisions}
    user_ids |= {i.created_by_id for p in pieces for i in p.images}
    user_ids |= {i for p in pieces for i in approver_ids(p.campaign)}
    sole = sole_manager(db, actor)
    emails = {u.id: u.email for u in db.scalars(select(User).where(User.id.in_(user_ids - {None})))}
    current_ids = [p.current_version_id for p in pieces if p.current_version_id]
    verdicts = {s.version_id: s for s in db.scalars(
        select(AgentStep).where(AgentStep.role == "critic", AgentStep.version_id.in_(current_ids)))}

    out = []
    for piece in pieces:
        current = next((v for v in piece.versions if v.id == piece.current_version_id), None)
        body = current.body if current else ""
        editable = piece.status in EDITABLE_STATUSES and can_edit_campaign(actor, piece.campaign)
        can_decide = may_decide(piece, actor, sole)
        out.append(PostOut(
            id=piece.id,
            campaign_id=piece.campaign_id,
            campaign_title=piece.campaign.title,
            channel=piece.channel,
            status=piece.status,
            author=emails.get(piece.versions[0].created_by_id) if piece.versions else None,
            body=body,
            current_version=current.number if current else None,
            versions=[VersionOut(number=v.number, body=v.body, note=v.note, created_by=emails.get(v.created_by_id),
                                 created_at=v.created_at) for v in piece.versions],
            comments=[CommentOut(id=c.id, version=numbers.get(c.version_id), author=emails.get(c.author_id),
                                 body=c.body, suggestion=c.suggestion, applied_in=c.applied_in, at=c.created_at)
                      for c in piece.comments],
            history=[DecisionOut(action=ACTION_OF_VERB[row.verb], status=row.to_status, reason=row.comment,
                                 by=emails.get(row.actor_id), at=row.created_at, version=numbers.get(row.version_id))
                     for row in history[piece.id]],
            flags=[FlagOut(**flag) for flag in brand_check.check(body, piece.channel, piece.campaign.brand_kit)],
            scorecard=scorecard(verdicts[current.id]) if current and current.id in verdicts else None,
            image_url=f"/api/v1/pieces/{piece.id}/image?v={piece.image_key}" if piece.image_key else None,
            publish_targets=list(piece.publish_targets) if piece.publish_targets else None,
            image=next((image_out(i, emails) for i in piece.images if i.id == piece.current_image_id), None),
            images=[image_out(i, emails) for i in piece.images] if editable else [],
            approvers=sorted(emails[i] for i in approver_ids(piece.campaign) if i in emails),
            can_decide=can_decide,
            to_do=on_to_do(piece, actor, can_decide),
            submitted_at=piece.submitted_at,
            scheduled_at=piece.scheduled_at,
            created_at=piece.created_at,
        ))
    return out


def image_out(image: PostImage, emails: dict[int, str]) -> ImageOut:
    return ImageOut(id=image.id, number=image.number, kind=image.kind, prompt=image.prompt, provider=image.provider,
                    model=image.model, spec=image.spec, critique=image.critique, content_type=image.content_type,
                    url=f"/api/v1/pieces/{image.piece_id}/images/{image.id}/file",
                    created_by=emails.get(image.created_by_id), created_at=image.created_at)


def scorecard(step: AgentStep) -> ScorecardOut:
    """A critic step of the writer-critic loop, as the scorecard the studio and the review board show."""
    return ScorecardOut(provider=step.provider, model=step.model, scores=step.scores, score=total(step.scores),
                        passed=bool(step.passed), fix=list(step.fix), flags=[FlagOut(**f) for f in step.flags],
                        notes=step.output)


def _post(db, actor: Actor, post_id: int) -> PostOut:
    return posts_out(db, [piece_in_workspace(db, actor, post_id)], actor)[0]


@router.get(
    "/posts", response_model=list[PostOut], responses={**errors(401, 403, 422), **DOCUMENTED},
    openapi_extra={"x-user-stories": ["US8"]},
    summary="Posts on the review board, most recently submitted first",
    description="Posts that are in review, awaiting sign-off, sent back, approved or dropped, from the campaigns "
                "you're assigned to (a Manager sees every campaign). Approvers don't see dropped posts (asking for "
                "?status=rejected gets an empty list). Each post says whether you can decide it (can_decide) and "
                "whether it waits on you (to_do). "
                f"Filter with ?status=. The whole board, or a page with ?limit=; {NEXT_CURSOR} then holds the "
                "cursor for `before`.",
)
def list_posts(actor: Member, db: DB, response: Response, status: ReviewStatus | None = None,
               limit: int | None = limit_query(None), before: str | None = BEFORE):
    statuses = board_statuses(actor.role)
    query = (
        select(ContentPiece)
        .join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id, assigned_campaigns(actor),
               ContentPiece.status.in_([s for s in statuses if s == status] if status else statuses))
    )
    rows = page(db, _with_details(query), key=func.coalesce(ContentPiece.submitted_at, ContentPiece.created_at),
                key_of=lambda p: p.submitted_at or p.created_at, id_col=ContentPiece.id, limit=limit, before=before,
                response=response)
    return posts_out(db, rows, actor)


@router.get(
    "/posts/{post_id}", response_model=PostOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US8", "US9"]},
    summary="One post with its versions, comments, decisions and brand flags",
)
def get_post(post_id: DatabasePathId, actor: Member, db: DB):
    return _post(db, actor, post_id)


@router.post(
    "/posts/{post_id}/decision", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US8"]},
    summary="Decide a post: approve, send back with a note, or drop (Approver or Manager)",
    description="A post in review is decided by an Approver or a Manager; an Approver's approval sends it to "
                "awaiting_signoff, and a Manager's approval signs it off (approved). A post awaiting sign-off is "
                "decided by a Manager only. request_changes sends it back to the Creator; reject drops it for "
                "good and only a Manager can do it (403 otherwise). Other posts can't be decided (409). A reason is "
                "required for every decision, and a request for changes can carry a suggested edit. Nobody can "
                "decide a post they wrote any version of (403), except a workspace's only Manager once no one "
                "else can: after an Approver passed it, or when the campaign has no other Approver.",
)
def decide(post_id: DatabasePathId, body: DecisionIn, actor: Member, db: DB):
    if actor.role not in REVIEWER_ROLES:
        raise HTTPException(403, "Only an Approver or Manager can review posts")
    if body.action == "reject" and actor.role != "manager":
        raise HTTPException(403, "Only a Manager can drop a post; send it back with a note instead")
    piece = piece_in_workspace(db, actor, post_id)
    if piece.status == "awaiting_signoff" and actor.role != "manager":
        raise HTTPException(403, "This post is approved and waiting for a Manager's sign-off")
    if piece.status not in ("in_review", "awaiting_signoff"):
        raise HTTPException(409, f"Only posts in review or awaiting sign-off can be decided "
                                 f"(status={piece.status})")
    wrote = actor.id in {v.created_by_id for v in piece.versions}
    if wrote and not own_post_allowed(piece, actor, sole_manager(db, actor)):
        raise HTTPException(403, "You cannot review a post you wrote")
    version = db.get(ContentVersion, piece.current_version_id) if piece.current_version_id else None
    signs_off = body.action == "approve" and actor.role == "manager"
    if body.action == "approve":
        verb, to_status = (SIGNED_OFF, "approved") if signs_off else ("approved", "awaiting_signoff")
    else:
        verb, to_status = VERB[body.action], OUTCOME[body.action]
    if body.suggestion:
        check_suggestion(piece, version, body.suggestion)
        piece.comments.append(ReviewComment(version_id=piece.current_version_id, author_id=actor.id,
                                            body=body.reason, suggestion=body.suggestion))
    record(db, actor.user, verb, workspace_id=actor.workspace_id,
           target=preview(version.body) if version else piece.channel, piece=piece,
           version=version, from_status=piece.status, to_status=to_status, comment=body.reason)
    piece.status = to_status
    name, link = notify.post_name(piece), notify.post_link(piece)
    if to_status == "awaiting_signoff":
        text = f"{actor.email} approved your {name}; it's waiting for a Manager's sign-off"
        notify.send(db, [m for m in notify.managers(db, actor.workspace_id) if m != actor.id],
                    f"{actor.email} approved the {name}. It's ready for your sign-off",
                    link=f"/review?post={piece.id}")
    elif signs_off:
        text = f"{actor.email} signed off your {name}. It's ready to schedule"
    elif body.action == "reject":
        text = f"{actor.email} dropped your {name}: “{body.reason}”"
    else:
        extra = " with a suggested edit" if body.suggestion else ""
        text = f"{actor.email} sent back your {name}{extra}: “{body.reason}”"
    notify.send(db, [notify.author_id(piece)], text, link=link)
    db.commit()
    return _post(db, actor, post_id)


@router.post(
    "/posts/{post_id}/comments", status_code=201, response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US9"]},
    summary="Comment on a post, optionally with a suggested edit (any member)",
    description="The comment is attached to the post's current version, so later edits don't lose what it was "
                "about. A suggestion is the whole new text; the author applies it with "
                "POST /pieces/{piece_id}/suggestions/{comment_id}/apply. Suggestions can't be made once a post "
                "is approved (409).",
)
def comment(post_id: DatabasePathId, body: CommentIn, actor: Member, db: DB):
    piece = piece_in_workspace(db, actor, post_id)
    if body.suggestion:
        current = db.get(ContentVersion, piece.current_version_id) if piece.current_version_id else None
        check_suggestion(piece, current, body.suggestion)
    piece.comments.append(ReviewComment(version_id=piece.current_version_id, author_id=actor.id, body=body.body,
                                        suggestion=body.suggestion))
    if notify.author_id(piece) != actor.id:
        what = "suggested an edit to" if body.suggestion else "commented on"
        notify.send(db, [notify.author_id(piece)], f"{actor.email} {what} your {notify.post_name(piece)}",
                    link=notify.post_link(piece))
    db.commit()
    return _post(db, actor, post_id)
