"""The campaign copilot, pinned facts, the generation context and the model router (US1, US3, US12)."""

from __future__ import annotations

import json
import time

import httpx2
import pytest
from sqlalchemy import select

from app.api.v1.copilot import split_suggestions
from app.main import app
from app.models import BrandCorrection, BrandKit, Campaign, LLMCall, Workspace
from app.services import campaign_context
from app.services.llm import LLMRouter, Message, OpenAICompatibleProvider, get_llm

CAMPAIGNS = "/api/v1/campaigns"


@pytest.fixture(autouse=True)
def offline_llm():
    """Every test here uses the offline model, whatever keys the machine has."""
    llm = LLMRouter(providers=[])
    app.dependency_overrides[get_llm] = lambda: llm
    yield llm
    app.dependency_overrides.pop(get_llm, None)


def fake_api(status: int, text: str = "From the real provider.", calls: list | None = None):
    """An OpenAI-style provider whose HTTP answers come from a function, not the network."""

    def handler(request):
        if calls is not None:
            calls.append(json.loads(request.content))
        if status != 200:
            return httpx2.Response(status, json={"error": "nope"})
        return httpx2.Response(200, json={"model": "test-model", "choices": [{"message": {"content": text}}],
                                          "usage": {"prompt_tokens": 50, "completion_tokens": 9}})

    client = httpx2.Client(transport=httpx2.MockTransport(handler))
    return OpenAICompatibleProvider(f"api{status}", "https://example.test/v1/chat", "key", "test-model", client)


def chat(client, headers, campaign_id, message="Can we make the CTA softer for LinkedIn?"):
    return client.post(f"{CAMPAIGNS}/{campaign_id}/chat", json={"message": message}, headers=headers)


# ---------- chat ----------


def test_chat_answers_and_keeps_the_conversation(client, db, auth, refs):
    """200: the reply and the question are stored after the seeded turns; the call is logged, and the
    offline answer uses no generation."""
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    res = chat(client, auth("creator"), refs.campaigns["spring"])
    assert res.status_code == 200
    body = res.json()
    assert body["provider"] == "fake" and body["fallback_used"] is False
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user", "assistant"]
    assert body["messages"][2]["author"] == "creator@demo.dev" and body["messages"][3]["author"] is None
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    db.refresh(workspace)
    assert workspace.generations_used == used
    call = db.scalar(select(LLMCall).where(LLMCall.campaign_id == refs.campaigns["spring"])
                     .order_by(LLMCall.id.desc()))
    assert call.purpose == "copilot" and call.success


def test_offline_copilot_asks_for_what_the_brief_lacks(client, auth, refs):
    """For a brief with no offer, the offline copilot's reply asks for the offer."""
    reply = chat(client, auth("manager"), refs.campaigns["stories"]).json()["messages"][-1]["content"]
    assert "the offer" in reply


def test_get_chat_is_readable_by_every_member(client, auth, refs):
    """An Approver reads the seeded two-turn conversation (200)."""
    res = client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}/chat", headers=auth("approver"))
    assert res.status_code == 200 and [m["role"] for m in res.json()] == ["user", "assistant"]


@pytest.mark.parametrize("who", ["approver", "maya"])
def test_only_editors_chat(client, auth, refs, who):
    """An Approver, or a Creator who doesn't own the campaign, gets 403."""
    assert chat(client, auth(who), refs.campaigns["spring"]).status_code == 403


def test_blank_or_long_message_is_422(client, auth, refs):
    """A blank message or one over 2,000 characters is 422."""
    assert chat(client, auth("creator"), refs.campaigns["spring"], "   ").status_code == 422
    assert chat(client, auth("creator"), refs.campaigns["spring"], "x" * 2001).status_code == 422


def test_quota_used_up_is_429_and_saves_nothing(client, db, auth, refs):
    """When the workspace has no generations left, chat is 429 and no message is stored."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota
    db.commit()
    assert chat(client, auth("creator"), refs.campaigns["spring"]).status_code == 429
    assert len(client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}/chat", headers=auth("creator")).json()) == 2


def test_another_workspaces_campaign_is_404(client, auth, refs):
    """Lena at Harbor Coffee chatting about Spring launch gets 404."""
    assert chat(client, auth("lena"), refs.campaigns["spring"]).status_code == 404


def test_prompt_carries_the_context_and_history(client, auth, refs, offline_llm):
    """The model is sent the brand rules, pinned facts and the earlier turns, then the new question."""
    calls: list = []
    offline_llm.providers = [fake_api(200, calls=calls)]
    res = chat(client, auth("creator"), refs.campaigns["spring"], "What should the hook be?")
    assert res.json()["provider"] == "api200"
    sent = calls[0]["messages"]
    assert sent[0]["role"] == "system"
    assert "Never use: synergy, leverage" in sent[0]["content"]
    assert "Every piece mentions small-batch production" in sent[0]["content"]
    assert [m["role"] for m in sent[1:]] == ["user", "assistant", "user"]
    assert sent[-1]["content"] == "What should the hook be?"


def test_copilot_asks_for_room_to_finish_its_reply(client, auth, refs, offline_llm):
    """The copilot asks the provider for 700 tokens, so a model that thinks first isn't cut off mid-sentence."""
    calls: list = []
    offline_llm.providers = [fake_api(200, calls=calls)]
    chat(client, auth("creator"), refs.campaigns["spring"])
    assert calls[0]["max_tokens"] == 700
    assert "never ask the creator about them" in calls[0]["messages"][0]["content"]


def test_brief_suggestions_are_split_out_of_the_reply(client, auth, refs, offline_llm):
    """200: "BRIEF field: value" lines leave the shown text and come back as suggestions, also on reload."""
    reply = "Got it, thanks.\nPin the date so every post keeps it.\nBRIEF audience: ML engineers building RAG agents"
    offline_llm.providers = [fake_api(200, text=reply)]
    campaign_id = refs.campaigns["stories"]
    last = chat(client, auth("manager"), campaign_id, "It's for ML engineers").json()["messages"][-1]
    assert last["content"] == "Got it, thanks.\nPin the date so every post keeps it."
    assert last["suggestions"] == [{"field": "audience", "value": "ML engineers building RAG agents"}]
    stored = client.get(f"{CAMPAIGNS}/{campaign_id}", headers=auth("manager")).json()["chat"][-1]
    assert stored["suggestions"] == last["suggestions"]
    asked = client.get(f"{CAMPAIGNS}/{campaign_id}", headers=auth("manager")).json()["chat"][-2]
    assert asked["role"] == "user" and asked["suggestions"] == []


def test_suggestion_lines_are_read_carefully():
    """Bold or backticked lines count, a later line wins, an unknown field stays text, a too-long CTA is dropped."""
    content, found = split_suggestions(
        "Here you go.\n**BRIEF offer: A free 2-hour session**\n`brief cta: Register now`\n"
        "BRIEF cta: Save your seat\nBRIEF hashtags: #ai\nBRIEF objectives: " + "x" * 2001
    )
    assert content == "Here you go.\nBRIEF hashtags: #ai"
    assert [(s.field, s.value) for s in found] == [("offer", "A free 2-hour session"), ("cta", "Save your seat")]
    assert split_suggestions("BRIEF cta: " + "y" * 201) == ("Here's what I'd add to the brief:", [])


# ---------- the router: fallback, cooling and logging ----------


def test_router_falls_back_and_logs_each_attempt(db, refs):
    """A provider answering 429 is logged as failed and the next one answers, marked as a fallback."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    router = LLMRouter(providers=[fake_api(429), fake_api(200)])
    result = router.complete(db, workspace, [Message("user", "hi")], purpose="copilot")
    db.commit()
    assert result.provider == "api200" and result.fallback_used and result.text == "From the real provider."
    rows = db.scalars(select(LLMCall).where(LLMCall.provider != "fake").order_by(LLMCall.id)).all()
    assert [(r.provider, r.success, r.fallback_used) for r in rows] == [("api429", False, False),
                                                                       ("api200", True, True)]
    assert rows[1].prompt_tokens == 50 and rows[1].completion_tokens == 9


def test_a_real_answer_uses_one_generation(db, refs):
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    used = workspace.generations_used
    LLMRouter(providers=[fake_api(200)]).complete(db, workspace, [Message("user", "hi")], purpose="copilot")
    assert workspace.generations_used == used + 1


def test_slots_take_turns(db, refs):
    """Each call starts at the next model, so the calls spread over the free models' rate limits."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    first, second = fake_api(200, "first"), fake_api(200, "second")
    second.model = "other-model"
    router = LLMRouter(providers=[first, second])
    answers = [router.complete(db, workspace, [Message("user", "hi")], purpose="copilot").text for _ in range(3)]
    assert answers == ["first", "second", "first"]


def test_retry_after_sets_the_cooldown(db, refs):
    """A 429 with Retry-After: 300 keeps the model aside for about five minutes, not the default minute."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    client = httpx2.Client(transport=httpx2.MockTransport(
        lambda r: httpx2.Response(429, headers={"Retry-After": "300"}, json={})))
    limited = OpenAICompatibleProvider("limited", "https://example.test", "key", "m", client)
    router = LLMRouter(providers=[limited])
    router.complete(db, workspace, [Message("user", "hi")], purpose="copilot")
    left = router._cooling_until["limited/m"] - time.monotonic()
    assert 290 < left <= 300


def test_openrouter_names_its_backup_models(db, refs):
    """An OpenRouter request lists the slot's model first and its backups after, for OpenRouter's own fallback."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    sent: list = []
    provider = fake_api(200, calls=sent)
    provider.name, provider.backups = "openrouter", ["b:free", "c:free"]
    LLMRouter(providers=[provider]).complete(db, workspace, [Message("user", "hi")], purpose="copilot")
    assert sent[0]["models"] == ["test-model", "b:free", "c:free"] and sent[0]["model"] == "test-model"


def test_failed_provider_cools_down(db, refs):
    """After a 500, the provider is skipped on the next call instead of being asked again."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    asked: list = []
    failing = fake_api(500, calls=asked)
    router = LLMRouter(providers=[failing])
    router.complete(db, workspace, [Message("user", "one")], purpose="copilot")
    router.complete(db, workspace, [Message("user", "two")], purpose="copilot")
    assert len(asked) == 1
    assert router.health()[0] == {"provider": "api500", "model": "test-model", "cooling": True}


def test_unreadable_answer_counts_as_a_failure(db, refs):
    """A 200 whose body isn't a chat completion falls through to the offline model."""
    client = httpx2.Client(transport=httpx2.MockTransport(lambda r: httpx2.Response(200, json={"oops": True})))
    broken = OpenAICompatibleProvider("broken", "https://example.test", "key", "m", client)
    result = LLMRouter(providers=[broken]).complete(db, db.get(Workspace, refs.workspaces["vibe"]),
                                                    [Message("user", "hi")], purpose="copilot")
    assert result.provider == "fake" and result.fallback_used


# ---------- pinned facts ----------


def test_pin_and_unpin(client, auth, refs):
    """Pinning adds the fact (201); pinning it again is 409; removing position 0 is 200."""
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}/pins"
    res = client.post(url, json={"text": "Launch day is 12 March"}, headers=auth("creator"))
    assert res.status_code == 201
    assert res.json()["pinned"] == ["Every piece mentions small-batch production", "Launch day is 12 March"]
    assert client.post(url, json={"text": "launch day is 12 March"}, headers=auth("creator")).status_code == 409
    res = client.delete(f"{url}/0", headers=auth("creator"))
    assert res.status_code == 200 and res.json()["pinned"] == ["Launch day is 12 March"]


def test_unpin_unknown_position_is_404(client, auth, refs):
    """Removing pin position 5 when there is one pin is 404."""
    res = client.delete(f"{CAMPAIGNS}/{refs.campaigns['spring']}/pins/5", headers=auth("creator"))
    assert res.status_code == 404


def test_approvers_cant_pin(client, auth, refs):
    """An Approver pinning a fact is 403."""
    res = client.post(f"{CAMPAIGNS}/{refs.campaigns['spring']}/pins", json={"text": "Something new"},
                      headers=auth("approver"))
    assert res.status_code == 403


# ---------- the generation context ----------


def test_context_has_brand_corrections_brief_and_pins(client, db, auth, refs):
    """GET /context returns the brand rules, a saved correction, the brief and pinned facts, and nothing missing."""
    db.add(BrandCorrection(brand_kit_id=refs.brand_kits["vibe"], text="Say 'drop', never 'sale'."))
    db.commit()
    res = client.get(f"{CAMPAIGNS}/{refs.campaigns['spring']}/context", headers=auth("approver"))
    assert res.status_code == 200
    ctx = res.json()
    assert "Never use: synergy, leverage" in ctx["brand"]
    assert ctx["corrections"] == ["Say 'drop', never 'sale'."]
    assert "Offer: Pre-orders ship first" in ctx["campaign"]
    assert ctx["pinned"] == ["Every piece mentions small-batch production"]
    assert ctx["missing"] == [] and ctx["left_out"] == []
    assert "Saved corrections (always follow):" in ctx["text"] and ctx["approx_tokens"] > 0


def test_a_correction_saved_once_reaches_every_campaign_of_the_brand(client, db, auth, refs):
    """A correction on the Vibe Studio kit appears in both campaigns that use that kit (US12)."""
    db.add(BrandCorrection(brand_kit_id=refs.brand_kits["vibe"], text="No exclamation marks."))
    db.commit()
    for key in ("spring", "campus"):
        ctx = client.get(f"{CAMPAIGNS}/{refs.campaigns[key]}/context", headers=auth("manager")).json()
        assert ctx["corrections"] == ["No exclamation marks."]


def test_brand_budget_cuts_long_lists_and_says_so(db, refs):
    """A kit with 500 banned words stays within about 1,000 tokens, and left_out says how many were cut."""
    kit = db.get(BrandKit, refs.brand_kits["vibe"])
    kit.banned_words = [f"word{i:03d}" for i in range(500)]
    ctx = campaign_context.build(db.get(Campaign, refs.campaigns["spring"]), kit)
    assert sum(campaign_context.approx_tokens(line) for line in ctx.brand_lines) <= campaign_context.BRAND_BUDGET_TOKENS
    assert any(item.endswith("never use item(s)") for item in ctx.left_out)


def test_skipping_a_cooling_provider_still_counts_as_a_fallback(db, refs):
    """While the only real provider cools down, the offline answer is marked as a fallback."""
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    router = LLMRouter(providers=[fake_api(500)])
    router.complete(db, workspace, [Message("user", "one")], purpose="copilot")
    second = router.complete(db, workspace, [Message("user", "two")], purpose="copilot")
    assert second.provider == "fake" and second.fallback_used


# ---------- drafting posts from the chat ----------

BRIEF = {
    "title": "Winter warmers", "brief": "Launch the winter jacket range", "audience": "Students in cold cities",
    "offer": "15% off with a student card", "cta": "Shop the range", "channels": ["linkedin", "instagram"],
}


def ready_campaign(client, auth, refs, **changes) -> dict:
    body = {**BRIEF, "brand_kit_id": refs.brand_kits["vibe"], "creator_id": refs.users["creator"], **changes}
    return client.post(CAMPAIGNS, json=body, headers=auth("manager")).json()


def test_asking_for_a_post_drafts_it(client, auth, refs):
    """'Write a LinkedIn post' drafts only the LinkedIn post, with 3 options, and says so in the chat."""
    campaign = ready_campaign(client, auth, refs)
    res = chat(client, auth("creator"), campaign["id"], "Write a LinkedIn post about the launch")
    assert res.status_code == 200
    body = res.json()
    assert len(body["drafted"]) == 1
    assert body["messages"][-1]["content"].startswith("Done: I drafted 1 post")
    pieces = client.get(f"{CAMPAIGNS}/{campaign['id']}", headers=auth("creator")).json()["pieces"]
    assert [(p["channel"], p["status"], len(p["options"])) for p in pieces] == [("linkedin", "draft", 3)]


def test_asking_for_posts_without_a_channel_drafts_every_channel(client, auth, refs):
    """'Create the posts' drafts one post per campaign channel."""
    campaign = ready_campaign(client, auth, refs)
    body = chat(client, auth("creator"), campaign["id"], "Create the posts please").json()
    assert len(body["drafted"]) == 2


def test_asking_for_a_post_with_an_incomplete_brief_just_chats(client, auth, refs):
    """No offer yet: nothing is drafted and the copilot answers as usual."""
    campaign = ready_campaign(client, auth, refs, offer="")
    body = chat(client, auth("creator"), campaign["id"], "Write a LinkedIn post").json()
    assert body["drafted"] == []
    assert client.get(f"{CAMPAIGNS}/{campaign['id']}", headers=auth("creator")).json()["pieces"] == []


def test_a_draft_request_with_no_quota_left_is_answered_in_the_chat(client, db, auth, refs):
    """The quota message comes back as the copilot's reply, not an error."""
    campaign = ready_campaign(client, auth, refs)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota
    db.commit()
    res = chat(client, auth("creator"), campaign["id"], "Draft an Instagram caption")
    assert res.status_code == 200 and res.json()["drafted"] == []
    assert "quota" in res.json()["messages"][-1]["content"]


def test_ordinary_questions_are_not_draft_requests(client, auth, refs):
    """A question about the brief doesn't draft anything."""
    campaign = ready_campaign(client, auth, refs)
    assert chat(client, auth("creator"), campaign["id"], "Is the audience clear enough?").json()["drafted"] == []
