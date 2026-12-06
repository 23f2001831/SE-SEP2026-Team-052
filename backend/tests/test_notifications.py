"""The notification bell: decisions and comments tell the post's author, and each person sees only their own (US9)."""

from __future__ import annotations

NOTIFICATIONS = "/api/v1/notifications"
REVIEW = "/api/v1/review/posts"


def in_review_post(client, auth) -> dict:
    """The seeded post that is waiting for review, written by creator@demo.dev."""
    posts = client.get(f"{REVIEW}?status=in_review", headers=auth("approver")).json()
    return next(p for p in posts if p["author"] == "creator@demo.dev")


def test_nobody_has_notifications_at_the_start(client, auth, refs):
    """200 and an empty list before anything happens."""
    res = client.get(NOTIFICATIONS, headers=auth("creator"))
    assert res.status_code == 200 and res.json() == []


def test_a_decision_tells_the_author_with_the_reason(client, auth, refs):
    """After the Approver approves, the author has one unread notification that quotes the reason."""
    post = in_review_post(client, auth)
    client.post(f"{REVIEW}/{post['id']}/decision", json={"action": "approve", "reason": "Clear and on brand"},
                headers=auth("approver"))
    items = client.get(NOTIFICATIONS, headers=auth("creator")).json()
    assert len(items) == 1 and items[0]["read"] is False
    assert "approver@demo.dev approved" in items[0]["text"] and "Clear and on brand" in items[0]["text"]
    assert items[0]["link"] == f"/campaigns/{post['campaign_id']}"
    assert client.get(NOTIFICATIONS, headers=auth("approver")).json() == []


def test_a_comment_tells_the_author_but_not_the_commenter(client, auth, refs):
    """A Manager's comment notifies the author; the Manager gets nothing for their own comment."""
    post = in_review_post(client, auth)
    client.post(f"{REVIEW}/{post['id']}/comments", json={"body": "Can we add the price?"}, headers=auth("manager"))
    assert "commented on your" in client.get(NOTIFICATIONS, headers=auth("creator")).json()[0]["text"]
    assert client.get(NOTIFICATIONS, headers=auth("manager")).json() == []


def test_mark_read(client, auth, refs):
    """POST /read marks every unread notification as read and says how many."""
    post = in_review_post(client, auth)
    client.post(f"{REVIEW}/{post['id']}/comments", json={"body": "Looks good"}, headers=auth("manager"))
    res = client.post(f"{NOTIFICATIONS}/read", headers=auth("creator"))
    assert res.status_code == 200 and res.json() == {"marked": 1}
    assert all(n["read"] for n in client.get(NOTIFICATIONS, headers=auth("creator")).json())


def test_signed_out_is_401(client):
    """No token, no notifications."""
    assert client.get(NOTIFICATIONS).status_code == 401
