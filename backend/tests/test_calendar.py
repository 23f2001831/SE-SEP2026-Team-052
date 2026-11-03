from datetime import date

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def auth():
    res = client.post("/api/v1/auth/login", json={"email": "rishav+creator@demo.dev", "password": "123456"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_calendar_needs_auth():
    assert client.get("/api/v1/calendar").status_code == 401


def test_current_month_has_content():
    data = client.get("/api/v1/calendar", headers=auth()).json()
    assert data["month"] == date.today().isoformat()[:7]
    assert data["posts"] or data["events"]


def test_upcoming_sorted():
    items = client.get("/api/v1/calendar/upcoming", headers=auth()).json()
    times = [p["scheduled_at"] for p in items]
    assert times == sorted(times) and len(items) > 0


def test_schedule_moves_approved_post():
    h = auth()
    target = client.get("/api/v1/calendar/unscheduled", headers=h).json()[0]
    day = date.today().isoformat()
    res = client.post("/api/v1/calendar/schedule", json={"post_id": target["id"], "date": day}, headers=h)
    assert res.status_code == 200
    assert res.json()["status"] == "scheduled"
    assert res.json()["scheduled_at"].startswith(day)
    ids = [p["id"] for p in client.get("/api/v1/calendar/unscheduled", headers=h).json()]
    assert target["id"] not in ids
    again = client.post("/api/v1/calendar/schedule", json={"post_id": target["id"], "date": day}, headers=h)
    assert again.status_code == 409


def test_schedule_unknown_post():
    res = client.post("/api/v1/calendar/schedule", json={"post_id": "nope", "date": "2026-01-01"}, headers=auth())
    assert res.status_code == 404


def test_bad_month_and_hour_rejected():
    h = auth()
    assert client.get("/api/v1/calendar", params={"month": "2026-13"}, headers=h).status_code == 422
    assert client.get("/api/v1/calendar", params={"month": "soon"}, headers=h).status_code == 422
    res = client.post("/api/v1/calendar/schedule", json={"post_id": "cp_10", "date": "2030-01-01", "hour": 24}, headers=h)
    assert res.status_code == 422
