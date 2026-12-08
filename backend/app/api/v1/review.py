"""The review board on the database (US8, US9).

A post sent for review goes to an Approver. When the Approver approves it, it
waits for a Manager's sign-off; only the sign-off makes it "approved", ready to
schedule. A Manager who reviews a post themselves signs it off in the same step.
Either reviewer can send it back or reject it, and every decision needs a reason
(M1 C5). With a request for changes, or in a comment, a reviewer can suggest an
edit: the whole new text, which the author applies in one step, like a
suggestion in a code review. Nobody decides a post they wrote any version of.
Decisions are written to the audit log against the exact version they were made
on, which is also where the post's history comes from, so there is one record
of who decided what and when.
"""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.deps import DB, Actor, Member, piece_in_workspace
from app.core.errors import errors
from app.models import AuditLog, Campaign, ContentPiece, ContentVersion, ReviewComment, User
from app.schemas.campaigns import preview
from app.schemas.review import (
    CommentIn,
    CommentOut,
    DecisionIn,
    DecisionOut,
    FlagOut,
    PostOut,
    ReviewStatus,
    VersionOut,
)
from app.services import brand_check, notify
from app.services.audit import record

router = APIRouter(prefix="/api/v1/review", tags=["review"])

REVIEW_STATUSES = ("in_review", "awaiting_signoff", "changes_requested", "approved", "rejected")
REVIEWER_ROLES = {"approver", "manager"}
OUTCOME = {"approve": "approved", "request_changes": "changes_requested", "reject": "rejected"}
VERB = {"approve": "approved", "request_changes": "requested changes on", "reject": "rejected"}
SIGNED_OFF = "signed off"
ACTION_OF_VERB = {**{verb: action for action, verb in VERB.items()}, SIGNED_OFF: "approve"}
POSITIVE_VERBS = ("approved", SIGNED_OFF)
# Posts that can still change, so a suggested edit can still be applied
SUGGESTABLE = ("draft", "in_review", "awaiting_signoff", "changes_requested", "rejected")


def check_suggestion(piece: ContentPiece, current: ContentVersion | None, suggestion: str) -> None:
    if piece.status not in SUGGESTABLE:
        raise HTTPException(409, f"This post is {piece.status.replace('_', ' ')}, so edits can't be suggested")
    if current is not None and suggestion == current.body.strip():
        raise HTTPException(422, "suggestion: it's the same as the current text; change something first")


def _with_details(query):
    return query.options(
        selectinload(ContentPiece.campaign).selectinload(Campaign.brand_kit),
        selectinload(ContentPiece.versions),
        selectinload(ContentPiece.comments),
    )


def posts_out(db, pieces: list[ContentPiece]) -> list[PostOut]:
    """Pieces as review posts, with three queries in all instead of a few per piece."""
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
    emails = {u.id: u.email for u in db.scalars(select(User).where(User.id.in_(user_ids - {None})))}

    out = []
    for piece in pieces:
        current = next((v for v in piece.versions if v.id == piece.current_version_id), None)
        body = current.body if current else ""
        out.append(PostOut(
            id=piece.id,
            campaign_id=piece.campaign_id,
            campaign_title=piece.campaign.title,
            channel=piece.channel,
            status=piece.status,
            author=emails.get(piece.versions[0].created_by_id) if piece.versions else None,
            body=body,
            current_version=current.number if current else None,
            options=list(piece.options),
            selected_option=piece.selected_option,
            versions=[VersionOut(number=v.number, body=v.body, note=v.note, created_by=emails.get(v.created_by_id),
                                 created_at=v.created_at) for v in piece.versions],
            comments=[CommentOut(id=c.id, version=numbers.get(c.version_id), author=emails.get(c.author_id),
                                 body=c.body, suggestion=c.suggestion, applied_in=c.applied_in, at=c.created_at)
                      for c in piece.comments],
            history=[DecisionOut(action=ACTION_OF_VERB[row.verb], status=row.to_status, reason=row.comment,
                                 by=emails.get(row.actor_id), at=row.created_at, version=numbers.get(row.version_id))
                     for row in history[piece.id]],
            flags=[FlagOut(**flag) for flag in brand_check.check(body, piece.channel, piece.campaign.brand_kit)],
            submitted_at=piece.submitted_at,
            scheduled_at=piece.scheduled_at,
            # The key in the query changes with each new image, so browsers don't show a cached old one.
            image_url=f"/api/v1/pieces/{piece.id}/image?v={piece.image_key[:8]}" if piece.image_key else None,
            created_at=piece.created_at,
        ))
    return out


def _post(db, actor: Actor, post_id: int) -> PostOut:
    return posts_out(db, [piece_in_workspace(db, actor, post_id)])[0]


@router.get(
    "/posts", response_model=list[PostOut], responses=errors(401, 403), openapi_extra={"x-user-stories": ["US8"]},
    summary="Posts on the review board, most recently submitted first",
    description="Posts that are in review, sent back, approved or rejected. Filter with ?status=.",
)
def list_posts(actor: Member, db: DB, status: ReviewStatus | None = None):
    query = (
        select(ContentPiece)
        .join(Campaign)
        .where(Campaign.workspace_id == actor.workspace_id,
               ContentPiece.status.in_([status] if status else REVIEW_STATUSES))
        .order_by(ContentPiece.submitted_at.desc().nulls_last(), ContentPiece.id.desc())
    )
    return posts_out(db, list(db.scalars(_with_details(query))))


@router.get(
    "/posts/{post_id}", response_model=PostOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US8", "US9"]},
    summary="One post with its versions, comments, decisions and brand flags",
)
def get_post(post_id: int, actor: Member, db: DB):
    return _post(db, actor, post_id)


@router.post(
    "/posts/{post_id}/decision", response_model=PostOut, responses=errors(401, 403, 404, 409),
    openapi_extra={"x-user-stories": ["US8"]},
    summary="Decide a post: approve, request changes or reject (Approver or Manager)",
    description="A post in review is decided by an Approver or a Manager; an Approver's approval sends it to "
                "awaiting_signoff, and a Manager's approval signs it off (approved). A post awaiting sign-off is "
                "decided by a Manager only. Other posts can't be decided (409). A reason is required for every "
                "decision, and a request for changes can carry a suggested edit. Nobody can decide a post they "
                "wrote any version of (403).",
)
def decide(post_id: int, body: DecisionIn, actor: Member, db: DB):
    if actor.role not in REVIEWER_ROLES:
        raise HTTPException(403, "Only an Approver or Manager can review posts")
    piece = piece_in_workspace(db, actor, post_id)
    if piece.status == "awaiting_signoff" and actor.role != "manager":
        raise HTTPException(403, "This post is approved and waiting for a Manager's sign-off")
    if piece.status not in ("in_review", "awaiting_signoff"):
        raise HTTPException(409, f"Only posts in review or awaiting sign-off can be decided "
                                 f"(status={piece.status})")
    if actor.id in {v.created_by_id for v in piece.versions}:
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
    else:
        extra = " with a suggested edit" if body.suggestion else ""
        text = f"{actor.email} {verb} your {name}{extra}: “{body.reason}”"
    notify.send(db, [notify.author_id(piece)], text, link=link)
    db.commit()
    return _post(db, actor, post_id)


@router.post(
    "/posts/{post_id}/comments", status_code=201, response_model=PostOut, responses=errors(401, 403, 404),
    openapi_extra={"x-user-stories": ["US9"]},
    summary="Comment on a post, optionally with a suggested edit (any member)",
    description="The comment is attached to the post's current version, so later edits don't lose what it was "
                "about. A suggestion is the whole new text; the author applies it with "
                "POST /pieces/{piece_id}/suggestions/{comment_id}/apply. Suggestions can't be made once a post "
                "is approved (409).",
)
def comment(post_id: int, body: CommentIn, actor: Member, db: DB):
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
