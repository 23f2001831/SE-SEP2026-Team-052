from fastapi.testclient import TestClient

from app.main import app
from app.mock.review import POSTS

client = TestClient(app)


def auth(email="rishav+approver@demo.dev"):
    token = client.post("/api/v1/auth/login", json={"email": email, "password": "123456"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_posts_need_auth():
    assert client.get("/api/v1/review/posts").status_code == 401


def test_list_and_filter():
    h = auth()
    all_posts = client.get("/api/v1/review/posts", headers=h).json()
    assert len(all_posts) >= 5
    approved = client.get("/api/v1/review/posts", params={"status": "approved"}, headers=h).json()
    assert approved and all(p["status"] == "approved" for p in approved)
    assert client.get("/api/v1/review/posts", params={"status": "nope"}, headers=h).status_code == 422


def test_decision_requires_reason():
    h = auth()
    res = client.post("/api/v1/review/posts/p_5/decision", json={"action": "approve", "reason": "  "}, headers=h)
    assert res.status_code == 422
    res = client.post("/api/v1/review/posts/p_5/decision", json={"action": "approve"}, headers=h)
    assert res.status_code == 422


def test_decision_updates_status_and_history():
    h = auth()
    before = len(client.get("/api/v1/review/posts/p_2", headers=h).json()["history"])
    res = client.post("/api/v1/review/posts/p_2/decision",
                      json={"action": "request_changes", "reason": "Tighten the hook."}, headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "changes_requested"
    assert len(body["history"]) == before + 1
    assert body["history"][-1]["by"] == "rishav+approver@demo.dev"


def test_unknown_post_404():
    res = client.post("/api/v1/review/posts/zzz/decision", json={"action": "reject", "reason": "nope nope"}, headers=auth())
    assert res.status_code == 404


def test_creator_cannot_decide():
    res = client.post("/api/v1/review/posts/p_5/decision",
                      json={"action": "approve", "reason": "Looks good to me."}, headers=auth("rishav+creator@demo.dev"))
    assert res.status_code == 403


def test_decided_post_cannot_be_decided_again():
    res = client.post("/api/v1/review/posts/p_3/decision",
                      json={"action": "reject", "reason": "Changed my mind."}, headers=auth())
    assert res.status_code == 409


def test_no_self_review():
    post = next(p for p in POSTS if p["id"] == "p_5")
    original = post["author"]
    post["author"] = "rishav+approver@demo.dev"
    try:
        res = client.post("/api/v1/review/posts/p_5/decision",
                          json={"action": "approve", "reason": "Ship it."}, headers=auth())
        assert res.status_code == 403
        assert post["status"] == "in_review"
    finally:
        post["author"] = original


def test_manager_can_decide():
    res = client.post("/api/v1/review/posts/p_5/decision",
                      json={"action": "approve", "reason": "Good to go."}, headers=auth("rishav+manager@demo.dev"))
    assert res.status_code == 200
    assert res.json()["history"][-1]["by"] == "rishav+manager@demo.dev"


def test_platform_admin_cannot_see_review_board():
    assert client.get("/api/v1/review/posts", headers=auth("rishav+platform@demo.dev")).status_code == 403
