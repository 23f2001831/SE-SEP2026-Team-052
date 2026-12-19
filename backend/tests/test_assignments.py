"""Who is on a campaign: its main Creator and Approver, helping hands, and what everyone else can see.

In the demo world approver@demo.dev reviews all three Vibe Studio campaigns, Dev helps review Back-to-campus,
creator@demo.dev drafts Spring launch and Customer stories, and Maya drafts Back-to-campus.
"""

import pytest
from sqlalchemy import select

from app.models import Campaign, Notification

CAMPAIGNS = "/api/v1/campaigns"
POSTS = "/api/v1/review/posts"
BRIEF = {"title": "Summer sale", "brief": "Tell customers about the summer sale.", "channels": ["instagram"]}


def campaign(client, headers, campaign_id):
    return client.get(f"{CAMPAIGNS}/{campaign_id}", headers=headers)


def told(db, user_id) -> list[str]:
    return list(db.scalars(select(Notification.text).where(Notification.user_id == user_id)))


# ---------- creating with a main Creator and Approver ----------


def test_a_new_campaign_needs_an_approver(client, auth):
    """422 without approver_id: every new campaign has someone to review it."""
    assert client.post(CAMPAIGNS, json=BRIEF, headers=auth("manager")).status_code == 422


@pytest.mark.parametrize("who", ["creator", "maya", "lena"])
def test_the_approver_must_be_an_approver_or_manager_here(client, auth, refs, who):
    """422 for a Creator, or for a Manager of another workspace."""
    res = client.post(CAMPAIGNS, json={**BRIEF, "approver_id": refs.users[who]}, headers=auth("manager"))
    assert res.status_code == 422


def test_the_new_approver_is_told(client, db, auth, refs):
    """201 with the Approver named on the campaign; they get a notification, and so does the Creator."""
    res = client.post(CAMPAIGNS, json={**BRIEF, "approver_id": refs.users["dev"], "creator_id": refs.users["maya"]},
                      headers=auth("manager"))
    assert res.status_code == 201 and res.json()["approver_email"] == "dev@demo.dev"
    assert told(db, refs.users["dev"])[-1] == "manager@demo.dev made you an Approver on the campaign Summer sale"
    assert told(db, refs.users["maya"])[-1] == "manager@demo.dev assigned you the campaign Summer sale"


# ---------- seeing and opening ----------


@pytest.mark.parametrize("who, assigned", [
    ("creator", {"Spring launch": True, "Customer stories": True, "Back-to-campus": False}),
    ("maya", {"Spring launch": False, "Customer stories": False, "Back-to-campus": True}),
    ("dev", {"Spring launch": False, "Customer stories": False, "Back-to-campus": True}),
    ("approver", {"Spring launch": True, "Customer stories": True, "Back-to-campus": True}),
    ("manager", {"Spring launch": True, "Customer stories": True, "Back-to-campus": True}),
])
def test_everyone_sees_every_campaign_and_whether_they_are_on_it(client, auth, who, assigned):
    """The list has all three Vibe Studio campaigns for everyone; `assigned` marks the ones they can open."""
    listed = client.get(CAMPAIGNS, headers=auth(who)).json()
    assert {c["title"]: c["assigned"] for c in listed} == assigned


@pytest.mark.parametrize("who, key", [("creator", "campus"), ("maya", "spring"), ("dev", "spring")])
def test_people_not_on_a_campaign_cannot_open_it(client, auth, refs, who, key):
    """403, with a message saying to ask a Manager."""
    res = campaign(client, auth(who), refs.campaigns[key])
    assert res.status_code == 403 and "ask a Manager" in res.json()["detail"]


def test_a_helping_approver_opens_the_campaign(client, auth, refs):
    """Dev helps review Back-to-campus: 200, but he can't edit its posts."""
    res = campaign(client, auth("dev"), refs.campaigns["campus"])
    assert res.status_code == 200 and res.json()["can_edit"] is False


# ---------- reviewing ----------


def test_the_review_board_lists_only_assigned_campaigns(client, auth):
    """Dev's board holds only Back-to-campus posts; the main Approver's board has Spring launch too."""
    assert {p["campaign_title"] for p in client.get(POSTS, headers=auth("dev")).json()} == {"Back-to-campus"}
    assert "Spring launch" in {p["campaign_title"] for p in client.get(POSTS, headers=auth("approver")).json()}


def test_an_approver_not_on_the_campaign_cannot_decide(client, auth, refs):
    """403 when Dev tries to approve the Spring launch LinkedIn post."""
    res = client.post(f"{POSTS}/{refs.pieces['linkedin_review']}/decision",
                      json={"action": "approve", "reason": "Looks good."}, headers=auth("dev"))
    assert res.status_code == 403


def test_a_campaign_without_an_approver_goes_to_the_managers(client, db, auth, refs):
    """An older campaign with no Approver: a post sent for review tells the Managers, not the Approvers."""
    db.get(Campaign, refs.campaigns["spring"]).approver_id = None
    db.commit()
    res = client.post(f"/api/v1/pieces/{refs.pieces['blog_draft']}/submit", headers=auth("creator"))
    assert res.status_code == 200
    link = f"/review?post={refs.pieces['blog_draft']}"
    assert set(db.scalars(select(Notification.user_id).where(Notification.link == link))) == {refs.users["manager"]}


# ---------- helping hands ----------


def test_a_manager_adds_helping_hands(client, db, auth, refs):
    """creator@demo.dev joins Back-to-campus as a helping Creator: listed, told, and now able to edit it."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    res = client.patch(url, json={"helper_creator_ids": [refs.users["creator"]],
                                  "helper_approver_ids": [refs.users["dev"]]}, headers=auth("manager"))
    assert res.status_code == 200
    assert sorted((h["email"], h["role"]) for h in res.json()["helpers"]) == [
        ("creator@demo.dev", "creator"), ("dev@demo.dev", "approver")]
    assert told(db, refs.users["creator"])[-1] == "manager@demo.dev assigned you the campaign Back-to-campus"
    assert campaign(client, auth("creator"), refs.campaigns["campus"]).json()["can_edit"] is True


def test_removing_a_helper_closes_the_campaign_to_them(client, auth, refs):
    """An empty helper_approver_ids list takes Dev off Back-to-campus: he gets 403 after."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    client.patch(url, json={"helper_approver_ids": []}, headers=auth("manager"))
    assert campaign(client, auth("dev"), refs.campaigns["campus"]).status_code == 403


def test_saving_the_same_helpers_again_keeps_them(client, auth, refs):
    """Sending Dev again (twice in the list) leaves exactly one helper entry for him."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    res = client.patch(url, json={"helper_approver_ids": [refs.users["dev"], refs.users["dev"]]},
                       headers=auth("manager"))
    assert [h["email"] for h in res.json()["helpers"]] == ["dev@demo.dev"]


def test_the_main_approver_is_not_also_a_helper(client, auth, refs):
    """Making Dev the main Approver of Back-to-campus takes him off its helpers."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    res = client.patch(url, json={"approver_id": refs.users["dev"]}, headers=auth("manager")).json()
    assert res["approver_email"] == "dev@demo.dev" and res["helpers"] == []


@pytest.mark.parametrize("field, who", [("helper_creator_ids", "dev"), ("helper_approver_ids", "maya"),
                                        ("helper_creator_ids", "omar")])
def test_helpers_must_hold_that_role_here(client, auth, refs, field, who):
    """422 for an Approver as a helping Creator, a Creator as a helping Approver, or someone from Harbor."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    assert client.patch(url, json={field: [refs.users[who]]}, headers=auth("manager")).status_code == 422


def test_only_managers_assign_people(client, auth, refs):
    """403 when the main Creator tries to add a helper to their own campaign."""
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}"
    res = client.patch(url, json={"helper_creator_ids": [refs.users["maya"]]}, headers=auth("creator"))
    assert res.status_code == 403


# ---------- the calendar ----------


def test_the_calendar_shows_everyones_posts_and_marks_the_ones_you_are_on(client, auth):
    """Dev sees Spring launch's scheduled posts, marked as not his; the main Approver sees them as his."""
    for who, assigned in (("dev", False), ("approver", True)):
        posts = client.get("/api/v1/calendar/upcoming", headers=auth(who)).json()
        spring = [p for p in posts if p["campaign_title"] == "Spring launch"]
        assert spring and all(p["assigned"] is assigned for p in spring)
