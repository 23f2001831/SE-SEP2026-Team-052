"""Insights from the database: output, review speed and what was published."""

import pytest

from app.models import ContentPiece, utcnow
from app.services import publishing


def overview(client, headers, **params):
    return client.get("/api/v1/insights/overview", params=params, headers=headers)


def test_overview_needs_auth(client, refs):
    """GET /insights/overview without a token is 401."""
    assert client.get("/api/v1/insights/overview").status_code == 401


def test_overview_defaults_to_7_days(client, auth):
    """The default range is 7d with 7 daily points; status and channel counts add up to posts; no reach figures."""
    body = overview(client, auth("manager")).json()
    assert body["range"] == "7d" and body["scope"] == "workspace"
    assert len(body["published_daily"]) == 7
    assert not {"sample", "impressions_daily", "top_posts"} & body.keys()
    assert not {"impressions", "clicks"} & body["kpis"].keys()
    assert sum(s["count"] for s in body["by_status"]) == body["kpis"]["posts"]
    assert sum(c["count"] for c in body["by_channel"]) == body["kpis"]["posts"]


def test_review_figures_come_from_the_audit_log(client, auth):
    """Over 30 days the seed's thirteen decisions include eleven approvals or sign-offs, and sign-off took a positive
    time."""
    kpis = overview(client, auth("manager"), range="30d").json()["kpis"]
    assert kpis["approval_rate"] == pytest.approx(11 / 13, abs=0.001)
    assert kpis["avg_hours_to_approval"] > 0
    assert 0 < kpis["first_pass_rate"] <= 1


def test_published_posts_come_from_publish_attempts(client, auth, refs):
    """The seed's three published posts are listed newest first, and the daily series adds up to the published count."""
    body = overview(client, auth("manager"), range="30d").json()
    ids = [p["piece_id"] for p in body["recently_published"]]
    assert sorted(ids) == sorted([refs.pieces[k] for k in ("stories_blog_published", "stories_linkedin_published",
                                                     "stories_bluesky_published")])
    times = [p["published_at"] for p in body["recently_published"]]
    assert times == sorted(times, reverse=True)
    assert sum(body["published_daily"]) == body["kpis"]["published"] == 3


def test_a_post_the_scheduler_publishes_shows_up(client, db, auth, refs):
    """Once the scheduler publishes the due Facebook post, Insights counts it today and lists it first."""
    post_id = refs.pieces["facebook_scheduled"]
    before = overview(client, auth("manager")).json()
    publishing.publish_due(db)  # the seeded Facebook post's time has not come yet: nothing changes
    assert overview(client, auth("manager")).json()["kpis"]["published"] == before["kpis"]["published"]
    piece = db.get(ContentPiece, post_id)
    piece.scheduled_at = utcnow()
    db.commit()
    assert publishing.publish_due(db) == 1
    after = overview(client, auth("manager")).json()
    assert after["kpis"]["published"] == before["kpis"]["published"] + 1
    assert after["published_daily"][-1] == before["published_daily"][-1] + 1
    assert after["recently_published"][0]["piece_id"] == post_id


def test_creators_see_their_own_campaigns(client, auth):
    """Maya's scope is her own campaign: four posts, none published."""
    body = overview(client, auth("maya"), range="30d").json()
    assert body["scope"] == "own" and body["kpis"]["posts"] == 4 and body["recently_published"] == []


def test_other_workspaces_see_only_their_own(client, auth):
    """Harbor Coffee has no posts, so every figure is zero."""
    body = overview(client, auth("lena"), range="30d").json()
    assert body["kpis"]["posts"] == 0 and body["kpis"]["published"] == 0 and body["recently_published"] == []


def test_bad_range_is_422(client, auth):
    """range=1y is 422."""
    assert overview(client, auth("creator"), range="1y").status_code == 422
