"""The calendar on the database: scheduled posts, approved posts waiting for a time, scheduling and the dates."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models import AuditLog, CalendarEvent, ContentPiece, Notification, PublishAttempt
from app.services import publishing

SCHEDULE = "POST /api/v1/calendar/schedule"
UNSCHEDULE = "DELETE /api/v1/calendar/schedule/{post_id}"
EVENTS = "POST /api/v1/calendar/events"
EVENT = "PATCH /api/v1/calendar/events/{event_id}"
REMOVE_EVENT = "DELETE /api/v1/calendar/events/{event_id}"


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
    """200: the post becomes scheduled at that time, leaves the unscheduled list and is in the audit log."""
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


@pytest.mark.api(SCHEDULE)
def test_reschedule_moves_a_scheduled_post(client, db, auth, refs):
    """Scheduling a scheduled post again moves it to the new time and records "rescheduled"."""
    h = auth("creator")
    post_id = refs.pieces["facebook_scheduled"]
    when = at(9)
    res = schedule(client, h, post_id, when)
    assert res.status_code == 200
    assert datetime.fromisoformat(res.json()["scheduled_at"]) == datetime.fromisoformat(when)
    row = db.scalar(select(AuditLog).where(AuditLog.piece_id == post_id, AuditLog.verb == "rescheduled"))
    assert row and (row.from_status, row.to_status) == ("scheduled", "scheduled")


def test_published_posts_cannot_be_moved(client, auth, refs):
    """A published post is 409 for scheduling and for taking off the calendar."""
    h = auth("manager")
    post_id = refs.pieces["stories_blog_published"]
    assert schedule(client, h, post_id).status_code == 409
    assert client.delete(f"/api/v1/calendar/schedule/{post_id}", headers=h).status_code == 409


@pytest.mark.api(UNSCHEDULE)
def test_unschedule_puts_the_post_back_to_approved(client, db, auth, refs):
    """200: the post is approved again with no time, waits in the unscheduled list, and the change is audited."""
    h = auth("creator")
    post_id = refs.pieces["facebook_scheduled"]
    res = client.delete(f"/api/v1/calendar/schedule/{post_id}", headers=h)
    assert res.status_code == 200
    assert res.json()["status"] == "approved" and res.json()["scheduled_at"] is None
    assert post_id in [p["id"] for p in client.get("/api/v1/calendar/unscheduled", headers=h).json()]
    assert db.scalar(select(AuditLog).where(AuditLog.piece_id == post_id, AuditLog.verb == "unscheduled"))
    assert client.delete(f"/api/v1/calendar/schedule/{post_id}", headers=h).status_code == 409


def test_unschedule_roles(client, auth, refs):
    """An Approver can't take a post off the calendar (403), nor can another Creator (403); unknown posts are 404."""
    post_id = refs.pieces["facebook_scheduled"]
    assert client.delete(f"/api/v1/calendar/schedule/{post_id}", headers=auth("approver")).status_code == 403
    assert client.delete(f"/api/v1/calendar/schedule/{post_id}", headers=auth("maya")).status_code == 403
    assert client.delete("/api/v1/calendar/schedule/999999", headers=auth("manager")).status_code == 404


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


@pytest.mark.parametrize("who, expected", [("creator", True), ("manager", True), ("maya", False), ("approver", False)])
def test_can_schedule_says_who_may_move_a_post(client, auth, refs, who, expected):
    """can_schedule is true for the campaign's Creator and Managers on approved and scheduled posts, never on
    published ones, so the calendar only offers what will work."""
    h = auth(who)
    waiting = client.get("/api/v1/calendar/unscheduled", headers=h).json()
    assert [p["can_schedule"] for p in waiting] == [expected]
    posts = client.get("/api/v1/calendar", headers=h).json()["posts"]
    assert all(p["can_schedule"] == (expected and p["status"] == "scheduled") for p in posts)


def test_other_workspaces_see_no_posts_or_events(client, auth):
    """Harbor Coffee's calendar has none of Vibe Studio's posts or dates."""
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


def month_of(day: str) -> dict:
    return {"month": day[:7]}


def test_month_lists_the_workspace_dates_from_the_database(client, db, auth):
    """The month's dates are the workspace's own rows, in date order, and none from other months."""
    data = client.get("/api/v1/calendar", headers=auth("creator")).json()
    month = data["month"]
    rows = db.scalars(select(CalendarEvent).where(CalendarEvent.workspace_id == 1).order_by(CalendarEvent.date)).all()
    assert [e["id"] for e in data["events"]] == [e.id for e in rows if e.date.isoformat()[:7] == month]
    assert all(e["date"][:7] == month for e in data["events"])


@pytest.mark.api(EVENTS)
def test_manager_adds_a_date(client, db, auth):
    """201: the date is stored, shows in its month for everyone in the workspace and is in the audit log."""
    day = (datetime.now(timezone.utc).date() + timedelta(days=40)).isoformat()
    res = client.post("/api/v1/calendar/events", json={"date": day, "title": "  Summer sale  ", "kind": "product_drop"},
                      headers=auth("manager"))
    assert res.status_code == 201
    event = res.json()
    assert event["title"] == "Summer sale" and event["kind"] == "product_drop" and isinstance(event["id"], int)
    listed = client.get("/api/v1/calendar", params=month_of(day), headers=auth("creator")).json()["events"]
    assert event in listed
    assert db.scalar(select(AuditLog).where(AuditLog.verb == "added date", AuditLog.target == f"Summer sale ({day})"))
    lena = client.get("/api/v1/calendar", params=month_of(day), headers=auth("lena")).json()["events"]
    assert event not in lena


def test_a_new_date_is_internal_unless_said_otherwise(client, auth):
    """kind defaults to internal."""
    res = client.post("/api/v1/calendar/events", json={"date": "2031-02-03", "title": "Retro"}, headers=auth("manager"))
    assert res.status_code == 201 and res.json()["kind"] == "internal"


@pytest.mark.parametrize("body", [
    {"date": "2031-02-03", "title": "   "},
    {"date": "2031-02-03", "title": "x" * 121},
    {"date": "2031-02-30", "title": "Launch"},
    {"date": "2031-02-03", "title": "Launch", "kind": "party"},
    {"title": "Launch"},
])
def test_bad_dates_are_422(client, auth, body):
    """A blank or overlong name, an impossible day, an unknown kind or a missing day is 422."""
    assert client.post("/api/v1/calendar/events", json=body, headers=auth("manager")).status_code == 422


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_change_dates(client, db, auth, who):
    """Creators and Approvers can't add, change or remove dates: 403."""
    event_id = db.scalar(select(CalendarEvent.id).where(CalendarEvent.workspace_id == 1))
    h = auth(who)
    assert client.post("/api/v1/calendar/events", json={"date": "2031-02-03", "title": "Mine"},
                       headers=h).status_code == 403
    assert client.patch(f"/api/v1/calendar/events/{event_id}", json={"title": "Mine"}, headers=h).status_code == 403
    assert client.delete(f"/api/v1/calendar/events/{event_id}", headers=h).status_code == 403


@pytest.mark.api(EVENT)
def test_manager_changes_a_date(client, db, auth):
    """200: only the fields sent change, and the change is audited."""
    event = db.scalars(select(CalendarEvent).where(CalendarEvent.workspace_id == 1)).first()
    before_kind = event.kind
    res = client.patch(f"/api/v1/calendar/events/{event.id}", json={"date": "2031-03-04", "title": "Moved"},
                       headers=auth("manager"))
    assert res.status_code == 200
    assert res.json() == {"id": event.id, "date": "2031-03-04", "title": "Moved", "kind": before_kind}
    assert db.scalar(select(AuditLog).where(AuditLog.verb == "changed date", AuditLog.target == "Moved (2031-03-04)"))
    assert client.patch(f"/api/v1/calendar/events/{event.id}", json={"title": ""},
                        headers=auth("manager")).status_code == 422


@pytest.mark.api(REMOVE_EVENT)
def test_manager_removes_a_date(client, db, auth):
    """204: the date is gone from the database and the calendar; removing it again is 404."""
    event_id = db.scalar(select(CalendarEvent.id).where(CalendarEvent.workspace_id == 1))
    h = auth("manager")
    assert client.delete(f"/api/v1/calendar/events/{event_id}", headers=h).status_code == 204
    db.expire_all()
    assert db.get(CalendarEvent, event_id) is None
    assert db.scalar(select(AuditLog).where(AuditLog.verb == "removed date"))
    assert client.delete(f"/api/v1/calendar/events/{event_id}", headers=h).status_code == 404


def test_another_workspace_cannot_touch_the_dates(client, db, auth):
    """Harbor Coffee's Manager gets 404 for Vibe Studio's dates."""
    event_id = db.scalar(select(CalendarEvent.id).where(CalendarEvent.workspace_id == 1))
    assert client.patch(f"/api/v1/calendar/events/{event_id}", json={"title": "Ours"},
                        headers=auth("lena")).status_code == 404
    assert client.delete(f"/api/v1/calendar/events/{event_id}", headers=auth("lena")).status_code == 404


def test_the_scheduler_publishes_due_posts(client, db, auth, refs):
    """A due post is published once: status, publish attempt, audit row, owner notification; later posts wait."""
    due, later = refs.pieces["facebook_scheduled"], refs.pieces["spring_linkedin_scheduled"]
    piece = db.get(ContentPiece, due)
    owner = piece.campaign.owner_id
    when = piece.scheduled_at
    assert db.get(ContentPiece, later).scheduled_at > when

    assert publishing.publish_due(db, now=when) == 1
    assert publishing.publish_due(db, now=when) == 0  # nothing is published twice
    db.expire_all()
    assert db.get(ContentPiece, due).status == "published"
    assert db.get(ContentPiece, later).status == "scheduled"
    attempt = db.scalar(select(PublishAttempt).where(PublishAttempt.piece_id == due))
    assert attempt.success and attempt.publisher == publishing.PUBLISHER and attempt.response == publishing.RECORDED
    row = db.scalar(select(AuditLog).where(AuditLog.piece_id == due, AuditLog.verb == "published"))
    assert row.actor_id is None and (row.from_status, row.to_status) == ("scheduled", "published")
    assert db.scalar(select(Notification).where(Notification.user_id == owner, Notification.text.like("%published")))
    assert publishing.last_run == when

    feed = client.get("/api/v1/team/activity", headers=auth("manager")).json()
    assert any(r["actor"] == "scheduler" and r["verb"] == "published" for r in feed)


def test_a_channel_error_fails_only_that_post(client, db, auth, refs, monkeypatch):
    """If the channel raises, the post is marked failed with the error kept; it can be scheduled again."""
    piece = db.get(ContentPiece, refs.pieces["facebook_scheduled"])
    monkeypatch.setattr(publishing, "_send", lambda p: (_ for _ in ()).throw(RuntimeError("token expired")))
    assert publishing.publish_due(db, now=piece.scheduled_at) == 1
    db.expire_all()
    assert db.get(ContentPiece, piece.id).status == "failed"
    attempt = db.scalar(select(PublishAttempt).where(PublishAttempt.piece_id == piece.id))
    assert not attempt.success and attempt.response == "failed: token expired"
    res = schedule(client, auth("creator"), piece.id, at(1))  # a failed post can be tried again
    assert res.status_code == 200 and res.json()["status"] == "scheduled"
