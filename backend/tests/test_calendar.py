"""Calendar on sample data. Scheduling moves onto the database in M4."""

from datetime import date, timedelta

import pytest

from app.mock import calendar as mock

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture(autouse=True)
def _reset():
    mock.reset()
    yield
    mock.reset()


def schedule(client, headers, post_id, day=TOMORROW, **extra):
    return client.post("/api/v1/calendar/schedule", json={"post_id": post_id, "date": day, **extra}, headers=headers)


def test_calendar_needs_auth(client, refs):
    """GET /calendar without a token is 401."""
    assert client.get("/api/v1/calendar").status_code == 401


def test_current_month_has_content(client, auth):
    """The current month is the default and has posts or events."""
    data = client.get("/api/v1/calendar", headers=auth("creator")).json()
    assert data["month"] == date.today().isoformat()[:7]
    assert data["posts"] or data["events"]


def test_upcoming_is_sorted(client, auth):
    """Upcoming posts come back soonest first."""
    items = client.get("/api/v1/calendar/upcoming", headers=auth("creator")).json()
    times = [p["scheduled_at"] for p in items]
    assert times == sorted(times) and len(items) > 0


def test_schedule_moves_an_approved_post(client, auth):
    """Scheduling an approved post sets its time and status; scheduling it again is 409."""
    h = auth("creator")
    target = client.get("/api/v1/calendar/unscheduled", headers=h).json()[0]
    res = schedule(client, h, target["id"])
    assert res.status_code == 200
    assert res.json()["status"] == "scheduled" and res.json()["scheduled_at"].startswith(TOMORROW)
    assert target["id"] not in [p["id"] for p in client.get("/api/v1/calendar/unscheduled", headers=h).json()]
    assert schedule(client, h, target["id"]).status_code == 409


def test_schedule_unknown_post_is_404(client, auth):
    """Scheduling a post that doesn't exist is 404."""
    assert schedule(client, auth("creator"), "nope", "2026-01-01").status_code == 404


def test_bad_month_and_hour_are_422(client, auth):
    """A month like 2026-13 or 'soon', or hour 24, is 422."""
    h = auth("creator")
    assert client.get("/api/v1/calendar", params={"month": "2026-13"}, headers=h).status_code == 422
    assert client.get("/api/v1/calendar", params={"month": "soon"}, headers=h).status_code == 422
    assert schedule(client, h, "cp_10", "2030-01-01", hour=24).status_code == 422


def test_cannot_schedule_in_the_past(client, auth):
    """A date in the past is 422 and the post stays unscheduled."""
    h = auth("creator")
    target = client.get("/api/v1/calendar/unscheduled", headers=h).json()[0]
    assert schedule(client, h, target["id"], "2020-01-01").status_code == 422
    assert target["id"] in [p["id"] for p in client.get("/api/v1/calendar/unscheduled", headers=h).json()]


def test_upcoming_limit_bounds(client, auth):
    """limit=0 is 422; limit=1 returns one post."""
    h = auth("creator")
    assert client.get("/api/v1/calendar/upcoming", params={"limit": 0}, headers=h).status_code == 422
    assert len(client.get("/api/v1/calendar/upcoming", params={"limit": 1}, headers=h).json()) == 1


def test_schedule_roles(client, auth):
    """An Approver can't schedule (403); a Manager can (200)."""
    target = client.get("/api/v1/calendar/unscheduled", headers=auth("creator")).json()[0]
    assert schedule(client, auth("approver"), target["id"]).status_code == 403
    assert schedule(client, auth("manager"), target["id"]).status_code == 200


def test_creator_schedules_only_their_own_posts(client, auth):
    """Maya, another Creator, can't schedule a post from a campaign she doesn't own: 403."""
    target = client.get("/api/v1/calendar/unscheduled", headers=auth("creator")).json()[0]
    assert schedule(client, auth("maya"), target["id"]).status_code == 403
