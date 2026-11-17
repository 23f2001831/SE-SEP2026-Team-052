"""Review board on sample data (US8). The review PR moves it onto the database."""

import pytest

from app.mock import review as mock


@pytest.fixture(autouse=True)
def _reset():
    mock.reset()
    yield
    mock.reset()


def decide(client, headers, post_id, action="approve", reason="Looks good to me."):
    return client.post(f"/api/v1/review/posts/{post_id}/decision", json={"action": action, "reason": reason},
                       headers=headers)


def test_posts_need_auth(client, refs):
    """GET /review/posts without a token is 401."""
    assert client.get("/api/v1/review/posts").status_code == 401


def test_list_and_filter(client, auth):
    """All posts are listed; ?status=approved returns only approved ones; an unknown status is 422."""
    h = auth("approver")
    assert len(client.get("/api/v1/review/posts", headers=h).json()) >= 5
    approved = client.get("/api/v1/review/posts", params={"status": "approved"}, headers=h).json()
    assert approved and all(p["status"] == "approved" for p in approved)
    assert client.get("/api/v1/review/posts", params={"status": "nope"}, headers=h).status_code == 422


@pytest.mark.parametrize("body", [{"action": "approve", "reason": "  "}, {"action": "approve"}])
def test_decision_requires_reason(client, auth, body):
    """A decision with a blank or missing reason is 422."""
    res = client.post("/api/v1/review/posts/p_5/decision", json=body, headers=auth("approver"))
    assert res.status_code == 422


def test_decision_updates_status_and_history(client, auth):
    """Requesting changes moves the post to changes_requested and adds the decision to its history."""
    res = decide(client, auth("approver"), "p_2", "request_changes", "Tighten the hook.")
    assert res.status_code == 200
    assert res.json()["status"] == "changes_requested"
    assert res.json()["history"][-1]["by"] == "approver@demo.dev"


def test_unknown_post_is_404(client, auth):
    """A decision on a post that doesn't exist is 404."""
    assert decide(client, auth("approver"), "zzz", "reject", "nope nope").status_code == 404


def test_creator_cannot_decide(client, auth):
    """A Creator's decision is 403."""
    assert decide(client, auth("creator"), "p_5").status_code == 403


def test_decided_post_cannot_be_decided_again(client, auth):
    """A decision on an already approved post is 409."""
    assert decide(client, auth("approver"), "p_3", "reject", "Changed my mind.").status_code == 409


def test_no_self_review(client, auth):
    """An Approver can't decide their own post: 403, and the post stays in review."""
    post = next(p for p in mock.POSTS if p["id"] == "p_5")
    post["author"] = "approver@demo.dev"
    assert decide(client, auth("approver"), "p_5").status_code == 403
    assert post["status"] == "in_review"


def test_manager_can_decide(client, auth):
    """A Manager's approval is 200 and recorded under their email."""
    res = decide(client, auth("manager"), "p_5", reason="Good to go.")
    assert res.status_code == 200 and res.json()["history"][-1]["by"] == "manager@demo.dev"
