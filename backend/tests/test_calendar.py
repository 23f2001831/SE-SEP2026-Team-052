"""The calendar on the database: scheduled posts, approved posts waiting for a time, and scheduling."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import AuditLog, ContentPiece

SCHEDULE = "POST /api/v1/calendar/schedule"


def at(days: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()


def schedule(client, headers, post_id, when=None):
    return client.post("/api/v1/calendar/schedule", json={"post_id": post_id, "scheduled_at": when or at(1)},
                       headers=headers)


def test_calendar_needs_auth(client, refs):
    """GET /calendar without a token is 401."""
    assert client.get("/api/v1/calendar").status_code == 401


def test_month_lists_scheduled_posts_from_the_database(client, auth, refs):
    """The current month is the default; its posts are the seeded scheduled and published ones of that month."""
    data = client.get("/api/v1/calendar", headers=auth("creator")).json()
    assert data["month"] == datetime.now(timezone.utc).date().isoformat()[:7]
    ids = {p["id"] for p in data["posts"]}
    assert ids <= {refs.pieces[k] for k in ("facebook_scheduled", "spring_linkedin_scheduled",
                                             "stories_blog_published", "stories_linkedin_published")}
    assert all(p["status"] in ("scheduled", "published") for p in data["posts"])


def test_upcoming_is_soonest_first(client, auth, refs):
    """Upcoming posts are the two scheduled in the future, soonest first."""
    items = client.get("/api/v1/calendar/upcoming", headers=auth("creator")).json()
    assert [p["id"] for p in items] == [refs.pieces["facebook_scheduled"], refs.pieces["spring_linkedin_scheduled"]]


def test_unscheduled_lists_approved_posts(client, auth, refs):
    """The approved Customer stories LinkedIn post is waiting for a time."""
    items = client.get("/api/v1/calendar/unscheduled", headers=auth("creator")).json()
    assert [p["id"] for p in items] == [refs.pieces["stories_linkedin_approved"]]


@pytest.mark.api(SCHEDULE)
def test_schedule_an_approved_post(client, db, auth, refs):
    """200: the post becomes scheduled at that time, leaves the unscheduled list and is in the audit log; again is 409."""
    h = auth("creator")
    post_id = refs.pieces["stories_linkedin_approved"]
    when = at(2)
    res = schedule(client, h, post_id, when)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "scheduled"
    assert datetime.fromisoformat(body["scheduled_at"]) == datetime.fromisoformat(when)
    assert client.get("/api/v1/calendar/unscheduled", headers=h).json() == []
    assert db.scalar(select(AuditLog).where(AuditLog.piece_id == post_id, AuditLog.verb == "scheduled"))
    assert schedule(client, h, post_id).status_code == 409


def test_only_approved_posts_can_be_scheduled(client, auth, refs):
    """A post in review is 409."""
    assert schedule(client, auth("creator"), refs.pieces["linkedin_review"]).status_code == 409


@pytest.mark.parametrize("when", ["2020-01-01T10:00:00Z", "2030-01-01T10:00:00"])
def test_past_or_naive_times_are_422(client, auth, refs, when):
    """A time in the past, or one without a timezone, is 422 and the post stays unscheduled."""
    assert schedule(client, auth("creator"), refs.pieces["stories_linkedin_approved"], when).status_code == 422


def test_unknown_or_foreign_post_is_404(client, auth, refs):
    """A post that doesn't exist, or one in another workspace, is 404."""
    assert schedule(client, auth("creator"), 999999).status_code == 404
    assert schedule(client, auth("lena"), refs.pieces["stories_linkedin_approved"]).status_code == 404


def test_bad_month_and_limit_are_422(client, auth):
    """A month like 2026-13 or 'soon', or limit=0, is 422."""
    h = auth("creator")
    assert client.get("/api/v1/calendar", params={"month": "2026-13"}, headers=h).status_code == 422
    assert client.get("/api/v1/calendar", params={"month": "soon"}, headers=h).status_code == 422
    assert client.get("/api/v1/calendar/upcoming", params={"limit": 0}, headers=h).status_code == 422


def test_schedule_takes_a_post_id_not_true_or_false(client, auth):
    """post_id true is 422 rather than being read as post 1."""
    assert schedule(client, auth("manager"), True).status_code == 422


def test_schedule_roles(client, auth, refs):
    """An Approver can't schedule (403); a Manager can (200)."""
    post_id = refs.pieces["stories_linkedin_approved"]
    assert schedule(client, auth("approver"), post_id).status_code == 403
    assert schedule(client, auth("manager"), post_id).status_code == 200


def test_creator_schedules_only_their_own_posts(client, auth, refs):
    """Maya, another Creator, can't schedule a post from a campaign she doesn't own: 403."""
    assert schedule(client, auth("maya"), refs.pieces["stories_linkedin_approved"]).status_code == 403


def test_other_workspaces_see_no_posts_or_events(client, auth):
    """Harbor Coffee's calendar has none of Vibe Studio's posts and no sample dates."""
    data = client.get("/api/v1/calendar", headers=auth("lena")).json()
    assert data["posts"] == [] and data["events"] == []
    assert client.get("/api/v1/calendar/upcoming", headers=auth("lena")).json() == []


def test_scheduled_post_shows_in_its_month(client, db, auth, refs):
    """A post scheduled for a later month is listed under that month."""
    post_id = refs.pieces["stories_linkedin_approved"]
    when = datetime.now(timezone.utc).replace(day=15, hour=10, minute=0, second=0, microsecond=0) + timedelta(days=62)
    assert schedule(client, auth("creator"), post_id, when.isoformat()).status_code == 200
    month = when.date().isoformat()[:7]
    data = client.get("/api/v1/calendar", params={"month": month}, headers=auth("creator")).json()
    assert post_id in [p["id"] for p in data["posts"]]
    db.expire_all()  # read the database, not this session's cached row
    assert db.get(ContentPiece, post_id).status == "scheduled"


def test_calendar_rejects_year_zero_and_handles_datetime_boundaries(client, auth):
    """Month 0000-01 is 422; 0001-01 and 9999-12 answer without running past the dates Python can hold."""
    headers = auth("creator")
    assert client.get("/api/v1/calendar", params={"month": "0000-01"}, headers=headers).status_code == 422
    assert client.get("/api/v1/calendar", params={"month": "0001-01"}, headers=headers).status_code == 200
    assert client.get("/api/v1/calendar", params={"month": "9999-12"}, headers=headers).status_code == 200
