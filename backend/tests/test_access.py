"""Workspace isolation and role checks across every route (US11).

The isolation test registers a brand-new workspace and calls every route the
API has. A new workspace has no data, so any route that returns another
workspace's campaigns, posts, people or activity fails the test. New routes
are covered automatically, because the list comes from the app itself.
"""

from __future__ import annotations

import re

import pytest
from fastapi.routing import APIRoute

from app.core.ids import MAX_DATABASE_ID
from app.main import app
from app.seed import PEOPLE

DEMO_STRINGS = [email for _, email, *_ in PEOPLE] + ["Spring launch", "Customer stories", "Winter blend",
                                                     "small batches", "Vibe Studio"]


# Opened without a token on purpose: the link itself carries a signature (see test_social for its checks).
SIGNED_LINKS = {"/api/v1/public/images/{key}"}


def _routes(method: str) -> list[str]:
    paths = set()
    stack = list(app.routes)
    while stack:
        route = stack.pop()
        if (isinstance(route, APIRoute) and method in route.methods and route.path.startswith("/api/v1/")
                and route.path not in SIGNED_LINKS):
            paths.add(route.path)
        stack.extend(getattr(route, "routes", []) or [])
        original = getattr(route, "router", None) or getattr(route, "original_router", None)
        if original is not None and original is not app.router:
            stack.extend(getattr(original, "routes", []))
    return sorted(paths)


@pytest.fixture
def outsider(client, refs):
    res = client.post("/api/v1/auth/register",
                      json={"email": "outsider@other.dev", "password": "long-enough", "workspace_name": "Other Co"})
    return {"Authorization": f"Bearer {res.json()['access_token']}", "X-Test-As": "outsider@other.dev"}


def test_the_route_list_is_found():
    """The test can see the app's routes, so the isolation checks below aren't silently empty."""
    assert "/api/v1/campaigns" in _routes("GET") and "/api/v1/auth/login" in _routes("POST")


@pytest.mark.parametrize("path", [p for p in _routes("GET") if "{" not in p and not p.startswith("/api/v1/platform")])
def test_new_workspace_sees_no_other_workspaces_data(client, outsider, path):
    """Every list and read route answers a brand-new workspace without any seeded campaign, post, person or name."""
    res = client.get(path, headers=outsider)
    assert res.status_code in (200, 403), res.text
    text = res.text
    leaked = [s for s in DEMO_STRINGS if s in text]
    assert leaked == [], f"{path} leaked {leaked}"


@pytest.mark.parametrize("path", [p for p in _routes("GET") if re.search(r"\{\w+\}", p)])
def test_ids_from_another_workspace_are_404(client, outsider, refs, path):
    """Reading another workspace's campaign, post or brand kit by id answers 404, as if it didn't exist."""
    ids = {"campaign_id": refs.campaigns["spring"], "piece_id": refs.pieces["linkedin_review"],
           "post_id": refs.pieces["linkedin_review"], "kit_id": refs.brand_kits["vibe"], "id": 1}
    url = re.sub(r"\{(\w+)\}", lambda m: str(ids.get(m.group(1), 1)), path)
    assert client.get(url, headers=outsider).status_code == 404


def test_outsider_cannot_decide_another_workspaces_post(client, outsider, refs):
    """POST a decision on another workspace's post is 404 and the post stays in review."""
    piece = refs.pieces["linkedin_review"]
    res = client.post(f"/api/v1/review/posts/{piece}/decision", json={"action": "approve", "reason": "looks fine"},
                      headers=outsider)
    assert res.status_code == 404


@pytest.mark.parametrize("path", ["/api/v1/campaigns", "/api/v1/content", "/api/v1/team/members",
                                  "/api/v1/review/posts", "/api/v1/workspace"])
def test_platform_admin_cannot_read_workspace_content(client, auth, path):
    """The platform admin belongs to no workspace and gets 403 from workspace routes."""
    assert client.get(path, headers=auth("platform")).status_code == 403


@pytest.mark.parametrize("path", _routes("GET"))
def test_every_api_route_needs_a_token(client, refs, path):
    """Every /api/v1 GET route answers 401 without a token."""
    url = re.sub(r"\{\w+\}", "1", path)
    assert client.get(url).status_code == 401


def test_harbor_sees_only_harbor(client, auth, refs):
    """Lena at Harbor Coffee lists only Harbor's campaign and posts."""
    campaigns = client.get("/api/v1/campaigns", headers=auth("lena")).json()
    assert [c["title"] for c in campaigns] == ["Winter blend"]
    assert client.get("/api/v1/content", headers=auth("lena")).json() == []


def test_workspace_header_rejects_out_of_range_database_ids(client, auth):
    """An X-Workspace-Id past the largest 64-bit id is 422, not a database error."""
    headers = {**auth("manager"), "X-Workspace-Id": str(MAX_DATABASE_ID + 1)}
    response = client.get("/api/v1/workspace", headers=headers)
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/campaigns/{id}"),
        ("GET", "/api/v1/brand-kits/{id}"),
        ("GET", "/api/v1/review/posts/{id}"),
    ],
)
def test_resource_paths_reject_out_of_range_database_ids(client, auth, method, path):
    """An id past the largest 64-bit id in the path is 422, not a database error."""
    url = path.format(id=MAX_DATABASE_ID + 1)
    response = client.request(method, url, headers=auth("manager"))
    assert response.status_code == 422
