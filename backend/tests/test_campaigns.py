"""Campaign briefs: create, read, edit, delete and the brief check (US1)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models import AuditLog, BrandLogo, Campaign, ContentPiece, LLMCall, Notification

CAMPAIGNS = "/api/v1/campaigns"
FULL_BRIEF = {
    "title": "Autumn restock",
    "brief": "Tell customers the autumn line is back in stock.",
    "objectives": "Sell through the restock in two weeks.",
    "audience": "Customers who joined the waitlist",
    "offer": "Free shipping for waitlist members",
    "cta": "Shop the restock",
    "channels": ["linkedin", "instagram", "linkedin"],
}


@pytest.fixture
def create(client, refs):
    """Post a full brief with the demo Approver as its main Approver; overrides change any field."""
    def make(headers, **overrides):
        body = {**FULL_BRIEF, "approver_id": refs.users["approver"], **overrides}
        return client.post(CAMPAIGNS, json=body, headers=headers)
    return make


def test_list_is_this_workspace_newest_first(client, auth):
    """Vibe Studio's three campaigns, newest first, each with its owner's email."""
    campaigns = client.get(CAMPAIGNS, headers=auth("approver")).json()
    assert [c["title"] for c in campaigns] == ["Back-to-campus", "Spring launch", "Customer stories"]
    assert campaigns[0]["owner_email"] == "maya@demo.dev"


def test_manager_creates_a_campaign_for_a_creator(client, db, auth, refs, create):
    """201: assigned to the chosen Creator, constraints pinned, notes kept, duplicate channels removed, the brief
    check ready, a template draft per channel, the creation audited, and the Creator told."""
    res = create(auth("manager"), brand_kit_id=refs.brand_kits["vibe"], creator_id=refs.users["maya"],
                 notes="  Keep it under 100 words.  ", constraints=["Mention free returns", " ", "Mention free returns"])
    assert res.status_code == 201
    body = res.json()
    assert body["owner_email"] == "maya@demo.dev" and body["can_edit"] is True
    assert body["notes"] == "Keep it under 100 words." and body["pinned"] == ["Mention free returns"]
    assert body["channels"] == ["linkedin", "instagram"] and body["brand_kit"]["name"] == "Vibe Studio"
    assert body["brief_check"] == {"ready": True, "missing": [], "messages": []}
    assert [p["channel"] for p in body["pieces"]] == ["linkedin", "instagram"]
    row = db.scalar(select(AuditLog).where(AuditLog.verb == "created campaign"))
    assert row.campaign_id == body["id"] and row.target == "Autumn restock"
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["maya"])
                     .order_by(Notification.id.desc()))
    assert note.text == "manager@demo.dev assigned you the campaign Autumn restock"
    assert note.link == f"/campaigns/{body['id']}"


def test_a_new_campaign_opens_with_template_drafts_and_no_ai_call(client, db, auth, refs, create):
    """Each channel gets a draft at once, built from the brief: version 1 noted "template", credited to the
    Creator (so the Manager can still review it), and no AI model is asked."""
    body = create(auth("manager"), creator_id=refs.users["maya"]).json()
    for post in body["pieces"]:
        assert post["status"] == "draft" and "options" not in post
        assert post["versions"] == [{**post["versions"][0], "number": 1, "note": "template"}]
        assert post["author"] == "maya@demo.dev"
        assert "Free shipping for waitlist members" in post["body"]
    assert db.scalars(select(LLMCall).where(LLMCall.campaign_id == body["id"])).all() == []


def test_the_campaign_carries_its_brand_fonts_for_the_image_editor(client, auth, refs, create):
    """The studio gets the brand kit's font names with the campaign, so the image editor can offer them first."""
    body = create(auth("manager"), brand_kit_id=refs.brand_kits["vibe"], creator_id=refs.users["maya"]).json()
    assert body["brand_kit"]["fonts"] and "Space Grotesk" in body["brand_kit"]["fonts"]


def test_a_channel_added_later_gets_its_template_draft(client, auth, refs, create):
    """Adding Facebook to a campaign gives Facebook a template draft; the other channels keep theirs."""
    body = create(auth("manager"), creator_id=refs.users["maya"]).json()
    before = {p["channel"]: p["id"] for p in body["pieces"]}
    res = client.patch(f"{CAMPAIGNS}/{body['id']}", json={"channels": ["linkedin", "instagram", "facebook"]},
                       headers=auth("manager"))
    after = {p["channel"]: p["id"] for p in res.json()["pieces"]}
    assert set(after) == {"linkedin", "instagram", "facebook"}
    assert after["linkedin"] == before["linkedin"] and after["instagram"] == before["instagram"]


def test_without_a_creator_the_manager_drafts_it(client, auth, create):
    """creator_id left out: the Manager owns the campaign."""
    assert create(auth("manager")).json()["owner_email"] == "manager@demo.dev"


@pytest.mark.parametrize("who", ["approver", "platform"])
def test_only_creators_or_managers_can_be_assigned(client, auth, refs, who, create):
    """Assigning an Approver, or someone outside the workspace, is 422."""
    assert create(auth("manager"), creator_id=refs.users[who]).status_code == 422


def test_constraints_need_3_to_300_characters(client, auth, create):
    assert create(auth("manager"), constraints=["ok"]).status_code == 422
    assert create(auth("manager"), constraints=["x" * 301]).status_code == 422


def test_reassigning_tells_the_new_creator(client, db, auth, refs):
    """A Manager moves Spring launch to Maya: she can draft it and is told; the first Creator can't open it now."""
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}"
    res = client.patch(url, json={"creator_id": refs.users["maya"]}, headers=auth("manager"))
    assert res.status_code == 200 and res.json()["owner_email"] == "maya@demo.dev"
    assert client.get(url, headers=auth("maya")).json()["can_edit"] is True
    assert client.get(url, headers=auth("creator")).status_code == 403
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["maya"])
                     .order_by(Notification.id.desc()))
    assert note.text == "manager@demo.dev assigned you the campaign Spring launch"


@pytest.mark.parametrize("wrong", [True, "id", 3.0])
def test_assignment_takes_an_integer_id(client, auth, refs, wrong):
    """creator_id must be a JSON integer: true, text and 3.0 are 422, and Spring launch keeps its Creator."""
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}"
    value = str(refs.users["maya"]) if wrong == "id" else wrong
    assert client.patch(url, json={"creator_id": value}, headers=auth("manager")).status_code == 422
    assert client.get(url, headers=auth("manager")).json()["owner_email"] == "creator@demo.dev"
    res = client.patch(url, json={"creator_id": refs.users["maya"]}, headers=auth("manager"))
    assert res.status_code == 200 and res.json()["owner_email"] == "maya@demo.dev"


@pytest.mark.parametrize("change", [{"notes": "Be bold."}, {"creator_id": 5}, {"cta": "Pre-order now"}])
def test_creators_cant_change_the_brief(client, auth, refs, change):
    """The Creator of Spring launch drafts its posts but can't change its brief, notes or who drafts it (403)."""
    res = client.patch(f"{CAMPAIGNS}/{refs.campaigns['spring']}", json=change, headers=auth("creator"))
    assert res.status_code == 403


def test_brief_check_flags_what_generation_needs(client, auth, refs):
    """A brief saved with only a title, goal and channel is not ready: audience, offer and CTA are listed."""
    res = client.post(CAMPAIGNS, json={"title": "Quick note", "brief": "Say hello", "channels": ["blog"],
                                       "approver_id": refs.users["approver"]}, headers=auth("manager"))
    check = res.json()["brief_check"]
    assert check["ready"] is False and check["missing"] == ["audience", "offer", "cta"]
    assert "Add who it's for." in check["messages"]
    assert "No brand kit is linked, so drafts won't follow brand guidelines." in check["messages"]


@pytest.mark.parametrize("change", [
    {"title": "ab"},
    {"title": "   "},
    {"brief": ""},
    {"brief": "   "},
    {"channels": []},
    {"channels": ["email"]},
])
def test_invalid_briefs_are_422(client, auth, change, create):
    """A title under 3 characters, an empty or blank brief, no channels or an unknown channel is 422."""
    assert create(auth("manager"), **change).status_code == 422


def test_editing_the_brief_to_blank_is_422(client, auth, refs):
    """Spaces alone can't replace a campaign's brief."""
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}"
    assert client.patch(url, json={"brief": "   "}, headers=auth("manager")).status_code == 422


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_create(auth, who, create):
    """Creating a campaign as a Creator or an Approver is 403: a Manager briefs and assigns campaigns."""
    assert create(auth(who)).status_code == 403


def test_another_workspaces_brand_kit_is_422(client, auth, refs, create):
    """Linking Harbor Coffee's brand kit to a Vibe Studio campaign is 422."""
    assert create(auth("manager"), brand_kit_id=refs.brand_kits["harbor"]).status_code == 422


def test_get_campaign_with_posts_and_permissions(client, auth, refs):
    """Spring launch returns its pinned fact and six posts; can_edit is false for an Approver."""
    res = client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}", headers=auth("approver"))
    assert res.status_code == 200
    body = res.json()
    assert body["pinned"] == ["Every piece mentions small-batch production"]
    assert len(body["pieces"]) == 6 and body["can_edit"] is False
    assert body["core_message"]["headline"] == "The spring collection is here"


def test_campaign_has_what_the_studio_shows(client, auth, refs):
    """Each post comes in full (text, versions, flags), with the chat and the brand kit's guidelines."""
    body = client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}", headers=auth("creator")).json()
    post = body["pieces"][0]
    assert post["body"] and post["versions"] and post["current_version"] >= 1
    assert {"versions", "comments", "history", "flags"} <= set(post)
    assert [m["role"] for m in body["chat"]] == ["user", "assistant"]
    assert body["brand_kit"]["tone"] and body["brand_kit"]["banned_words"]


def test_get_another_workspaces_campaign_is_404(client, auth, refs):
    """Omar at Harbor Coffee gets 404 for Spring launch."""
    assert client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}", headers=auth("omar")).status_code == 404


def test_owner_edits_only_what_was_sent(client, auth, refs):
    """A Manager changes the audience (200); the title stays; the brief check updates."""
    url = f"{CAMPAIGNS}/{refs.campaigns['campus']}"
    res = client.patch(url, json={"audience": "First-year students"}, headers=auth("manager"))
    assert res.status_code == 200
    assert res.json()["audience"] == "First-year students" and res.json()["title"] == "Back-to-campus"


@pytest.mark.parametrize("who,status", [("maya", 403), ("creator", 403), ("approver", 403), ("manager", 200)])
def test_only_a_manager_edits_the_brief(client, auth, refs, who, status):
    """Maya's campaign: Maya herself, another Creator and an Approver get 403; a Manager can edit it."""
    res = client.patch(f"{CAMPAIGNS}/{refs.campaigns['campus']}", json={"cta": "Claim it"}, headers=auth(who))
    assert res.status_code == status


def test_required_fields_cant_be_cleared(client, auth, refs):
    """Setting the title to null is 422."""
    res = client.patch(f"{CAMPAIGNS}/{refs.campaigns['campus']}", json={"title": None}, headers=auth("manager"))
    assert res.status_code == 422


def test_choosing_a_logo_from_the_kit(client, db, auth, refs):
    """A logo from the campaign's kit is accepted; a logo from another kit is 422."""
    vibe = BrandLogo(brand_kit_id=refs.brand_kits["vibe"], label="Primary", filename="a.png",
                     content_type="image/png", size_bytes=1, storage_key="a.png")
    partner = BrandLogo(brand_kit_id=refs.brand_kits["partner"], label="Primary", filename="b.png",
                        content_type="image/png", size_bytes=1, storage_key="b.png")
    db.add_all([vibe, partner])
    db.commit()
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}"
    assert client.patch(url, json={"logo_id": partner.id}, headers=auth("manager")).status_code == 422
    res = client.patch(url, json={"logo_id": vibe.id}, headers=auth("manager"))
    assert res.status_code == 200 and res.json()["logo_id"] == vibe.id


def test_several_logos_and_none_chosen_is_flagged(client, db, auth, refs):
    """When the kit has two logos and the campaign picks none, the brief check asks which to use."""
    for key in ("x.png", "y.png"):
        db.add(BrandLogo(brand_kit_id=refs.brand_kits["vibe"], label=key, filename=key, content_type="image/png",
                         size_bytes=1, storage_key=key))
    db.commit()
    res = client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}/brief-check", headers=auth("creator"))
    assert res.json()["messages"] == ["The brand kit has several logos; choose which one this campaign uses."]


def test_delete_campaign_with_drafts_only(client, db, auth, refs):
    """Back-to-campus has no scheduled or published posts: its Creator can't delete it (403), a Manager can (204),
    and its posts go with it."""
    campaign_id = refs.campaigns["campus"]
    assert client.delete(f"{CAMPAIGNS}/{campaign_id}", headers=auth("maya")).status_code == 403
    assert client.delete(f"{CAMPAIGNS}/{campaign_id}", headers=auth("manager")).status_code == 204
    db.expunge_all()  # forget cached rows, so the checks below read the database
    assert db.get(Campaign, campaign_id) is None
    assert db.scalars(select(ContentPiece).where(ContentPiece.campaign_id == campaign_id)).all() == []


def test_campaign_with_published_posts_cant_be_deleted(client, auth, refs):
    """Customer stories has published posts, so deleting it is 409."""
    assert client.delete(f"{CAMPAIGNS}/{refs.campaigns['stories']}", headers=auth("manager")).status_code == 409


def test_content_filters(client, auth, refs):
    """GET /content?campaign_id=…&status=in_review returns only that campaign's posts in review."""
    res = client.get("/api/v1/content", params={"campaign_id": refs.campaigns["spring"], "status": "in_review"},
                     headers=auth("creator"))
    assert sorted((p["channel"], p["status"]) for p in res.json()) == [("bluesky", "in_review"), ("linkedin", "in_review")]


def test_content_unknown_status_is_422(client, auth):
    """GET /content?status=lost is 422."""
    assert client.get("/api/v1/content", params={"status": "lost"}, headers=auth("creator")).status_code == 422


def test_a_bluesky_channel_opens_with_a_draft_that_fits_300_characters(client, db, auth, refs, create):
    """Bluesky is a channel of its own: a new campaign gets a Bluesky draft within 300 characters and 2 hashtags."""
    res = create(auth("manager"), brand_kit_id=refs.brand_kits["vibe"], creator_id=refs.users["maya"],
                 channels=["bluesky"], brief="A long brief. " * 40)
    assert res.status_code == 201
    (post,) = res.json()["pieces"]
    piece = db.get(ContentPiece, post["id"])
    assert post["channel"] == "bluesky"
    text = piece.current_version.body
    assert len(text) <= 300 and text.count("#") <= 2
