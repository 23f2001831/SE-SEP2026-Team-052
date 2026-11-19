"""Insights on sample data. Real numbers come from stored records in M4."""

import pytest


def test_overview_needs_auth(client, refs):
    """GET /insights/overview without a token is 401."""
    assert client.get("/api/v1/insights/overview").status_code == 401


def test_overview_defaults_to_7_days(client, auth):
    """The default range is 7d, marked as sample data, with 7 daily points and counts that add up."""
    body = client.get("/api/v1/insights/overview", headers=auth("creator")).json()
    assert body["range"] == "7d" and body["sample"] is True and body["scope"] == "own"
    assert len(body["impressions_daily"]) == 7
    assert {"posts", "approval_rate", "avg_hours_to_approval", "impressions", "clicks"} <= body["kpis"].keys()
    assert sum(s["count"] for s in body["by_status"]) == body["kpis"]["posts"]


def test_managers_see_the_workspace(client, auth):
    """A Manager's scope is the whole workspace."""
    assert client.get("/api/v1/insights/overview", headers=auth("manager")).json()["scope"] == "workspace"


def test_bad_range_is_422(client, auth):
    """range=1y is 422."""
    assert client.get("/api/v1/insights/overview?range=1y", headers=auth("creator")).status_code == 422


@pytest.mark.parametrize("range_,days", [("7d", 7), ("30d", 30)])
def test_daily_series_matches_range_and_total(client, auth, range_, days):
    """The daily series has one point per day and sums to the impressions total."""
    body = client.get("/api/v1/insights/overview", params={"range": range_}, headers=auth("creator")).json()
    assert len(body["impressions_daily"]) == days
    assert sum(body["impressions_daily"]) == body["kpis"]["impressions"]
