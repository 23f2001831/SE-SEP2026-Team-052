"""Generating posts and changing them in the studio (US2, US4 to US8)."""

from __future__ import annotations

import json

import httpx2
import pytest
from sqlalchemy import select

from app.main import app
from app.models import ContentPiece, LLMCall, Notification, ReviewComment, Workspace
from app.services.generation import fit, parse_json
from app.services.llm import LLMRouter, OpenAICompatibleProvider, get_llm
from app.services.one_at_a_time import one_at_a_time

CAMPAIGNS = "/api/v1/campaigns"
PIECES = "/api/v1/pieces"
BRIEF = {
    "title": "Winter warmers", "brief": "Launch the winter jacket range", "audience": "Students in cold cities",
    "offer": "15% off with a student card", "cta": "Shop the range", "channels": ["linkedin", "instagram"],
}


@pytest.fixture(autouse=True)
def offline_llm():
    """By default every test here uses the offline writer, whatever keys the machine has."""
    llm = LLMRouter(providers=[])
    app.dependency_overrides[get_llm] = lambda: llm
    yield llm
    app.dependency_overrides.pop(get_llm, None)


def use_model(answers: list[dict], calls: list | None = None):
    """Make the 'real' model answer with these JSON objects, one per call, without the network."""
    replies = iter(answers)

    def handler(request):
        if calls is not None:
            calls.append(json.loads(request.content))
        text = json.dumps(next(replies))
        return httpx2.Response(200, json={"model": "test-model", "choices": [{"message": {"content": text}}],
                                          "usage": {"prompt_tokens": 100, "completion_tokens": 50}})

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    provider = OpenAICompatibleProvider("testai", "https://example.test/v1/chat", "key", "test-model", client)
    app.dependency_overrides[get_llm] = lambda: LLMRouter(providers=[provider])


def new_campaign(client, auth, refs, **changes) -> dict:
    """A Manager briefs a campaign and assigns it to the Creator, who then works on its posts."""
    body = {**BRIEF, "brand_kit_id": refs.brand_kits["vibe"], "creator_id": refs.users["creator"],
            "approver_id": refs.users["approver"], **changes}
    return client.post(CAMPAIGNS, json=body, headers=auth("manager")).json()


def generate(client, auth, campaign_id, who="creator"):
    return client.post(f"{CAMPAIGNS}/{campaign_id}/generate", headers=auth(who))


# ---------- generate ----------


CORE = {"headline": "Stay warm this winter", "key_points": ["Light", "Warm", "15% off"], "audience": "Students",
        "cta": "Shop the range"}


def test_generate_writes_one_post_per_channel(client, db, auth, refs):
    """200: a core message, then one call per channel; each channel's post is version 2, "written by AI", on top of
    its template; 3 generations used (1 core message + 2 channels)."""
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    campaign = new_campaign(client, auth, refs)
    use_model([CORE, {"text": "LinkedIn post. Shop the range"}, {"text": "Instagram post. Shop the range"}])
    res = generate(client, auth, campaign["id"])
    assert res.status_code == 200
    body = res.json()
    assert body["core_message"] == CORE and body["ai_notice"] is None
    assert [p["channel"] for p in body["pieces"]] == ["linkedin", "instagram"]
    assert [p["body"] for p in body["pieces"]] == ["LinkedIn post. Shop the range", "Instagram post. Shop the range"]
    for post in body["pieces"]:
        assert post["status"] == "draft" and "options" not in post
        assert [v["note"] for v in post["versions"]] == ["template", "written by AI"]
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    db.refresh(workspace)
    assert workspace.generations_used == used + 3
    purposes = db.scalars(select(LLMCall.purpose).where(LLMCall.campaign_id == campaign["id"])).all()
    assert purposes == ["core_message", "draft", "draft"]


def test_the_core_message_is_reused_until_the_brief_changes(client, auth, refs):
    """Generating again skips the core message call; editing the brief makes the next generate write a new one."""
    calls: list = []
    campaign = new_campaign(client, auth, refs)
    use_model([CORE, {"text": "L1"}, {"text": "I1"}, {"text": "L2"}, {"text": "I2"},
               {**CORE, "headline": "New"}, {"text": "L3"}, {"text": "I3"}], calls)
    generate(client, auth, campaign["id"])
    generate(client, auth, campaign["id"])
    assert len(calls) == 5  # 1 core message + 2 posts, then 2 posts
    client.patch(f"{CAMPAIGNS}/{campaign['id']}", json={"offer": "20% off with a student card"}, headers=auth("manager"))
    assert generate(client, auth, campaign["id"]).json()["core_message"]["headline"] == "New"


def test_posts_are_trimmed_to_the_channel(client, auth, refs):
    """A model's post is trimmed to its channel's limits: Instagram keeps 3 hashtags."""
    use_model([CORE, {"text": "L1"}, {"text": "Warm jacket, cold city. Shop the range #a #b #c #d #e"}])
    body = generate(client, auth, new_campaign(client, auth, refs)["id"]).json()
    assert body["pieces"][1]["body"] == "Warm jacket, cold city. Shop the range #a #b #c"


def test_the_prompt_carries_the_brand_and_the_pinned_facts(client, auth, refs):
    """Both stages start from the brand kit and pinned facts; each post's call also gets the core message."""
    calls: list = []
    core = {"headline": "H", "key_points": ["K"], "audience": "A", "cta": "C"}
    use_model([core, {"text": "1"}, {"text": "2"}], calls)
    campaign = new_campaign(client, auth, refs)
    client.post(f"{CAMPAIGNS}/{campaign['id']}/pins", json={"text": "Free returns for 30 days"}, headers=auth("creator"))
    generate(client, auth, campaign["id"])
    system = calls[0]["messages"][0]["content"]
    assert "Brand guidelines" in system and "Free returns for 30 days" in system
    assert '"headline": "H"' in calls[1]["messages"][1]["content"]
    assert "one linkedin post" in calls[1]["messages"][1]["content"]


def test_without_a_model_the_templates_stay_and_the_notice_says_why(client, auth, refs):
    """No model answers: no new version, the template is still the post, and the notice says nothing was rewritten."""
    body = generate(client, auth, new_campaign(client, auth, refs)["id"]).json()
    assert all([v["note"] for v in p["versions"]] == ["template"] for p in body["pieces"])
    assert "wasn't rewritten" in body["ai_notice"]


def test_a_channel_with_a_bad_answer_keeps_its_text_and_is_named(client, auth, refs):
    """The LinkedIn answer has no text: LinkedIn keeps its template, Instagram gets its post, and the notice names
    LinkedIn."""
    use_model([CORE, {"nonsense": True}, {"text": "Instagram post"}])
    body = generate(client, auth, new_campaign(client, auth, refs)["id"]).json()
    linkedin, instagram = body["pieces"]
    assert [v["note"] for v in linkedin["versions"]] == ["template"]
    assert instagram["body"] == "Instagram post"
    assert "couldn't be read" in body["ai_notice"] and "kept their text: linkedin" in body["ai_notice"]


def test_a_channel_whose_post_was_dropped_gets_a_fresh_draft(client, auth, refs):
    """After a Manager drops the LinkedIn post, generating again makes a new LinkedIn draft; the dropped one stays."""
    campaign = new_campaign(client, auth, refs)
    linkedin = generate(client, auth, campaign["id"]).json()["pieces"][0]
    client.post(f"{PIECES}/{linkedin['id']}/submit", headers=auth("creator"))
    res = client.post(f"/api/v1/review/posts/{linkedin['id']}/decision", headers=auth("manager"),
                      json={"action": "reject", "reason": "Wrong angle for LinkedIn."})
    assert res.json()["status"] == "rejected"
    pieces = generate(client, auth, campaign["id"]).json()["pieces"]
    on_linkedin = [(p["id"], p["status"]) for p in pieces if p["channel"] == "linkedin"]
    assert (linkedin["id"], "rejected") in on_linkedin and len(on_linkedin) == 2
    assert any(status == "draft" for _, status in on_linkedin)


def test_a_second_generate_while_one_runs_is_409(client, db, auth, refs):
    """While a campaign's drafts are being generated, another generate is 409 and adds no posts."""
    campaign = new_campaign(client, auth, refs)
    with one_at_a_time(f"campaign:{campaign['id']}", "busy"):  # stands in for a run still in progress
        res = generate(client, auth, campaign["id"])
    assert res.status_code == 409 and "already being generated" in res.json()["detail"]
    assert len(db.scalars(select(ContentPiece).where(ContentPiece.campaign_id == campaign["id"])).all()) == 2
    assert generate(client, auth, campaign["id"]).status_code == 200  # free again once the run ends


def test_generate_needs_a_complete_brief(client, auth, refs):
    """422 that names what is missing when the brief has no offer."""
    res = generate(client, auth, new_campaign(client, auth, refs, offer="")["id"])
    assert res.status_code == 422 and "offer" in res.json()["detail"]


def test_only_the_creator_or_a_manager_generates(client, auth, refs):
    """403 for the Approver; 404 for someone in another workspace."""
    campaign = new_campaign(client, auth, refs)
    assert generate(client, auth, campaign["id"], "approver").status_code == 403
    assert generate(client, auth, campaign["id"], "omar").status_code == 404


def test_regenerating_leaves_posts_in_review_alone(client, auth, refs):
    """Spring launch: the blog draft gets a new version; the LinkedIn post in review keeps its text."""
    # Spring launch already has its core message; its blog draft and the Instagram post sent back are redrafted
    use_model([{"text": "A new blog post. Pre-order now."}, {"text": "A new Instagram post."}])
    before = {p["id"]: p for p in client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}", headers=auth("creator"))
              .json()["pieces"]}
    after = {p["id"]: p for p in generate(client, auth, refs.campaigns["spring"]).json()["pieces"]}
    blog, linkedin = refs.pieces["blog_draft"], refs.pieces["linkedin_review"]
    assert after[blog]["current_version"] == before[blog]["current_version"] + 1
    assert after[blog]["versions"][-1]["note"] == "written by AI"
    assert after[linkedin]["body"] == before[linkedin]["body"]


def test_generate_stops_when_the_quota_is_used_up(client, db, auth, refs):
    """429 when there are fewer generations left than calls (1 core message + 2 channels)."""
    campaign = new_campaign(client, auth, refs)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota - 2
    db.commit()
    assert generate(client, auth, campaign["id"]).status_code == 429


# ---------- changing one post ----------


def first_post(client, auth, refs) -> dict:
    """The LinkedIn post of a new campaign after one AI generation: v1 the template, v2 written by AI."""
    campaign = new_campaign(client, auth, refs)
    use_model([CORE, {"text": "An AI post. Shop the range"}, {"text": "Another. Shop the range"}])
    post = generate(client, auth, campaign["id"]).json()["pieces"][0]
    app.dependency_overrides[get_llm] = lambda: LLMRouter(providers=[])  # offline again for the rest of the test
    return post


def test_edit_makes_a_new_version_and_the_same_text_changes_nothing(client, auth, refs):
    """After the template (v1) and the generated draft (v2), an edit is version 3, "edited"; sending that text
    again keeps 3 versions."""
    post = first_post(client, auth, refs)
    url = f"{PIECES}/{post['id']}/edit"
    res = client.post(url, json={"body": "My own words. Shop the range"}, headers=auth("creator"))
    assert res.json()["current_version"] == 3 and res.json()["versions"][-1]["note"] == "edited"
    again = client.post(url, json={"body": "My own words. Shop the range"}, headers=auth("creator"))
    assert len(again.json()["versions"]) == 3


def test_refine_shorter(client, auth, refs):
    """The model's shorter text is the new version, labelled "refined: shorter"."""
    post = first_post(client, auth, refs)
    use_model([{"text": "One. Two."}])
    res = client.post(f"{PIECES}/{post['id']}/refine", json={"kind": "shorter"}, headers=auth("creator"))
    assert res.json()["body"] == "One. Two." and res.json()["versions"][-1]["note"] == "refined: shorter"


def test_refine_without_a_model_keeps_the_text(client, auth, refs):
    """No model answers: no new version, and the notice says the text wasn't rewritten."""
    post = first_post(client, auth, refs)
    res = client.post(f"{PIECES}/{post['id']}/refine", json={"kind": "shorter"}, headers=auth("creator"))
    assert len(res.json()["versions"]) == 2 and "wasn't rewritten" in res.json()["ai_notice"]


def test_regenerate_one_post_with_feedback(client, auth, refs):
    """The feedback reaches the model; only this post changes; the label quotes the feedback."""
    post = first_post(client, auth, refs)
    calls: list = []
    use_model([{"text": "New post with free returns"}], calls)
    res = client.post(f"{PIECES}/{post['id']}/regenerate", json={"feedback": "Mention free returns"},
                      headers=auth("creator"))
    assert res.json()["body"] == "New post with free returns"
    assert res.json()["versions"][-1]["note"] == "rewritten by AI: “Mention free returns”"
    assert "Mention free returns" in calls[0]["messages"][1]["content"]


def test_posts_in_review_are_locked(client, auth, refs):
    """409 when editing the seeded LinkedIn post that is waiting for review."""
    res = client.post(f"{PIECES}/{refs.pieces['linkedin_review']}/edit", json={"body": "Sneaky change"},
                      headers=auth("creator"))
    assert res.status_code == 409


def test_an_approver_cant_change_posts(client, auth, refs):
    """403 when the Approver tries to edit a draft."""
    res = client.post(f"{PIECES}/{refs.pieces['blog_draft']}/edit", json={"body": "Hi"}, headers=auth("approver"))
    assert res.status_code == 403


# ---------- sending for review ----------


def test_submit_sends_for_review_and_tells_the_reviewers(client, db, auth, refs):
    """The draft goes to in_review with a time; the campaign's Approver is told, other Approvers and the author
    aren't."""
    post = first_post(client, auth, refs)
    res = client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    assert res.status_code == 200 and res.json()["status"] == "in_review" and res.json()["submitted_at"]
    told = set(db.scalars(select(Notification.user_id).where(Notification.link == f"/review?post={post['id']}")))
    assert told == {refs.users["approver"]}


def test_a_post_sent_back_must_change_before_review(client, auth, refs):
    """409 for the Instagram post with changes requested; after an edit it can go back to review."""
    url = f"{PIECES}/{refs.pieces['instagram_changes']}"
    assert client.post(f"{url}/submit", headers=auth("creator")).status_code == 409
    client.post(f"{url}/edit", json={"body": "Fewer hashtags now. #vibestudio"}, headers=auth("creator"))
    assert client.post(f"{url}/submit", headers=auth("creator")).json()["status"] == "in_review"


def test_the_whole_flow_from_brief_to_approval(client, auth, refs):
    """Template, generate, edit, submit; the Approver approves and the Manager signs off: approved on v3."""
    post = first_post(client, auth, refs)
    client.post(f"{PIECES}/{post['id']}/edit", json={"body": "Final words. Shop the range"}, headers=auth("creator"))
    client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    res = client.post(f"/api/v1/review/posts/{post['id']}/decision",
                      json={"action": "approve", "reason": "Ready to go"}, headers=auth("approver"))
    assert res.json()["status"] == "awaiting_signoff"
    res = client.post(f"/api/v1/review/posts/{post['id']}/decision",
                      json={"action": "approve", "reason": "Signed off"}, headers=auth("manager"))
    assert res.json()["status"] == "approved" and res.json()["history"][-1]["version"] == 3


# ---------- the small helpers ----------


def test_fit_keeps_a_channel_within_its_limits():
    """Instagram keeps 3 hashtags; a too-long LinkedIn post is cut at a word and ends with …"""
    assert fit("Hello #a #b #c #d", "instagram") == "Hello #a #b #c"
    long = fit("word " * 1000, "linkedin")
    assert len(long) <= 3000 and long.endswith("…")


def test_parse_json_reads_fenced_answers():
    """The JSON object is found inside ```json fences or after a sentence; plain text gives None."""
    assert parse_json('Sure!\n```json\n{"text": "ok"}\n```') == {"text": "ok"}
    assert parse_json("no json here") is None


# ---------- applying a suggested edit ----------

APPLY = "POST /api/v1/pieces/{piece_id}/suggestions/{comment_id}/apply"


def suggestion_on(db, refs, key="instagram_changes"):
    return db.scalar(select(ReviewComment).where(ReviewComment.piece_id == refs.pieces[key],
                                                 ReviewComment.suggestion.is_not(None)))


@pytest.mark.api(APPLY)
def test_apply_a_suggested_edit(client, db, auth, refs):
    """200: the suggestion becomes the next version, noted as the reviewer's; the comment says which version
    applied it; the reviewer is told; and the post can go back for review."""
    comment = suggestion_on(db, refs)
    post_id = refs.pieces["instagram_changes"]
    res = client.post(f"/api/v1/pieces/{post_id}/suggestions/{comment.id}/apply", headers=auth("creator"))
    assert res.status_code == 200, res.text
    post = res.json()
    assert post["body"] == comment.suggestion and post["current_version"] == 2
    assert post["versions"][-1]["note"] == "applied approver@demo.dev's suggestion"
    assert post["versions"][-1]["created_by"] == "creator@demo.dev"
    assert [c["applied_in"] for c in post["comments"] if c["suggestion"]] == [2]
    assert post["flags"] == []
    note = db.scalar(select(Notification).where(Notification.user_id == refs.users["approver"])
                     .order_by(Notification.id.desc()))
    assert note.text == "creator@demo.dev applied your suggested edit to the Instagram post in Spring launch"
    assert client.post(f"{PIECES}/{post_id}/submit", headers=auth("creator")).json()["status"] == "in_review"


def test_a_suggestion_applies_once(client, db, auth, refs):
    """Applying the same suggestion again is 409 and names the version that applied it."""
    comment = suggestion_on(db, refs)
    url = f"/api/v1/pieces/{refs.pieces['instagram_changes']}/suggestions/{comment.id}/apply"
    assert client.post(url, headers=auth("creator")).status_code == 200
    res = client.post(url, headers=auth("creator"))
    assert res.status_code == 409 and "v2" in res.json()["detail"]


def test_only_the_campaigns_editors_apply(client, db, auth, refs):
    """The Approver who suggested it, or another Creator, can't apply it (403)."""
    comment = suggestion_on(db, refs)
    url = f"/api/v1/pieces/{refs.pieces['instagram_changes']}/suggestions/{comment.id}/apply"
    for who in ("approver", "maya"):
        assert client.post(url, headers=auth(who)).status_code == 403


def test_no_applying_while_in_review(client, db, auth, refs):
    """A suggestion made while the post is in review waits for the decision: applying it now is 409."""
    post_id = refs.pieces["linkedin_review"]
    res = client.post(f"/api/v1/review/posts/{post_id}/comments",
                      json={"body": "Try this", "suggestion": "A new line. #vibestudio"}, headers=auth("approver"))
    comment_id = res.json()["comments"][-1]["id"]
    assert client.post(f"/api/v1/pieces/{post_id}/suggestions/{comment_id}/apply",
                       headers=auth("creator")).status_code == 409


def test_unknown_suggestion_is_404(client, db, auth, refs):
    """A comment without a suggestion, or another post's comment, is 404."""
    plain = db.scalar(select(ReviewComment.id).where(ReviewComment.suggestion.is_(None)))
    url = f"/api/v1/pieces/{refs.pieces['instagram_changes']}/suggestions"
    assert client.post(f"{url}/{plain}/apply", headers=auth("creator")).status_code == 404
    assert client.post(f"{url}/999999/apply", headers=auth("creator")).status_code == 404


def test_drafts_ask_the_writers_providers_first(client, db, auth, refs, monkeypatch):
    """Generating drafts tries WRITER_PROVIDERS in order, so a slower provider listed first elsewhere isn't waited on."""
    from dataclasses import replace

    from app.services import generation

    monkeypatch.setattr(generation, "settings", replace(generation.settings, writer_providers=["groq", "openrouter"]))
    asked = []

    def provider(name):
        def handler(request):
            asked.append(name)
            text = json.dumps({"headline": "Hi", "key_points": ["a"], "audience": "x", "cta": "y",
                               "linkedin": ["one", "two", "three"], "instagram": ["one", "two", "three"]})
            return httpx2.Response(200, json={"choices": [{"message": {"content": text}}]})
        return OpenAICompatibleProvider(name, "https://example.test/v1", "key", "m",
                                        httpx2.Client(transport=httpx2.MockTransport(handler)))

    app.dependency_overrides[get_llm] = lambda: LLMRouter(providers=[provider("openrouter"), provider("groq")])
    campaign = new_campaign(client, auth, refs)
    assert generate(client, auth, campaign["id"]).status_code == 200
    assert asked and set(asked) == {"groq"}


def test_a_bluesky_post_is_cut_to_300_characters_and_2_hashtags():
    """Bluesky refuses posts over 300 characters, so fit keeps 2 hashtags and cuts the text at a word."""
    text = fit("Rain is coming " * 30 + "#a #b #c", "bluesky")
    assert len(text) <= 300 and text.endswith("…") and "#" not in text  # the hashtags were past the cut
    assert fit("Drops Friday #a #b #c", "bluesky") == "Drops Friday #a #b"
