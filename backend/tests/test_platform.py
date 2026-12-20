"""The platform console: counts, accounts, workspaces, the audit log and health, for the platform admin only (US11)."""

import pytest
from sqlalchemy import select

from app.models import AuditLog, Workspace

P = "/api/v1/platform"


def get(client, headers, path):
    return client.get(f"{P}{path}", headers=headers)


@pytest.mark.parametrize("path", ["/overview", "/users", "/workspaces", "/audit", "/health"])
def test_only_the_platform_admin(client, auth, path):
    """A Manager is 403 on every console page; without a token it's 401."""
    assert get(client, auth("manager"), path).status_code == 403
    assert client.get(f"{P}{path}").status_code == 401
    assert get(client, auth("platform"), path).status_code == 200


def test_overview_counts_the_whole_platform(client, auth):
    """Two active workspaces and one suspended, eight accounts, fourteen posts by channel, and the seeded model calls."""
    body = get(client, auth("platform"), "/overview").json()
    assert body["workspaces"] == {"active": 2, "suspended": 1}
    assert body["users"] == {"total": 8, "suspended": 0}
    assert sum(c["count"] for c in body["content_by_channel"]) == 14
    assert body["llm"]["calls_30d"] == 7 and body["publish_success_rate"] == 1.0
    assert 0 < body["first_pass_approval_rate"] < 1 and 0 < body["brand_flag_rate"] < 1
    assert body["sample"] is False


def test_users_list_everyone_with_their_workspace(client, auth):
    """Every account is listed, with its workspace's name (none for the platform admin)."""
    users = {u["email"]: u for u in get(client, auth("platform"), "/users").json()}
    assert len(users) == 8
    assert users["lena@harbor.dev"]["workspace_name"] == "Harbor Coffee"
    assert users["platform@demo.dev"]["workspace_name"] is None and users["platform@demo.dev"]["role"] == "platform_admin"


@pytest.mark.api("POST /api/v1/platform/users/{user_id}/status")
def test_suspend_and_reactivate_an_account(client, db, auth, refs):
    """Suspending Omar stops his token working (403) and is audited; reactivating restores access."""
    omar = refs.users["omar"]
    res = client.post(f"{P}/users/{omar}/status", json={"status": "suspended"}, headers=auth("platform"))
    assert res.status_code == 200 and res.json()["status"] == "suspended"
    assert client.get("/api/v1/campaigns", headers=auth("omar")).status_code == 403
    assert db.scalar(select(AuditLog).where(AuditLog.verb == "suspended user", AuditLog.target == "omar@harbor.dev"))
    client.post(f"{P}/users/{omar}/status", json={"status": "active"}, headers=auth("platform"))
    assert client.get("/api/v1/campaigns", headers=auth("omar")).status_code == 200


def test_cannot_suspend_yourself_or_a_missing_user(client, auth, refs):
    """Suspending your own account is 409; an unknown user is 404."""
    h = auth("platform")
    assert client.post(f"{P}/users/{refs.users['platform']}/status", json={"status": "suspended"},
                       headers=h).status_code == 409
    assert client.post(f"{P}/users/999999/status", json={"status": "suspended"}, headers=h).status_code == 404


def test_workspaces_and_quota(client, db, auth, refs):
    """Workspaces list their members and campaigns; raising Harbor's quota is saved and audited."""
    rows = {w["name"]: w for w in get(client, auth("platform"), "/workspaces").json()}
    assert rows["Vibe Studio"]["members"] == 5 and rows["Vibe Studio"]["campaigns"] == 3
    harbor = refs.workspaces["harbor"]
    res = client.patch(f"{P}/workspaces/{harbor}", json={"generation_quota": 400}, headers=auth("platform"))
    assert res.status_code == 200 and res.json()["generation_quota"] == 400
    db.expire_all()  # read the database, not this session's cached row
    assert db.get(Workspace, harbor).generation_quota == 400
    assert db.scalar(select(AuditLog).where(AuditLog.verb == "set generation quota"))
    assert client.patch(f"{P}/workspaces/{harbor}", json={"generation_quota": -1},
                        headers=auth("platform")).status_code == 422


def test_workspace_generation_quota_rejects_boolean(client, auth, refs):
    """JSON booleans must not be accepted as integer generation quotas."""
    headers = auth("platform")
    workspace_id = refs.workspaces["vibe"]
    url = f"{P}/workspaces/{workspace_id}"

    before = client.get(f"{P}/workspaces", headers=headers)
    assert before.status_code == 200
    quota_before = next(
        item["generation_quota"] for item in before.json()
        if item["id"] == workspace_id
    )

    response = client.patch(
        url, json={"generation_quota": False}, headers=headers
    )
    assert response.status_code == 422

    after = client.get(f"{P}/workspaces", headers=headers)
    quota_after = next(
        item["generation_quota"] for item in after.json()
        if item["id"] == workspace_id
    )
    assert quota_after == quota_before


def test_workspace_generation_quota_accepts_integral_float_and_rejects_fraction(
    client, auth, refs
):
    """Integral JSON numbers are accepted; fractional quotas are not."""
    headers = auth("platform")
    workspace_id = refs.workspaces["vibe"]
    url = f"{P}/workspaces/{workspace_id}"

    accepted = client.patch(
        url, json={"generation_quota": 11035.0}, headers=headers
    )
    assert accepted.status_code == 200
    assert accepted.json()["generation_quota"] == 11035

    rejected = client.patch(
        url, json={"generation_quota": 11035.5}, headers=headers
    )
    assert rejected.status_code == 422

    current = client.get(f"{P}/workspaces", headers=headers)
    assert current.status_code == 200
    saved = next(
        item["generation_quota"] for item in current.json()
        if item["id"] == workspace_id
    )
    assert saved == 11035


def test_suspended_workspace_locks_its_members_out(client, auth, refs):
    """Suspending Harbor Coffee makes its content 403 for Lena; reactivating restores it."""
    harbor = refs.workspaces["harbor"]
    client.patch(f"{P}/workspaces/{harbor}", json={"status": "suspended"}, headers=auth("platform"))
    assert client.get("/api/v1/campaigns", headers=auth("lena")).status_code == 403
    client.patch(f"{P}/workspaces/{harbor}", json={"status": "active"}, headers=auth("platform"))
    assert client.get("/api/v1/campaigns", headers=auth("lena")).status_code == 200


def test_audit_shows_no_campaign_content(client, auth):
    """Audit rows name posts by channel and number (like "linkedin post #2"), never by their text."""
    rows = get(client, auth("platform"), "/audit").json()
    assert 0 < len(rows) <= 40
    post_rows = [r for r in rows if " post #" in r["subject"]]
    assert post_rows and all(r["subject"].split(" post #")[1].isdigit() for r in post_rows)
    assert not any("spring" in r["subject"].lower() or "launch" in r["subject"].lower() for r in rows)


def test_health_reports_providers_scheduler_and_publisher(client, auth):
    """The offline model is listed; the publisher shows the three seeded attempts; the next post is in the future."""
    body = get(client, auth("platform"), "/health").json()
    assert "fake" in [p["name"] for p in body["providers"]]
    assert body["publisher"]["attempts_30d"] == 3 and body["publisher"]["success_rate"] == 1.0
    assert body["scheduler"]["next_post"] is not None and body["scheduler"]["due_now"] == 0
