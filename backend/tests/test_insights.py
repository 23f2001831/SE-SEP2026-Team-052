"""Insights from the database: output, review speed and estimated reach."""

import pytest


def overview(client, headers, **params):
    return client.get("/api/v1/insights/overview", params=params, headers=headers)


def test_overview_needs_auth(client, refs):
    """GET /insights/overview without a token is 401."""
    assert client.get("/api/v1/insights/overview").status_code == 401


def test_overview_defaults_to_7_days(client, auth):
    """The default range is 7d with 7 daily points; reach is marked as estimated; status counts add up to posts."""
    body = overview(client, auth("manager")).json()
    assert body["range"] == "7d" and body["sample"] is True and body["scope"] == "workspace"
    assert len(body["impressions_daily"]) == 7
    assert sum(s["count"] for s in body["by_status"]) == body["kpis"]["posts"]
    assert sum(c["count"] for c in body["by_channel"]) == body["kpis"]["posts"]


def test_review_figures_come_from_the_audit_log(client, auth):
    """Over 30 days the seed's eleven decisions include nine approvals or sign-offs, and sign-off took a positive
    time."""
    kpis = overview(client, auth("manager"), range="30d").json()["kpis"]
    assert kpis["approval_rate"] == pytest.approx(9 / 11, abs=0.001)
    assert kpis["avg_hours_to_approval"] > 0
    assert 0 < kpis["first_pass_rate"] <= 1


def test_published_posts_drive_reach(client, auth):
    """Both published posts are top posts, and the daily series adds up to the impressions."""
    body = overview(client, auth("manager"), range="30d").json()
    assert len(body["top_posts"]) == 2 and all(p["status"] == "published" for p in body["top_posts"])
    assert sum(body["impressions_daily"]) == pytest.approx(body["kpis"]["impressions"], abs=30)


def test_creators_see_their_own_campaigns(client, auth):
    """Maya's scope is her own campaign: three posts, none published."""
    body = overview(client, auth("maya"), range="30d").json()
    assert body["scope"] == "own" and body["kpis"]["posts"] == 3 and body["top_posts"] == []


def test_other_workspaces_see_only_their_own(client, auth):
    """Harbor Coffee has no posts, so every figure is zero."""
    body = overview(client, auth("lena"), range="30d").json()
    assert body["kpis"]["posts"] == 0 and body["kpis"]["impressions"] == 0 and body["top_posts"] == []


def test_bad_range_is_422(client, auth):
    """range=1y is 422."""
    assert overview(client, auth("creator"), range="1y").status_code == 422
