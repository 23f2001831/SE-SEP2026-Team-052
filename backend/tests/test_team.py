from fastapi.testclient import TestClient

from app.api.v1 import team
from app.main import app

client = TestClient(app)


def auth(role):
    res = client.post("/api/v1/auth/login", json={"email": f"rishav+{role}@demo.dev", "password": "123456"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_team_needs_auth():
    assert client.get("/api/v1/team/members").status_code == 401


def test_members_and_overview():
    h = auth("creator")
    members = client.get("/api/v1/team/members", headers=h).json()
    assert {"campaigns", "pieces", "reviews"} <= members[0].keys()
    ov = client.get("/api/v1/team/overview", headers=h).json()
    assert ov["members"] == len(members)
    assert ov["posts"]["in_review"] >= 1 and ov["posts"]["approved"] >= 1


def test_activity_sorted():
    acts = client.get("/api/v1/team/activity", headers=auth("creator")).json()
    assert [a["at"] for a in acts] == sorted((a["at"] for a in acts), reverse=True)


def test_invite_permissions():
    team.INVITES.clear()
    body = lambda r, e: {"email": e, "role": r}  # noqa: E731
    assert client.post("/api/v1/team/invites", json=body("creator", "a@x.dev"), headers=auth("creator")).status_code == 403
    assert client.post("/api/v1/team/invites", json=body("creator", "b@x.dev"), headers=auth("approver")).status_code == 403
    assert client.post("/api/v1/team/invites", json=body("creator", "c@x.dev"), headers=auth("manager")).status_code == 201
    assert client.post("/api/v1/team/invites", json=body("approver", "d@x.dev"), headers=auth("manager")).status_code == 201
    assert client.post("/api/v1/team/invites", json=body("creator", "c@x.dev"), headers=auth("manager")).status_code == 409
    assert len(client.get("/api/v1/team/invites", headers=auth("creator")).json()) == 2


def test_unknown_invite_role_is_422():
    res = client.post("/api/v1/team/invites", json={"email": "z@x.dev", "role": "owner"}, headers=auth("manager"))
    assert res.status_code == 422


def test_members_are_this_workspace_only():
    emails = {m["email"] for m in client.get("/api/v1/team/members", headers=auth("manager")).json()}
    assert "rishav+platform@demo.dev" not in emails
    assert {"rishav+creator@demo.dev", "rishav+approver@demo.dev", "rishav+manager@demo.dev"} <= emails
    assert client.get("/api/v1/team/members", headers=auth("platform")).status_code == 403
