"""JSON mode, and what happens when a model declines: the creator is told in the model's own words, and no
generation is spent asking a critic to score text no model wrote."""

from __future__ import annotations

import json

import httpx2

from app.main import app
from app.services.generation import declined
from app.services.llm import LLMRouter, Message, OpenAICompatibleProvider, get_llm
from tests.test_ai_draft import ai_draft, linkedin_post, roles  # noqa: F401  (roles keeps every test offline)
from tests.test_generation import generate, new_campaign

REFUSAL = {"error": "I’m sorry, but I can’t comply with that request."}


def recording(name: str, answers: list[httpx2.Response], sent: list[dict]) -> OpenAICompatibleProvider:
    """A provider that gives these HTTP answers in turn and keeps each request body."""
    replies = iter(answers)

    def handler(request):
        sent.append(json.loads(request.content))
        return next(replies)

    return OpenAICompatibleProvider(name, "https://example.test/v1", "key", f"{name}-model",
                                    httpx2.Client(transport=httpx2.MockTransport(handler)))


def answer(content: dict | str) -> httpx2.Response:
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx2.Response(200, json={"choices": [{"message": {"content": text}}]})


# ---------- JSON mode ----------


def test_json_mode_asks_the_provider_for_json():
    """With json_mode the request carries response_format json_object; without it (the copilot) it doesn't."""
    sent: list[dict] = []
    provider = recording("groq", [answer({"text": "hi"}), answer("hi")], sent)
    provider.complete([Message("user", "Reply as JSON")], 100, json_mode=True)
    provider.complete([Message("user", "hello")], 100)
    assert sent[0]["response_format"] == {"type": "json_object"}
    assert "response_format" not in sent[1]


def test_text_that_json_mode_rejected_is_passed_on():
    """Groq's 400 json_validate_failed isn't a provider failure: the model's own words come back as the answer."""
    rejected = httpx2.Response(400, json={"error": {"code": "json_validate_failed", "message": "bad json",
                                                    "failed_generation": "I can't help with that."}})
    reply = recording("groq", [rejected], []).complete([Message("user", "x")], 100, json_mode=True)
    assert reply.text == "I can't help with that." and reply.provider == "groq"


# ---------- recognising a refusal ----------


def test_a_refusal_is_recognised_and_a_real_answer_is_not():
    """{"error": "..."} and a short line with no JSON are refusals; an answer with the asked-for keys isn't."""
    assert declined(json.dumps(REFUSAL), REFUSAL) == REFUSAL["error"]
    assert declined("Sorry, I can't do that.", None) == "Sorry, I can't do that."
    assert declined('{"text": "A post"}', {"text": "A post"}) is None
    assert declined('{"error": "x", "text": "A post"}', {"error": "x", "text": "A post"}) is None


def test_a_declined_instruction_says_so_and_skips_the_critic(client, auth, refs):
    """The writer declines: the notice quotes it, the text is unchanged, and the critic is never asked."""
    post = linkedin_post(client, auth, refs)
    wrote, judged = [], []
    llm = LLMRouter(providers=[recording("gemini", [answer(REFUSAL)], wrote), recording("groq", [], judged)])
    app.dependency_overrides[get_llm] = lambda: llm
    res = ai_draft(client, auth, post["id"], feedback="something it won't write")
    assert res.status_code == 200
    body = res.json()
    assert "declined" in body["notice"] and "can’t comply" in body["notice"]
    assert body["run"]["stopped"] == "offline" and judged == []
    assert body["run"]["rounds"][0]["critic"]["scores"] is None


def test_generate_says_when_the_model_declined(client, auth, refs):
    """Generate drafts: a declined core message is reported as declined, not as an unreadable answer."""
    campaign = new_campaign(client, auth, refs)
    llm = LLMRouter(providers=[recording("gemini", [answer(REFUSAL)] * 3, [])])  # core message + 2 channels
    app.dependency_overrides[get_llm] = lambda: llm
    res = generate(client, auth, campaign["id"])
    assert res.status_code == 200
    assert "declined" in res.json()["ai_notice"]
