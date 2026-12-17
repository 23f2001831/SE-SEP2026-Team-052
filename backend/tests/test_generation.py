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
    body = {**BRIEF, "brand_kit_id": refs.brand_kits["vibe"], "creator_id": refs.users["creator"], **changes}
    return client.post(CAMPAIGNS, json=body, headers=auth("manager")).json()


def generate(client, auth, campaign_id, who="creator"):
    return client.post(f"{CAMPAIGNS}/{campaign_id}/generate", headers=auth(who))


# ---------- generate ----------


def test_generate_makes_a_core_message_and_three_options_per_channel(client, db, auth, refs):
    """200: a core message, one draft per channel with 3 options; the AI's option 1 replaces the template as
    version 2; 2 generations used."""
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    campaign = new_campaign(client, auth, refs)
    res = generate(client, auth, campaign["id"])
    assert res.status_code == 200
    body = res.json()
    assert body["core_message"]["headline"] and len(body["core_message"]["key_points"]) >= 1
    assert [p["channel"] for p in body["pieces"]] == ["linkedin", "instagram"]
    for post in body["pieces"]:
        assert post["status"] == "draft" and len(post["options"]) == 3 and post["selected_option"] == 0
        assert post["body"] == post["options"][0]
        assert [v["note"] for v in post["versions"]] == ["template", "option 1"]
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    db.refresh(workspace)
    assert workspace.generations_used == used + 2
    purposes = db.scalars(select(LLMCall.purpose).where(LLMCall.campaign_id == campaign["id"])).all()
    assert purposes == ["core_message", "variants"]


def test_generate_uses_the_models_answer(client, auth, refs):
    """When a provider answers with JSON, its core message and options are used, trimmed to channel limits."""
    core = {"headline": "Stay warm this winter", "key_points": ["Light", "Warm", "15% off"],
            "audience": "Students", "cta": "Shop the range"}
    many_tags = "Warm jacket, cold city. Shop the range #a #b #c #d #e"
    use_model([core, {"linkedin": ["L1", "L2", "L3"], "instagram": [many_tags, "I2", "I3"]}])
    body = generate(client, auth, new_campaign(client, auth, refs)["id"]).json()
    assert body["core_message"] == core
    assert body["pieces"][0]["options"] == ["L1", "L2", "L3"]
    assert body["pieces"][1]["body"] == "Warm jacket, cold city. Shop the range #a #b #c"  # Instagram allows 3


def test_the_prompt_carries_the_brand_and_the_pinned_facts(client, auth, refs):
    """Both stages start from the brand kit and pinned facts; stage 2 also gets the core message."""
    calls: list = []
    core = {"headline": "H", "key_points": ["K"], "audience": "A", "cta": "C"}
    use_model([core, {"linkedin": ["1", "2", "3"], "instagram": ["1", "2", "3"]}], calls)
    campaign = new_campaign(client, auth, refs)
    client.post(f"{CAMPAIGNS}/{campaign['id']}/pins", json={"text": "Free returns for 30 days"}, headers=auth("creator"))
    generate(client, auth, campaign["id"])
    system = calls[0]["messages"][0]["content"]
    assert "Brand guidelines" in system and "Free returns for 30 days" in system
    assert '"headline": "H"' in calls[1]["messages"][1]["content"]


def test_a_bad_model_answer_falls_back_to_the_offline_writer(client, auth, refs):
    """Answers that aren't the right JSON still give a core message and 3 options per channel."""
    use_model([{"nonsense": True}, {"linkedin": "not a list"}])
    body = generate(client, auth, new_campaign(client, auth, refs)["id"]).json()
    assert body["core_message"]["headline"] == "15% off with a student card"
    assert all(len(p["options"]) == 3 for p in body["pieces"])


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
    before = {p["id"]: p for p in client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}", headers=auth("creator"))
              .json()["pieces"]}
    after = {p["id"]: p for p in generate(client, auth, refs.campaigns["spring"]).json()["pieces"]}
    blog, linkedin = refs.pieces["blog_draft"], refs.pieces["linkedin_review"]
    assert after[blog]["current_version"] == before[blog]["current_version"] + 1
    assert after[blog]["versions"][-1]["note"] == "regenerated"
    assert after[linkedin]["body"] == before[linkedin]["body"]


def test_generate_stops_when_the_quota_is_used_up(client, db, auth, refs):
    """429 when fewer than two generations are left."""
    campaign = new_campaign(client, auth, refs)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota - 1
    db.commit()
    assert generate(client, auth, campaign["id"]).status_code == 429


# ---------- changing one post ----------


def first_post(client, auth, refs) -> dict:
    campaign = new_campaign(client, auth, refs)
    return generate(client, auth, campaign["id"]).json()["pieces"][0]


def test_select_an_option(client, auth, refs):
    """Option 2 becomes version 2 with the note "option 2"; an option that doesn't exist is 422."""
    post = first_post(client, auth, refs)
    res = client.post(f"{PIECES}/{post['id']}/select", json={"option": 1}, headers=auth("creator"))
    assert res.status_code == 200
    assert res.json()["body"] == post["options"][1] and res.json()["versions"][-1]["note"] == "option 2"
    assert client.post(f"{PIECES}/{post['id']}/select", json={"option": 7}, headers=auth("creator")).status_code == 422


def test_select_takes_a_number_not_true_or_false(client, auth, refs):
    """option true is 422 rather than being read as option 1."""
    post = first_post(client, auth, refs)
    res = client.post(f"{PIECES}/{post['id']}/select", json={"option": True}, headers=auth("creator"))
    assert res.status_code == 422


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
    """The offline writer keeps about half the sentences; the version note says "shorter"."""
    post = first_post(client, auth, refs)
    client.post(f"{PIECES}/{post['id']}/edit", json={"body": "One. Two. Three. Four."}, headers=auth("creator"))
    res = client.post(f"{PIECES}/{post['id']}/refine", json={"kind": "shorter"}, headers=auth("creator"))
    assert res.json()["body"] == "One. Two." and res.json()["versions"][-1]["note"] == "shorter"


def test_regenerate_one_post_with_feedback(client, auth, refs):
    """The feedback reaches the model; only this post changes; the note says "regenerated with feedback"."""
    post = first_post(client, auth, refs)
    calls: list = []
    use_model([{"linkedin": ["New 1", "New 2", "New 3"]}], calls)
    res = client.post(f"{PIECES}/{post['id']}/regenerate", json={"feedback": "Mention free returns"},
                      headers=auth("creator"))
    assert res.json()["options"] == ["New 1", "New 2", "New 3"] and res.json()["body"] == "New 1"
    assert res.json()["versions"][-1]["note"] == "regenerated with feedback"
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
    """The draft goes to in_review with a time; the workspace's Approvers are notified, the author isn't."""
    post = first_post(client, auth, refs)
    res = client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    assert res.status_code == 200 and res.json()["status"] == "in_review" and res.json()["submitted_at"]
    told = set(db.scalars(select(Notification.user_id).where(Notification.link == f"/review?post={post['id']}")))
    assert told == {refs.users["approver"], refs.users["dev"]}


def test_a_post_sent_back_must_change_before_review(client, auth, refs):
    """409 for the Instagram post with changes requested; after an edit it can go back to review."""
    url = f"{PIECES}/{refs.pieces['instagram_changes']}"
    assert client.post(f"{url}/submit", headers=auth("creator")).status_code == 409
    client.post(f"{url}/edit", json={"body": "Fewer hashtags now. #vibestudio"}, headers=auth("creator"))
    assert client.post(f"{url}/submit", headers=auth("creator")).json()["status"] == "in_review"


def test_the_whole_flow_from_brief_to_approval(client, auth, refs):
    """Template, generate, pick option 3, edit, submit; the Approver approves and the Manager signs off:
    approved on v4."""
    post = first_post(client, auth, refs)
    client.post(f"{PIECES}/{post['id']}/select", json={"option": 2}, headers=auth("creator"))
    client.post(f"{PIECES}/{post['id']}/edit", json={"body": "Final words. Shop the range"}, headers=auth("creator"))
    client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    res = client.post(f"/api/v1/review/posts/{post['id']}/decision",
                      json={"action": "approve", "reason": "Ready to go"}, headers=auth("approver"))
    assert res.json()["status"] == "awaiting_signoff"
    res = client.post(f"/api/v1/review/posts/{post['id']}/decision",
                      json={"action": "approve", "reason": "Signed off"}, headers=auth("manager"))
    assert res.json()["status"] == "approved" and res.json()["history"][-1]["version"] == 4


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
