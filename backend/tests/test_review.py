"""The review board on the database: decisions, reasons, history, comments and brand flags (US8, US9)."""

import pytest
from sqlalchemy import select

from app.models import AuditLog, ContentPiece, ContentVersion

POSTS = "/api/v1/review/posts"
DECIDE = "POST /api/v1/review/posts/{post_id}/decision"
COMMENT = "POST /api/v1/review/posts/{post_id}/comments"


def decide(client, headers, post_id, action="approve", reason="Looks good to me."):
    return client.post(f"{POSTS}/{post_id}/decision", json={"action": action, "reason": reason}, headers=headers)


def get(client, headers, post_id):
    return client.get(f"{POSTS}/{post_id}", headers=headers).json()


# ---------- reading the board ----------


def test_posts_need_auth(client, refs):
    """GET /review/posts without a token is 401."""
    assert client.get(POSTS).status_code == 401


def test_board_lists_reviewable_posts_newest_first(client, auth, refs):
    """The five posts in review, sent back, approved or rejected; the most recently submitted comes first."""
    posts = client.get(POSTS, headers=auth("approver")).json()
    assert len(posts) == 5
    assert {p["status"] for p in posts} == {"in_review", "changes_requested", "approved", "rejected"}
    assert posts[0]["id"] == refs.pieces["linkedin_review"]


def test_filter_by_status(client, auth, refs):
    """?status=in_review returns only the two posts waiting; an unknown status is 422."""
    h = auth("approver")
    waiting = client.get(POSTS, params={"status": "in_review"}, headers=h).json()
    assert sorted(p["id"] for p in waiting) == sorted([refs.pieces["linkedin_review"],
                                                      refs.pieces["campus_instagram_review"]])
    assert client.get(POSTS, params={"status": "scheduled"}, headers=h).status_code == 422


def test_another_workspace_sees_an_empty_board(client, auth):
    """Lena at Harbor Coffee sees none of Vibe Studio's posts."""
    assert client.get(POSTS, headers=auth("lena")).json() == []


def test_post_has_versions_and_comments(client, auth, refs):
    """The LinkedIn post shows both versions, the current one's text, and the comment made on version 2."""
    post = get(client, auth("maya"), refs.pieces["linkedin_review"])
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


def test_manager_can_approve(client, auth, refs):
    """A Manager's approval is 200 and recorded under their email."""
    res = decide(client, auth("manager"), refs.pieces["campus_instagram_review"], reason="Good to go.")
    assert res.status_code == 200
    assert res.json()["status"] == "approved" and res.json()["history"][-1]["by"] == "manager@demo.dev"


def test_reject_needs_and_keeps_a_reason(client, auth, refs):
    """A rejection is 200 and its reason is kept, whitespace tidied."""
    res = decide(client, auth("approver"), refs.pieces["campus_instagram_review"], "reject", "  Off   brief.  ")
    assert res.status_code == 200 and res.json()["history"][-1]["reason"] == "Off brief."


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
    """A decision on a post already sent back is 409."""
    assert decide(client, auth("approver"), refs.pieces["instagram_changes"]).status_code == 409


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


@pytest.mark.parametrize("who", ["maya", "creator", "manager"])
def test_any_member_can_comment(client, auth, refs, who):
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
