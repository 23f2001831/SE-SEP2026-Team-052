"""The notification bell: each person sees only their own, newest first, and can mark them read (US9)."""

from __future__ import annotations

NOTIFICATIONS = "/api/v1/notifications"
REVIEW = "/api/v1/review/posts"


def in_review_post(client, auth) -> dict:
    """The seeded post that is waiting for review, written by creator@demo.dev."""
    posts = client.get(f"{REVIEW}?status=in_review", headers=auth("approver")).json()
    return next(p for p in posts if p["author"] == "creator@demo.dev")


def mine(client, auth, who) -> list[dict]:
    return client.get(NOTIFICATIONS, headers=auth(who)).json()


def test_the_seed_leaves_each_person_their_own(client, auth, refs):
    """200: the Creator sees only notifications about their own posts, newest first."""
    res = client.get(NOTIFICATIONS, headers=auth("creator"))
    assert res.status_code == 200 and res.json()
    assert all("your" in n["text"] for n in res.json())
    assert [n["id"] for n in res.json()] == sorted((n["id"] for n in res.json()), reverse=True)


def test_an_approval_tells_the_author_it_waits_for_sign_off(client, auth, refs):
    """After the Approver approves, the author's newest notification says it waits for a Manager, and links the post."""
    post = in_review_post(client, auth)
    client.post(f"{REVIEW}/{post['id']}/decision", json={"action": "approve", "reason": "Clear and on brand"},
                headers=auth("approver"))
    newest = mine(client, auth, "creator")[0]
    assert newest["read"] is False and "approver@demo.dev approved your" in newest["text"]
    assert "sign-off" in newest["text"]
    assert newest["link"] == f"/campaigns/{post['campaign_id']}?post={post['id']}"


def test_a_comment_tells_the_author_but_not_the_commenter(client, auth, refs):
    """A Manager's comment notifies the author; the Manager gets nothing for their own comment."""
    post = in_review_post(client, auth)
    before = len(mine(client, auth, "manager"))
    client.post(f"{REVIEW}/{post['id']}/comments", json={"body": "Can we add the price?"}, headers=auth("manager"))
    assert "commented on your" in mine(client, auth, "creator")[0]["text"]
    assert len(mine(client, auth, "manager")) == before


def test_mark_read(client, auth, refs):
    """POST /read marks every unread notification as read and says how many."""
    unread = sum(not n["read"] for n in mine(client, auth, "creator"))
    res = client.post(f"{NOTIFICATIONS}/read", headers=auth("creator"))
    assert res.status_code == 200 and res.json() == {"marked": unread}
    assert all(n["read"] for n in mine(client, auth, "creator"))


def test_signed_out_is_401(client):
    """No token, no notifications."""
    assert client.get(NOTIFICATIONS).status_code == 401
