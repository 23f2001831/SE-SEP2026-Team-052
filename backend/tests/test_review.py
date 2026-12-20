"""The review board on the database: decisions, the Manager's sign-off, reasons, history, comments, suggested
edits and brand flags (US8, US9)."""

import pytest
from sqlalchemy import select

from app.models import AuditLog, ContentPiece, ContentVersion, Notification

POSTS = "/api/v1/review/posts"
DECIDE = "POST /api/v1/review/posts/{post_id}/decision"
COMMENT = "POST /api/v1/review/posts/{post_id}/comments"


def decide(client, headers, post_id, action="approve", reason="Looks good to me.", **extra):
    return client.post(f"{POSTS}/{post_id}/decision", json={"action": action, "reason": reason, **extra},
                       headers=headers)


def get(client, headers, post_id):
    return client.get(f"{POSTS}/{post_id}", headers=headers).json()


# ---------- reading the board ----------


def test_posts_need_auth(client, refs):
    """GET /review/posts without a token is 401."""
    assert client.get(POSTS).status_code == 401


def test_board_lists_reviewable_posts_newest_first(client, auth, refs):
    """An Approver sees the six posts in review, awaiting sign-off, sent back or approved, the most recently
    submitted first; the dropped post isn't on their board."""
    posts = client.get(POSTS, headers=auth("approver")).json()
    assert len(posts) == 6
    assert {p["status"] for p in posts} == {"in_review", "awaiting_signoff", "changes_requested", "approved"}
    assert posts[0]["id"] == refs.pieces["linkedin_review"]


def test_filter_by_status(client, auth, refs):
    """?status=in_review returns only the three posts waiting; an unknown status is 422."""
    h = auth("approver")
    waiting = client.get(POSTS, params={"status": "in_review"}, headers=h).json()
    assert sorted(p["id"] for p in waiting) == sorted([refs.pieces["linkedin_review"],
                                                      refs.pieces["campus_instagram_review"],
                                                      refs.pieces["spring_bluesky_review"]])
    assert client.get(POSTS, params={"status": "scheduled"}, headers=h).status_code == 422
    assert client.get(POSTS, params={"status": "rejected"}, headers=h).json() == []  # not on an Approver's board


def test_another_workspace_sees_an_empty_board(client, auth):
    """Lena at Harbor Coffee sees none of Vibe Studio's posts."""
    assert client.get(POSTS, headers=auth("lena")).json() == []


def test_post_has_versions_and_comments(client, auth, refs):
    """The LinkedIn post shows both versions, the current one's text, and the comment made on version 2."""
    post = get(client, auth("approver"), refs.pieces["linkedin_review"])
    assert post["current_version"] == 2 and post["body"].startswith("Our spring line is live.")
    assert [(v["number"], v["created_by"]) for v in post["versions"]] == [(1, "creator@demo.dev"),
                                                                          (2, "creator@demo.dev")]
    assert post["author"] == "creator@demo.dev" and post["campaign_title"] == "Spring launch"
    assert [(c["version"], c["author"]) for c in post["comments"]] == [(2, "approver@demo.dev")]
    assert post["history"] == [] and post["flags"] == []


def test_history_comes_from_the_audit_log(client, auth, refs):
    """A post sent back shows who asked for changes, why, and on which version."""
    history = get(client, auth("creator"), refs.pieces["instagram_changes"])["history"]
    assert [(h["action"], h["status"], h["by"], h["version"]) for h in history] == [
        ("request_changes", "changes_requested", "approver@demo.dev", 1)]
    assert history[0]["reason"] == "Too many hashtags for our brand rules; keep it to three."


@pytest.mark.parametrize("key, kinds", [
    ("instagram_changes", ["hashtags"]),
    ("campus_facebook_rejected", ["banned_word", "banned_word"]),
])
def test_brand_flags_on_the_current_version(client, auth, refs, key, kinds):
    """Six hashtags on Instagram are flagged; "leverage" and "synergy" are flagged as banned words."""
    assert [f["kind"] for f in get(client, auth("approver"), refs.pieces[key])["flags"]] == kinds


def test_nothing_is_approved_without_an_approval_on_record(client, db, auth, refs):
    """Every approved, scheduled or published post has an "approve" decision in its history (US8)."""
    done = db.scalars(select(ContentPiece.id).where(ContentPiece.status.in_(["approved", "scheduled", "published"])))
    for piece_id in done:
        post = client.get(f"{POSTS}/{piece_id}", headers=auth("manager"))
        if post.status_code == 404:  # another workspace's post
            continue
        assert "approve" in [h["action"] for h in post.json()["history"]], piece_id


def test_unknown_or_foreign_post_is_404(client, auth, refs):
    """A post id that doesn't exist, or Vibe Studio's post asked for by Harbor Coffee, is 404."""
    assert client.get(f"{POSTS}/999999", headers=auth("approver")).status_code == 404
    assert client.get(f"{POSTS}/{refs.pieces['linkedin_review']}", headers=auth("lena")).status_code == 404


# ---------- decisions ----------


@pytest.mark.api(DECIDE)
def test_request_changes_records_the_decision(client, db, auth, refs):
    """200: the post moves to changes_requested; the decision is in its history and in the audit log on version 2."""
    piece_id = refs.pieces["linkedin_review"]
    res = decide(client, auth("approver"), piece_id, "request_changes", "Name one fabric, as discussed.")
    assert res.status_code == 200
    post = res.json()
    assert post["status"] == "changes_requested"
    assert post["history"][-1] == {**post["history"][-1], "action": "request_changes", "by": "approver@demo.dev",
                                   "version": 2, "reason": "Name one fabric, as discussed."}
    row = db.scalar(select(AuditLog).where(AuditLog.piece_id == piece_id, AuditLog.verb == "requested changes on"))
    current = db.get(ContentPiece, piece_id).current_version_id
    assert (row.from_status, row.to_status, row.version_id) == ("in_review", "changes_requested", current)


@pytest.mark.api(DECIDE)
def test_approvers_approval_waits_for_a_managers_sign_off(client, db, auth, refs):
    """An Approver's approval moves the post to awaiting_signoff (not approved), tells the author it's waiting and
    tells the Managers it's ready for sign-off; it can't be scheduled yet."""
    piece_id = refs.pieces["campus_instagram_review"]
    res = decide(client, auth("approver"), piece_id, reason="Fun and clear.")
    assert res.status_code == 200 and res.json()["status"] == "awaiting_signoff"
    assert res.json()["history"][-1] == {**res.json()["history"][-1], "action": "approve",
                                         "status": "awaiting_signoff", "by": "approver@demo.dev"}
    texts = {n.user_id: n.text for n in db.scalars(select(Notification).order_by(Notification.id.desc()).limit(2))}
    assert texts[refs.users["manager"]] == ("approver@demo.dev approved the Instagram post in Back-to-campus. It's "
                                            "ready for your sign-off")
    assert texts[refs.users["maya"]].endswith("it's waiting for a Manager's sign-off")
    res = client.post("/api/v1/calendar/schedule", json={"post_id": piece_id, "scheduled_at": "2099-01-01T10:00:00Z"},
                      headers=auth("manager"))
    assert res.status_code == 409


@pytest.mark.api(DECIDE)
def test_manager_signs_off(client, db, auth, refs):
    """A Manager's approval of a post awaiting sign-off makes it approved, recorded as "signed off"."""
    piece_id = refs.pieces["campus_linkedin_signoff"]
    res = decide(client, auth("manager"), piece_id, reason="Ship it.")
    assert res.status_code == 200 and res.json()["status"] == "approved"
    assert [(h["action"], h["status"], h["by"]) for h in res.json()["history"]] == [
        ("approve", "awaiting_signoff", "approver@demo.dev"), ("approve", "approved", "manager@demo.dev")]
    row = db.scalar(select(AuditLog).where(AuditLog.piece_id == piece_id, AuditLog.verb == "signed off"))
    assert (row.from_status, row.to_status) == ("awaiting_signoff", "approved")
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["maya"])
                     .order_by(Notification.id.desc()))
    assert note.text == "manager@demo.dev signed off your Linkedin post in Back-to-campus. It's ready to schedule"


@pytest.mark.parametrize("action, status", [("request_changes", "changes_requested"), ("reject", "rejected")])
def test_manager_can_send_back_at_sign_off(client, auth, refs, action, status):
    """At sign-off a Manager can still send the post back or drop it."""
    res = decide(client, auth("manager"), refs.pieces["campus_linkedin_signoff"], action, "Not this week.")
    assert res.status_code == 200 and res.json()["status"] == status


@pytest.mark.parametrize("who", ["approver", "dev"])
def test_approvers_cant_sign_off(client, auth, refs, who):
    """A post awaiting sign-off is the Managers' call: an Approver deciding it gets 403."""
    assert decide(client, auth(who), refs.pieces["campus_linkedin_signoff"]).status_code == 403


def test_a_managers_own_review_is_the_sign_off(client, auth, refs):
    """A Manager who reviews a post in review signs it off in the same step."""
    res = decide(client, auth("manager"), refs.pieces["campus_instagram_review"], reason="Good to go.")
    assert res.status_code == 200
    assert res.json()["status"] == "approved" and res.json()["history"][-1]["by"] == "manager@demo.dev"


def test_reject_needs_and_keeps_a_reason(client, auth, refs):
    """A Manager dropping a post is 200 and its reason is kept, whitespace tidied."""
    res = decide(client, auth("manager"), refs.pieces["campus_instagram_review"], "reject", "  Off   brief.  ")
    assert res.status_code == 200 and res.json()["history"][-1]["reason"] == "Off brief."


# ---------- sending back and dropping ----------

EDIT = "/api/v1/pieces/{}/edit"
SUBMIT = "/api/v1/pieces/{}/submit"


def revise_and_resubmit(client, auth, post_id, who="maya"):
    """The campaign's Creator changes the post and sends it again."""
    client.post(EDIT.format(post_id), json={"body": "A revised post. Shop the range."}, headers=auth(who))
    return client.post(SUBMIT.format(post_id), headers=auth(who))


@pytest.mark.parametrize("who", ["approver", "dev"])
def test_only_a_manager_can_drop_a_post(client, auth, refs, who):
    """An Approver who tries to drop a post gets 403 and is told to send it back instead."""
    res = decide(client, auth(who), refs.pieces["campus_instagram_review"], "reject", "Not for us.")
    assert res.status_code == 403 and "send it back" in res.json()["detail"]


def test_a_dropped_post_is_locked(client, db, auth, refs):
    """After a Manager drops a post, nobody can edit, resubmit or suggest edits on it (409), and the author is told."""
    post_id = refs.pieces["campus_instagram_review"]
    assert decide(client, auth("manager"), post_id, "reject", "Off brief.").json()["status"] == "rejected"
    assert client.post(EDIT.format(post_id), json={"body": "Try again."}, headers=auth("maya")).status_code == 409
    assert client.post(SUBMIT.format(post_id), headers=auth("maya")).status_code == 409
    res = client.post(f"{POSTS}/{post_id}/comments", json={"body": "How about this?", "suggestion": "New text."},
                      headers=auth("approver"))
    assert res.status_code == 409
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["maya"])
                     .order_by(Notification.id.desc()))
    assert note.text.startswith("manager@demo.dev dropped your Instagram post")


def test_a_dropped_post_leaves_the_approvers_board(client, auth, refs):
    """Once a Manager drops a post it is under the Dropped tab for the Manager and the campaign's Creator
    (read-only), and off the Approver's board."""
    post_id = refs.pieces["campus_instagram_review"]
    decide(client, auth("manager"), post_id, "reject", "Off brief.")
    for who in ["manager", "maya"]:
        dropped = client.get(POSTS, params={"status": "rejected"}, headers=auth(who)).json()
        assert post_id in [p["id"] for p in dropped]
    assert post_id not in [p["id"] for p in client.get(POSTS, headers=auth("approver")).json()]


def test_a_post_the_manager_sent_back_returns_to_the_manager(client, db, auth, refs):
    """Sent back at sign-off, then revised: it goes straight to awaiting_signoff, and only Managers are told."""
    post_id = refs.pieces["campus_linkedin_signoff"]
    decide(client, auth("manager"), post_id, "request_changes", "Mention the free shipping.")
    before = db.scalar(select(Notification.id).order_by(Notification.id.desc()))
    res = revise_and_resubmit(client, auth, post_id)
    assert res.status_code == 200 and res.json()["status"] == "awaiting_signoff"
    told = db.scalars(select(Notification.user_id).where(Notification.id > before)).all()
    assert refs.users["manager"] in told and refs.users["approver"] not in told
    # The Manager can sign it off at once; an Approver still can't.
    assert decide(client, auth("approver"), post_id).status_code == 403
    assert decide(client, auth("manager"), post_id, reason="Good now.").json()["status"] == "approved"


def test_a_post_the_approver_sent_back_returns_to_the_approver(client, auth, refs):
    """Sent back during review, then revised: it goes back to in_review for an Approver."""
    post_id = refs.pieces["campus_instagram_review"]
    decide(client, auth("approver"), post_id, "request_changes", "Shorter, please.")
    res = revise_and_resubmit(client, auth, post_id)
    assert res.status_code == 200 and res.json()["status"] == "in_review"


@pytest.mark.parametrize("body", [
    {"action": "reject", "reason": "  "},
    {"action": "approve"},
    {"action": "publish", "reason": "Ship it now"},
])
def test_decision_needs_a_known_action_and_a_reason(client, auth, refs, body):
    """A blank or missing reason, or an unknown action, is 422."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/decision", json=body, headers=auth("approver"))
    assert res.status_code == 422


@pytest.mark.parametrize("who", ["creator", "maya"])
def test_creators_cannot_decide(client, auth, refs, who):
    """A Creator's decision is 403, even on someone else's post."""
    assert decide(client, auth(who), refs.pieces["campus_instagram_review"]).status_code == 403


def test_decided_post_cannot_be_decided_again(client, auth, refs):
    """A decision on a post already sent back, or already signed off, is 409."""
    assert decide(client, auth("approver"), refs.pieces["instagram_changes"]).status_code == 409
    assert decide(client, auth("manager"), refs.pieces["stories_linkedin_approved"]).status_code == 409


@pytest.mark.api(DECIDE)
def test_no_one_reviews_a_post_they_wrote(client, db, auth, refs):
    """An Approver who wrote version 3 of a post can't decide it: 403, and the post stays in review."""
    piece = db.get(ContentPiece, refs.pieces["linkedin_review"])
    piece.versions.append(ContentVersion(number=3, body="A tighter hook.", note="edited",
                                         created_by_id=refs.users["approver"]))
    db.flush()
    piece.current_version = piece.versions[-1]
    db.commit()
    assert decide(client, auth("approver"), piece.id).status_code == 403
    assert get(client, auth("approver"), piece.id)["status"] == "in_review"


@pytest.mark.api(DECIDE)
def test_foreign_post_decision_is_404(client, auth, refs):
    """Lena at Harbor Coffee deciding a Vibe Studio post gets 404, and the post stays in review."""
    assert decide(client, auth("lena"), refs.pieces["linkedin_review"]).status_code == 404
    assert get(client, auth("approver"), refs.pieces["linkedin_review"])["status"] == "in_review"


# ---------- comments ----------


@pytest.mark.parametrize("who", ["approver", "creator", "manager"])
def test_anyone_on_the_campaign_can_comment(client, auth, refs, who):
    """201: the comment is attached to the current version (2) under the commenter's email (US9)."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/comments", json={"body": "Name the fabric?"},
                      headers=auth(who))
    assert res.status_code == 201
    assert res.json()["comments"][-1] == {**res.json()["comments"][-1], "version": 2,
                                          "author": f"{who}@demo.dev", "body": "Name the fabric?"}


@pytest.mark.api(COMMENT)
def test_comment_stays_on_its_version(client, db, auth, refs):
    """A comment made on version 2 still says version 2 after a third version is written."""
    url = f"{POSTS}/{refs.pieces['linkedin_review']}/comments"
    client.post(url, json={"body": "Shorter, please."}, headers=auth("approver"))
    piece = db.get(ContentPiece, refs.pieces["linkedin_review"])
    piece.versions.append(ContentVersion(number=3, body="Shorter.", created_by_id=refs.users["creator"]))
    db.flush()
    piece.current_version = piece.versions[-1]
    db.commit()
    post = get(client, auth("creator"), piece.id)
    assert post["current_version"] == 3 and [c["version"] for c in post["comments"]] == [2, 2]


@pytest.mark.parametrize("text", ["", " ", "x" * 2001])
def test_blank_or_long_comment_is_422(client, auth, refs, text):
    """An empty, blank or over-2,000-character comment is 422."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/comments", json={"body": text},
                      headers=auth("creator"))
    assert res.status_code == 422


def test_comment_on_foreign_post_is_404(client, auth, refs):
    """Commenting on another workspace's post is 404."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/comments", json={"body": "Hello there"},
                      headers=auth("omar"))
    assert res.status_code == 404


# ---------- suggested edits ----------

SUGGESTED = "Our spring line is live: lighter linen, bolder colours, made in small batches. #vibestudio"


@pytest.mark.api(COMMENT)
def test_comment_with_a_suggested_edit(client, db, auth, refs):
    """201: the comment carries the whole suggested text, not yet applied, and the author is told."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/comments",
                      json={"body": "Name the fabric like this?", "suggestion": f"  {SUGGESTED}\n"},
                      headers=auth("approver"))
    assert res.status_code == 201
    comment = res.json()["comments"][-1]
    assert (comment["suggestion"], comment["applied_in"], comment["version"]) == (SUGGESTED, None, 2)
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["creator"])
                     .order_by(Notification.id.desc()))
    assert note.text == "approver@demo.dev suggested an edit to your Linkedin post in Spring launch"
    assert note.link == f"/campaigns/{refs.campaigns['spring']}?post={refs.pieces['linkedin_review']}"


def test_suggestion_must_change_something(client, auth, refs):
    """Suggesting the current text is 422."""
    body = get(client, auth("approver"), refs.pieces["linkedin_review"])["body"]
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/comments",
                      json={"body": "Same?", "suggestion": body}, headers=auth("approver"))
    assert res.status_code == 422


def test_no_suggestions_once_approved(client, auth, refs):
    """A suggested edit on a post that's already approved is 409; a plain comment is still fine."""
    url = f"{POSTS}/{refs.pieces['stories_linkedin_approved']}/comments"
    assert client.post(url, json={"body": "Hm", "suggestion": "New"}, headers=auth("approver")).status_code == 409
    assert client.post(url, json={"body": "Nice one"}, headers=auth("approver")).status_code == 201


@pytest.mark.api(DECIDE)
def test_request_changes_with_a_suggested_edit(client, auth, refs):
    """A request for changes can carry a suggestion; it's kept as a comment with the reason, on the decided
    version."""
    res = decide(client, auth("approver"), refs.pieces["linkedin_review"], "request_changes", "Name the fabric.",
                 suggestion=SUGGESTED)
    assert res.status_code == 200 and res.json()["status"] == "changes_requested"
    comment = res.json()["comments"][-1]
    assert (comment["body"], comment["suggestion"], comment["version"]) == ("Name the fabric.", SUGGESTED, 2)


@pytest.mark.parametrize("action", ["approve", "reject"])
def test_suggestions_only_go_with_request_changes(client, auth, refs, action):
    """A suggestion with an approval or a rejection is 422: the author couldn't apply it."""
    assert decide(client, auth("approver"), refs.pieces["linkedin_review"], action, "Hm.",
                  suggestion=SUGGESTED).status_code == 422
