from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def auth(role="creator"):
    res = client.post("/api/v1/auth/login", json={"email": f"rishav+{role}@demo.dev", "password": "123456"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_overview_needs_auth():
    assert client.get("/api/v1/insights/overview").status_code == 401


def test_overview_default_7d():
    body = client.get("/api/v1/insights/overview", headers=auth()).json()
    assert body["range"] == "7d" and body["sample"] is True
    assert len(body["impressions_daily"]) == 7
    assert {"posts", "approval_rate", "avg_hours_to_approval", "impressions", "clicks"} <= body["kpis"].keys()
    assert sum(s["count"] for s in body["by_status"]) == body["kpis"]["posts"]


def test_range_changes_response():
    h = auth()
    a = client.get("/api/v1/insights/overview?range=7d", headers=h).json()
    b = client.get("/api/v1/insights/overview?range=30d", headers=h).json()
    assert b["kpis"]["posts"] > a["kpis"]["posts"]
    assert b["top_posts"][0]["piece_id"] in {"p_1", "p_2", "p_3"}


def test_bad_range_rejected():
    assert client.get("/api/v1/insights/overview?range=1y", headers=auth()).status_code == 422


def test_daily_series_matches_range_and_kpi():
    h = auth()
    for rng, days in (("7d", 7), ("30d", 30)):
        body = client.get("/api/v1/insights/overview", params={"range": rng}, headers=h).json()
        assert len(body["impressions_daily"]) == days
        assert sum(body["impressions_daily"]) == body["kpis"]["impressions"]


def test_top_posts_are_published():
    h = auth()
    for rng in ("7d", "30d"):
        body = client.get("/api/v1/insights/overview", params={"range": rng}, headers=h).json()
        assert all(p["status"] == "published" for p in body["top_posts"])


def test_scope_follows_role():
    assert client.get("/api/v1/insights/overview", headers=auth()).json()["scope"] == "own"
    for role in ("approver", "manager"):
        assert client.get("/api/v1/insights/overview", headers=auth(role)).json()["scope"] == "workspace"
    assert client.get("/api/v1/insights/overview", headers=auth("platform")).status_code == 403
