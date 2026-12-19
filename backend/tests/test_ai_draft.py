"""Draft with AI: the writer-critic loop, the offline notice, and what reviewers see."""

from __future__ import annotations

import json
from dataclasses import replace

import httpx2
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.main import app
from app.models import AgentStep, Campaign, Workspace
from app.services.agents import critic, writer
from app.services.llm import LLMRouter, OpenAICompatibleProvider, get_llm
from app.services.one_at_a_time import one_at_a_time
from tests.test_generation import generate, new_campaign, use_model

PIECES = "/api/v1/pieces"
POSTS = "/api/v1/review/posts"
GOOD = "Warm layers for cold mornings, built for students. " * 20 + "Shop the range #vibestudio"  # ~160 words
PASS = {"on_brand_tone": 5, "clarity": 4, "channel_fit": 5, "facts_only_from_brief": 5, "cta": 4}
FAIL = {**PASS, "cta": 2}


@pytest.fixture(autouse=True)
def roles(monkeypatch):
    """Offline unless a test says otherwise; the writer asks 'gemini' first and the critic 'groq'.

    Whatever keys and settings this machine's .env has, no test here touches the network.
    """
    roles = replace(settings, writer_providers=["gemini", "groq"], critic_providers=["groq", "gemini"])
    monkeypatch.setattr(writer, "settings", roles)  # settings are frozen, so each agent gets a changed copy
    monkeypatch.setattr(critic, "settings", roles)
    offline = LLMRouter(providers=[])
    app.dependency_overrides[get_llm] = lambda: offline
    yield
    app.dependency_overrides.pop(get_llm, None)


def provider(name: str, answers: list[dict], seen: list[str], temperatures: list | None = None
             ) -> OpenAICompatibleProvider:
    """A provider called ``name`` that gives these JSON answers in turn and keeps the prompts it was sent."""
    replies = iter(answers)

    def handler(request):
        sent = json.loads(request.content)
        seen.append(sent["messages"][-1]["content"])
        if temperatures is not None:
            temperatures.append(sent["temperature"])
        return httpx2.Response(200, json={"model": f"{name}-model",
                                          "choices": [{"message": {"content": json.dumps(next(replies))}}]})

    return OpenAICompatibleProvider(name, "https://example.test/v1", "key", f"{name}-model",
                                    httpx2.Client(transport=httpx2.MockTransport(handler)))


def use_writer_and_critic(writes: list[dict], verdicts: list[dict]) -> tuple[list[str], list[str]]:
    wrote, judged = [], []
    llm = LLMRouter(providers=[provider("gemini", writes, wrote), provider("groq", verdicts, judged)])
    app.dependency_overrides[get_llm] = lambda: llm
    return wrote, judged


def linkedin_post(client, auth, refs) -> dict:
    campaign = new_campaign(client, auth, refs)
    return generate(client, auth, campaign["id"]).json()["pieces"][0]  # drafted offline (the default here)


def ai_draft(client, auth, piece_id, who="creator", **body):
    return client.post(f"{PIECES}/{piece_id}/ai-draft", json=body, headers=auth(who))


# ---------- the loop ----------


def test_a_draft_that_fails_the_code_checks_skips_the_critic(client, db, auth, refs):
    """Round 1 is too short: the code checks fail it, so no critic call is made and their note goes to the
    writer; round 2 is scored by the critic, passes, and the loop stops there."""
    post = linkedin_post(client, auth, refs)
    wrote, judged = use_writer_and_critic([{"text": "Jackets. Cheap."}, {"text": GOOD}],
                                          [{"scores": PASS, "fix": []}])
    res = ai_draft(client, auth, post["id"])
    assert res.status_code == 200
    run = res.json()["run"]
    assert [r["critic"]["passed"] for r in run["rounds"]] == [False, True]
    assert run["stopped"] == "passed" and run["kept_round"] == 2 and run["passed"] is True
    first = run["rounds"][0]
    assert first["critic"]["scores"] is None and "wasn't sent to the critic" in first["critic"]["notes"]
    assert any(f.startswith("2 words; linkedin") for f in first["critic"]["fix"])  # the code check's note
    assert "Jackets. Cheap." in wrote[1] and "2 words" in wrote[1]  # round 2's writer saw the draft and the note
    assert len(judged) == 1 and GOOD.strip()[:40] in judged[0]  # the critic only saw round 2
    body = res.json()["post"]
    assert body["body"] == GOOD.strip() and body["versions"][-1]["note"] == "written by AI"
    assert body["scorecard"]["score"] == 92 and res.json()["notice"] is None
    rows = db.scalars(select(AgentStep).where(AgentStep.piece_id == post["id"])).all()
    assert [(s.round, s.role) for s in rows] == [(1, "writer"), (1, "critic"), (2, "writer"), (2, "critic")]


def test_the_critic_scores_at_a_low_temperature(client, auth, refs):
    """The writer is sent temperature 0.7 for variety; the critic 0.2, so the same post gets steady scores."""
    post = linkedin_post(client, auth, refs)
    writer_t, critic_t = [], []
    llm = LLMRouter(providers=[provider("gemini", [{"text": GOOD}], [], writer_t),
                               provider("groq", [{"scores": PASS, "fix": []}], [], critic_t)])
    app.dependency_overrides[get_llm] = lambda: llm
    ai_draft(client, auth, post["id"])
    assert writer_t == [0.7] and critic_t == [0.2]


def test_the_critics_notes_reach_the_writer(client, auth, refs):
    """Round 1 passes the code checks but the critic scores the CTA low; its note reaches round 2's writer, a
    different provider from the critic, and round 2 passes."""
    post = linkedin_post(client, auth, refs)
    no_cta = "Warm layers for cold mornings, built for students. " * 20 + "#vibestudio"
    wrote, judged = use_writer_and_critic([{"text": no_cta}, {"text": GOOD}],
                                          [{"scores": FAIL, "fix": ["End with 'Shop the range'"]},
                                           {"scores": PASS, "fix": []}])
    run = ai_draft(client, auth, post["id"]).json()["run"]
    first = run["rounds"][0]
    assert first["writer"]["provider"] == "gemini" and first["critic"]["provider"] == "groq"  # two different models
    assert first["critic"]["scores"] == FAIL and "End with 'Shop the range'" in wrote[1]
    assert len(judged) == 2 and run["kept_round"] == 2 and run["passed"] is True


def test_the_loop_stops_after_three_rounds_and_keeps_the_best_draft(client, auth, refs):
    post = linkedin_post(client, auth, refs)
    use_writer_and_critic(
        [{"text": GOOD + " one"}, {"text": GOOD + " two"}, {"text": GOOD + " three"}],
        [{"scores": {**FAIL, "clarity": 3}, "fix": ["a"]}, {"scores": FAIL, "fix": ["b"]},
         {"scores": {**FAIL, "cta": 1}, "fix": ["c"]}])
    run = ai_draft(client, auth, post["id"]).json()["run"]
    assert len(run["rounds"]) == 3 and run["stopped"] == "max_rounds" and run["passed"] is False
    assert run["kept_round"] == 2 and run["version"] is not None  # round 2 scored highest


def test_feedback_steers_a_revision_of_the_current_text(client, auth, refs):
    """With an instruction, the writer revises the current text and is given the instruction word for word."""
    post = linkedin_post(client, auth, refs)
    wrote, judged = use_writer_and_critic([{"text": GOOD}], [{"scores": {**PASS, "follows_instruction": 5}, "fix": []}])
    run = ai_draft(client, auth, post["id"], feedback="Lead with the student discount").json()["run"]
    assert run["feedback"] == "Lead with the student discount" and run["passed"] is True
    assert '"Lead with the student discount"' in wrote[0] and post["body"] in wrote[0]
    assert '"follows_instruction"' in judged[0] and "Lead with the student discount" in judged[0]


def test_a_draft_that_ignores_the_instruction_is_sent_back(client, auth, refs):
    """The critic scores the instruction too: round 1 ignores it (2/5) and goes back with that fix; round 2 follows it."""
    post = linkedin_post(client, auth, refs)
    wrote, _ = use_writer_and_critic(
        [{"text": GOOD}, {"text": "Free for 30 days. " + GOOD}],
        [{"scores": {**PASS, "follows_instruction": 2}, "fix": ["Open with 'Free for 30 days'"]},
         {"scores": {**PASS, "follows_instruction": 5}, "fix": []}])
    run = ai_draft(client, auth, post["id"], feedback="Lead with the free 30 days").json()["run"]
    assert [r["critic"]["passed"] for r in run["rounds"]] == [False, True]
    assert run["rounds"][0]["critic"]["scores"]["follows_instruction"] == 2
    assert "Open with 'Free for 30 days'" in wrote[1] and '"Lead with the free 30 days"' in wrote[1]


def test_without_a_model_the_offline_writer_says_so(client, db, auth, refs):
    """No provider answers: one round, checked by code only, no new version, and a notice saying why."""
    post = linkedin_post(client, auth, refs)
    res = ai_draft(client, auth, post["id"])
    assert res.status_code == 200
    run, notice = res.json()["run"], res.json()["notice"]
    assert "wasn't rewritten" in notice and res.json()["post"]["ai_notice"] == notice
    assert len(run["rounds"]) == 1 and run["stopped"] == "offline"
    assert run["rounds"][0]["writer"]["provider"] == "fake" and run["rounds"][0]["critic"]["scores"] is None
    assert run["passed"] is False
    assert res.json()["post"]["versions"] == post["versions"]  # nothing new: no model wrote it


def test_only_the_creator_or_a_manager_drafts_and_only_while_editable(client, auth, refs):
    post = linkedin_post(client, auth, refs)
    assert ai_draft(client, auth, post["id"], who="approver").status_code == 403
    client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    assert ai_draft(client, auth, post["id"]).status_code == 409


def test_a_dropped_post_cant_be_drafted_with_ai(client, auth, refs):
    """Once a Manager drops a post it is final: Draft with AI on it is 409 and nothing is written."""
    post = linkedin_post(client, auth, refs)
    client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    client.post(f"{POSTS}/{post['id']}/decision", json={"action": "reject", "reason": "Not this campaign."},
                headers=auth("manager"))
    assert ai_draft(client, auth, post["id"]).status_code == 409
    assert ai_draft(client, auth, post["id"], who="manager").status_code == 409


def test_a_workspace_without_two_generations_left_gets_429(client, db, auth, refs):
    post = linkedin_post(client, auth, refs)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota - 1
    db.commit()
    assert ai_draft(client, auth, post["id"]).status_code == 429


# ---------- what reviewers see ----------


def test_reviewers_get_the_scorecard(client, auth, refs):
    """The Approver sees the post as written and the critic's scorecard on that version."""
    post = linkedin_post(client, auth, refs)
    use_writer_and_critic([{"text": GOOD}], [{"scores": PASS, "fix": []}])
    ai_draft(client, auth, post["id"])
    client.post(f"{PIECES}/{post['id']}/submit", headers=auth("creator"))
    seen = client.get(f"{POSTS}/{post['id']}", headers=auth("approver")).json()
    assert seen["body"] == GOOD.strip()
    assert seen["scorecard"]["passed"] is True and seen["scorecard"]["scores"] == PASS


def test_the_steps_are_for_the_creator_and_managers(client, auth, refs):
    post = linkedin_post(client, auth, refs)
    use_writer_and_critic([{"text": GOOD}], [{"scores": PASS, "fix": []}])
    ai_draft(client, auth, post["id"])
    use_writer_and_critic([{"text": GOOD + " again"}], [{"scores": PASS, "fix": []}])
    ai_draft(client, auth, post["id"])
    runs = client.get(f"{PIECES}/{post['id']}/ai-steps", headers=auth("creator")).json()
    assert [r["run"] for r in runs] == [2, 1]
    assert client.get(f"{PIECES}/{post['id']}/ai-steps", headers=auth("manager")).status_code == 200
    assert client.get(f"{PIECES}/{post['id']}/ai-steps", headers=auth("approver")).status_code == 403


# ---------- generation says when it was offline ----------


def test_generate_tells_the_creator_when_the_offline_writer_wrote_the_drafts(client, auth, refs):
    campaign = new_campaign(client, auth, refs)
    assert "wasn't rewritten" in generate(client, auth, campaign["id"]).json()["ai_notice"]


def test_generate_with_a_working_model_has_no_notice(client, auth, refs):
    campaign = new_campaign(client, auth, refs)
    use_model([{"headline": "Stay warm", "key_points": ["a", "b", "c"], "audience": "students", "cta": "Shop"},
               {"text": "L1"}, {"text": "I1"}])
    assert generate(client, auth, campaign["id"]).json()["ai_notice"] is None


# ---------- the critic's code ----------


def test_the_pass_rule_needs_every_score_at_four_and_no_flags():
    assert critic.passes(PASS, []) is True
    assert critic.passes(FAIL, []) is False
    assert critic.passes(PASS, [{"kind": "length", "message": "too long"}]) is False
    assert critic.passes(None, []) is False  # no model scored it, so it can't pass
    assert critic.total(PASS) == 92 and critic.total(None) is None


def test_the_code_checks_flag_word_counts_and_banned_words(db, refs):
    campaign = db.scalar(select(Campaign).where(Campaign.workspace_id == refs.workspaces["vibe"],
                                                Campaign.brand_kit_id == refs.brand_kits["vibe"]))
    assert critic.code_checks(GOOD, "linkedin", campaign) == []
    kinds = [f["kind"] for f in critic.code_checks("We leverage synergy.", "linkedin", campaign)]
    assert kinds == ["banned_word", "banned_word", "length"]


def test_a_second_ai_draft_on_the_same_post_while_one_runs_is_409(client, auth, refs):
    """While the AI works on a post, another "write with AI" on it is 409 and adds no version."""
    post = linkedin_post(client, auth, refs)
    with one_at_a_time(f"piece:{post['id']}", "busy"):  # stands in for a run still in progress
        res = ai_draft(client, auth, post["id"])
    assert res.status_code == 409 and "already working on this post" in res.json()["detail"]
    after = client.get(f"/api/v1/campaigns/{post['campaign_id']}", headers=auth("creator")).json()["pieces"][0]
    assert len(after["versions"]) == len(post["versions"])

