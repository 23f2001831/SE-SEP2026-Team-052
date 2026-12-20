"""Post images: AI images through the services in order, gradients and templates from the browser, and the rules."""

from __future__ import annotations

import base64
import json
from dataclasses import replace

import httpx2
import pytest
from sqlalchemy import select

from app.core import config
from app.core.crashes import CRASHED
from app.services.file_store import FileStoreError
from app.main import app
from app.models import LLMCall, Workspace
from app.services import images
from app.services import image_critic
from app.services.image_critic import ImageCritic, Verdict, get_image_critic
from app.services.images import (Cloudflare, ContentRefused, ImageError, ImageRouter, MadeImage, OpenRouterImages, Pollinations,
                                 get_images)
from tests.test_generation import generate, new_campaign

PIECES = "/api/v1/pieces"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64  # enough for the type check, which reads the first bytes
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64


class FakeService:
    """An image service that answers with ``data`` (or fails) and keeps what it was asked."""

    def __init__(self, name: str, data: bytes | None = PNG, can_change: bool = False):
        self.name, self.model, self.can_change, self._data = name, f"{name}-model", can_change, data
        self.asked: list[tuple[str, tuple[int, int], bytes | None]] = []

    def make(self, prompt, width, height, base):
        self.asked.append((prompt, (width, height), base))
        if self._data is None:
            raise ImageError(f"{self.name} is down")
        return MadeImage(self._data, "image/png" if self._data.startswith(b"\x89PNG") else "image/jpeg",
                         self.name, self.model)


@pytest.fixture(autouse=True)
def uploads(tmp_path, monkeypatch):
    """Files go to a temporary folder, and no test reaches a real image service."""
    monkeypatch.setattr(images, "settings", replace(config.settings, upload_dir=tmp_path, max_image_bytes=4096))
    monkeypatch.setattr("app.api.v1.images.settings", replace(config.settings, max_image_bytes=4096,
                                                              image_keys={"pollinations": ""}))
    app.dependency_overrides[get_image_critic] = lambda: ImageCritic([], "")  # no critic unless a test adds one
    yield tmp_path
    app.dependency_overrides.pop(get_images, None)
    app.dependency_overrides.pop(get_image_critic, None)


class FakeCritic:
    """A vision model that gives these scores in turn (None = it didn't answer) and keeps what it was shown."""

    def __init__(self, *answers: dict | None, fix: list[str] | None = None):
        self._answers, self._fix = list(answers), fix or ["Use the brand purple"]
        self.seen: list[tuple[bytes, str]] = []

    def review(self, db, workspace, image, *, asked, palette, channel, change="", campaign_id=None):
        self.seen.append((image.data, change))
        scores = self._answers.pop(0)
        return None if scores is None else Verdict("vision-model", scores, [] if all(v >= 4 for v in scores.values())
                                                   else self._fix)


GOOD = {"matches_post": 5, "brand_colours": 4, "no_text": 5, "clean": 4}
WEAK = {**GOOD, "brand_colours": 2}


def use_critic(critic) -> None:
    app.dependency_overrides[get_image_critic] = lambda: critic


def use_services(*services) -> None:
    app.dependency_overrides[get_images] = lambda: ImageRouter(list(services))


def a_draft(client, auth, refs) -> dict:
    """The Creator's LinkedIn draft in a freshly generated campaign."""
    campaign = new_campaign(client, auth, refs)
    pieces = generate(client, auth, campaign["id"]).json()["pieces"]
    return next(p for p in pieces if p["channel"] == "linkedin")


def make(client, auth, piece_id, who="creator", **body):
    return client.post(f"{PIECES}/{piece_id}/images/ai", json={"description": "a marketer at a laptop", **body},
                       headers=auth(who))


def upload(client, auth, piece_id, data=PNG, kind="gradient", spec='{"angle": 135}', who="creator"):
    return client.post(f"{PIECES}/{piece_id}/images", data={"kind": kind, "spec": spec},
                       files={"file": ("image.png", data, "image/png")}, headers=auth(who))


# ---------- AI images ----------


def test_an_ai_image_becomes_the_posts_image(client, db, auth, refs):
    """200: the first working service draws it, the post shows it as image 1, and one generation is used."""
    piece = a_draft(client, auth, refs)
    db.expire_all()  # the draft's generation was counted in another session
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    service = FakeService("cloudflare")
    use_services(service)
    res = make(client, auth, piece["id"], style="photo")
    assert res.status_code == 200
    image = res.json()["post"]["image"]
    assert image["number"] == 1 and image["kind"] == "ai" and image["provider"] == "cloudflare"
    assert res.json()["image"] == image and res.json()["notice"] is None
    db.expire_all()
    assert db.get(Workspace, refs.workspaces["vibe"]).generations_used == used + 1
    assert client.get(image["url"], headers=auth("approver")).content == PNG


def test_the_prompt_has_the_style_brand_colours_and_clean_surfaces(client, auth, refs):
    """The model is asked for the description in the chosen style, the brand colours in words, and clean surfaces."""
    piece = a_draft(client, auth, refs)
    service = FakeService("cloudflare")
    use_services(service)
    make(client, auth, piece["id"], style="3d")
    prompt, size, _ = service.asked[0]
    assert prompt.startswith("a marketer at a laptop.") and images.STYLES["3d"] in prompt
    assert "Clean, unmarked surfaces" in prompt and "Colour accents of" in prompt and "#" not in prompt
    assert size == images.MODEL_SIZES["linkedin"]


def test_a_failing_service_falls_back_to_the_next_and_is_logged(client, db, auth, refs):
    """The first service fails, the second draws it; both attempts are logged as image calls."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare", data=None), FakeService("pollinations"))
    res = make(client, auth, piece["id"])
    assert res.json()["post"]["image"]["provider"] == "pollinations"
    assert "watermark" in res.json()["notice"]  # keyless Pollinations is announced
    calls = db.scalars(select(LLMCall).where(LLMCall.purpose == "image").order_by(LLMCall.id)).all()
    assert [(c.provider, c.success) for c in calls] == [("cloudflare", False), ("pollinations", True)]


def test_no_service_answering_is_502_and_saves_nothing(client, auth, refs):
    """502 with a hint to use a gradient or template; the post keeps having no image."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare", data=None))
    res = make(client, auth, piece["id"])
    assert res.status_code == 502 and "gradient" in res.json()["detail"]
    assert "What the services said" in res.json()["detail"]  # the reason each service gave, to fix it
    post = client.get(f"/api/v1/review/posts/{piece['id']}", headers=auth("creator")).json()
    assert post["image"] is None and post["images"] == []


def test_changing_an_image_sends_it_to_a_service_that_can_edit(client, auth, refs):
    """With change_of, an editing service gets the old image and the change; the result is image 2."""
    piece = a_draft(client, auth, refs)
    editor = FakeService("openrouter", can_change=True)
    use_services(editor)
    first = make(client, auth, piece["id"]).json()["image"]
    res = make(client, auth, piece["id"], description="", change_of=first["id"], change="make the sky blue")
    assert res.status_code == 200 and res.json()["image"]["number"] == 2
    prompt, _, base = editor.asked[1]
    assert base == PNG and "make the sky blue" in prompt


def test_a_service_that_cant_edit_redraws_from_the_prompt_plus_the_change(client, auth, refs):
    """A drawing-only service gets the first image's prompt with the change added, and no image."""
    piece = a_draft(client, auth, refs)
    service = FakeService("cloudflare")
    use_services(service)
    first = make(client, auth, piece["id"]).json()["image"]
    make(client, auth, piece["id"], description="", change_of=first["id"], change="add a coffee cup")
    prompt, _, base = service.asked[1]
    assert base is None and prompt.startswith(first["prompt"]) and "add a coffee cup" in prompt


@pytest.mark.parametrize("body, field", [
    ({"description": "  "}, "description"),
    ({"description": "", "change_of": 1, "change": ""}, "change"),
    ({"style": "oil painting"}, "style"),
])
def test_bad_ai_image_requests_are_422(client, auth, refs, body, field):
    """422 without a description, without a change, or with an unknown style."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    res = client.post(f"{PIECES}/{piece['id']}/images/ai", json={"description": "x", **body}, headers=auth("creator"))
    assert res.status_code == 422 and field in json.dumps(res.json())


def test_changing_another_posts_image_is_404(client, auth, refs):
    """change_of must be one of this post's images."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    res = make(client, auth, piece["id"], change_of=999999, change="make it blue")
    assert res.status_code == 404


def test_an_ai_image_with_no_quota_left_is_429(client, db, auth, refs):
    """429 before any service is asked."""
    piece = a_draft(client, auth, refs)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    workspace.generations_used = workspace.generation_quota
    db.commit()
    service = FakeService("cloudflare")
    use_services(service)
    assert make(client, auth, piece["id"]).status_code == 429 and service.asked == []


# ---------- gradients and templates from the browser ----------


def test_a_gradient_upload_becomes_the_posts_image_with_its_settings(client, auth, refs):
    """201: a PNG drawn in the browser is kept with the settings it was drawn from."""
    piece = a_draft(client, auth, refs)
    res = upload(client, auth, piece["id"], kind="template", spec='{"layout": "stat", "headline": "30 days"}')
    assert res.status_code == 201
    image = res.json()["image"]
    assert image["kind"] == "template" and image["spec"] == {"layout": "stat", "headline": "30 days"}
    assert image["content_type"] == "image/png"


def test_an_image_saved_from_the_editor_is_kept_as_edited_with_its_settings(client, auth, refs):
    """The editor's upload is stored as kind 'edited', becomes the post's image and keeps the spec it was made from."""
    piece = a_draft(client, auth, refs)
    spec = '{"source": "upload", "ratio": "4:5", "layers": [{"type": "text", "text": "Hello"}]}'
    res = upload(client, auth, piece["id"], kind="edited", spec=spec)
    assert res.status_code == 201, res.text
    image = res.json()["image"]
    assert image["kind"] == "edited" and image["spec"]["ratio"] == "4:5" and image["number"] == 1


@pytest.mark.parametrize("data, kind, spec, status", [
    (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "gradient", "{}", 415),  # never an SVG for a post
    (b"not an image at all", "gradient", "{}", 415),
    (PNG + b"\x00" * 5000, "gradient", "{}", 413),  # over MAX_IMAGE_BYTES (4096 in these tests)
    (PNG, "ai", "{}", 422),  # AI images only come from the AI endpoint
    (PNG, "photo", "{}", 422),  # not a kind at all
    (PNG, "gradient", "not json", 422),
    (PNG, "gradient", "[1, 2]", 422),
])
def test_bad_uploads_are_refused(client, auth, refs, data, kind, spec, status):
    """415 for anything but PNG, JPEG or WebP; 413 when too big; 422 for a wrong kind or spec."""
    piece = a_draft(client, auth, refs)
    assert upload(client, auth, piece["id"], data=data, kind=kind, spec=spec).status_code == status


# ---------- picking, removing, the rules ----------


def test_going_back_to_an_earlier_image_and_removing_it(client, auth, refs):
    """'use' makes image 1 the post's image again; removing leaves a text-only post that keeps its images."""
    piece = a_draft(client, auth, refs)
    first = upload(client, auth, piece["id"]).json()["image"]
    upload(client, auth, piece["id"], data=JPEG)
    used = client.post(f"{PIECES}/{piece['id']}/images/{first['id']}/use", headers=auth("creator")).json()
    assert used["image"]["number"] == 1 and len(used["images"]) == 2
    removed = client.delete(f"{PIECES}/{piece['id']}/images/current", headers=auth("creator")).json()
    assert removed["image"] is None and len(removed["images"]) == 2


@pytest.mark.parametrize("who", ["approver", "maya"])
def test_only_the_campaigns_creator_or_a_manager_adds_images(client, auth, refs, who):
    """403 for an Approver and for another Creator."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    assert make(client, auth, piece["id"], who=who).status_code == 403
    assert upload(client, auth, piece["id"], who=who).status_code == 403


def test_a_post_in_review_keeps_its_image(client, auth, refs):
    """409 once the post is sent: the reviewer sees exactly the image that was sent, without the other tries."""
    piece = a_draft(client, auth, refs)
    upload(client, auth, piece["id"])
    client.post(f"{PIECES}/{piece['id']}/submit", headers=auth("creator"))
    assert upload(client, auth, piece["id"]).status_code == 409
    assert client.delete(f"{PIECES}/{piece['id']}/images/current", headers=auth("creator")).status_code == 409
    seen = client.get(f"/api/v1/review/posts/{piece['id']}", headers=auth("approver")).json()
    assert seen["image"]["number"] == 1 and seen["images"] == []


def test_another_workspace_cant_download_an_image(client, auth, refs):
    """404 for someone outside the workspace."""
    piece = a_draft(client, auth, refs)
    image = upload(client, auth, piece["id"]).json()["image"]
    assert client.get(image["url"], headers=auth("lena")).status_code == 404


# ---------- each service's request and answer, without the network ----------


def _client(handler) -> httpx2.Client:
    return httpx2.Client(transport=httpx2.MockTransport(handler))


def test_cloudflare_sends_the_prompt_and_reads_the_base64_image():
    """Cloudflare FLUX schnell gets the prompt and 4 steps (no size: it refuses one) and answers in base64."""
    sent = []

    def handler(request):
        sent.append((str(request.url), json.loads(request.content)))
        return httpx2.Response(200, json={"result": {"image": base64.b64encode(JPEG).decode()}, "success": True})

    made = Cloudflare("acct", "key", "@cf/black-forest-labs/flux-1-schnell", _client(handler)).make(
        "a cat", 1024, 1024, None)
    assert made.data == JPEG and made.content_type == "image/jpeg" and made.provider == "cloudflare"
    assert sent[0][0].endswith("/accounts/acct/ai/run/@cf/black-forest-labs/flux-1-schnell")
    assert sent[0][1] == {"prompt": "a cat", "steps": 4}


def test_other_cloudflare_models_get_the_size():
    """A Cloudflare model other than FLUX schnell is sent the width and height."""
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, content=PNG, headers={"content-type": "image/png"})

    Cloudflare("acct", "key", "@cf/bytedance/stable-diffusion-xl-lightning", _client(handler)).make("a cat", 1216, 640, None)
    assert sent[0] == {"prompt": "a cat", "steps": 4, "width": 1216, "height": 640}


def test_openrouter_sends_the_old_image_and_reads_the_new_one():
    """OpenRouter gets the image as a data URL with the change, and answers with a data URL."""
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        url = "data:image/png;base64," + base64.b64encode(PNG).decode()
        return httpx2.Response(200, json={"choices": [{"message": {"images": [{"image_url": {"url": url}}]}}]})

    made = OpenRouterImages("openrouter", "google/gemini-3.1-flash-lite-image", "key", _client(handler)).make(
        "Change this image: blue sky", 1216, 640, JPEG)
    assert made.data == PNG
    parts = sent[0]["messages"][0]["content"]
    assert sent[0]["modalities"] == ["image", "text"]
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize("answer", [
    httpx2.Response(402, json={"error": {"message": "needs credit"}}),
    httpx2.Response(200, content=b"<html>not an image</html>", headers={"content-type": "image/png"}),
])
def test_a_refusal_or_a_non_image_is_a_failure(answer):
    """A 402 (no credit) or bytes that aren't an image raise ImageError, so the next service is tried."""
    with pytest.raises(ImageError):
        Pollinations("pollinations", "flux", "", _client(lambda request: answer)).make("a cat", 512, 512, None)


def test_services_without_what_they_need_are_skipped(monkeypatch):
    """No Cloudflare account id or OpenRouter image model: only the services that can run are built, in order."""
    monkeypatch.setattr(images, "settings", replace(
        config.settings, image_providers=["cloudflare", "together", "openrouter", "pollinations"],
        image_keys={"cloudflare": "token", "together": "key", "openrouter": "key", "pollinations": ""},
        image_models={**config.settings.image_models, "openrouter": ""}, cloudflare_account_id=""))
    assert [p.name for p in images.build_providers()] == ["together", "pollinations"]


# ---------- the image critic ----------


def test_a_good_image_passes_the_critic_in_one_round(client, auth, refs):
    """The critic scores the image; all 4+ means it is kept as drawn, with its scores as the critique."""
    piece = a_draft(client, auth, refs)
    service = FakeService("cloudflare")
    use_services(service)
    use_critic(FakeCritic(GOOD))
    critique = make(client, auth, piece["id"]).json()["image"]["critique"]
    assert critique["passed"] is True and critique["score"] == 90 and critique["kept_round"] == 1
    assert len(critique["rounds"]) == 1 and len(service.asked) == 1
    assert critique["asked"].startswith("a marketer at a laptop")


def test_a_weak_image_is_drawn_again_with_the_critics_fixes(client, auth, refs):
    """Below 4 on a point: one redraw with the fix in the prompt, checked again, and the better one is kept."""
    piece = a_draft(client, auth, refs)
    service = FakeService("cloudflare")
    use_services(service)
    use_critic(FakeCritic(WEAK, GOOD, fix=["Use the brand purple"]))
    image = make(client, auth, piece["id"]).json()["image"]
    critique = image["critique"]
    assert [r["passed"] for r in critique["rounds"]] == [False, True] and critique["kept_round"] == 2
    assert "Use the brand purple" in service.asked[1][0] and "Fix: Use the brand purple" in image["prompt"]


def test_a_worse_redraw_keeps_the_first_image(client, auth, refs):
    """If the second drawing scores lower, the first one is kept."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    use_critic(FakeCritic(WEAK, {**WEAK, "clean": 1}))
    critique = make(client, auth, piece["id"]).json()["image"]["critique"]
    assert critique["kept_round"] == 1 and critique["passed"] is False and critique["fix"] == ["Use the brand purple"]


def test_no_vision_model_answering_keeps_the_image_unchecked(client, auth, refs):
    """The critic never blocks: the image is kept and marked as not checked."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    use_critic(FakeCritic(None))
    critique = make(client, auth, piece["id"]).json()["image"]["critique"]
    assert critique["checked"] is False and "wasn't checked" in critique["notes"]


def test_a_keyless_pollinations_watermark_alone_isnt_redrawn(client, auth, refs):
    """A redraw can't remove keyless Pollinations' watermark, so failing only 'no text' isn't redrawn."""
    piece = a_draft(client, auth, refs)
    service = FakeService("pollinations")
    use_services(service)
    use_critic(FakeCritic({**GOOD, "no_text": 2}))
    critique = make(client, auth, piece["id"]).json()["image"]["critique"]
    assert len(service.asked) == 1 and "watermark" in critique["notes"]


def test_a_change_is_scored_on_whether_it_was_made(client, auth, refs):
    """For a change, the critic is told the change, so it can score it."""
    piece = a_draft(client, auth, refs)
    use_services(FakeService("cloudflare"))
    critic = FakeCritic(GOOD, {**GOOD, "follows_change": 5})
    use_critic(critic)
    first = make(client, auth, piece["id"]).json()["image"]
    make(client, auth, piece["id"], description="", change_of=first["id"], change="add a coffee cup")
    assert critic.seen[1][1] == "add a coffee cup"
    assert "follows_change" in image_critic.rubric_for("add a coffee cup")


def test_the_critic_reads_a_vision_models_json_and_logs_the_call(db, refs):
    """The real critic sends the image as a data URL, reads the scores, logs the call and uses a generation."""
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        answer = json.dumps({"scores": GOOD, "fix": []})
        return httpx2.Response(200, json={"choices": [{"message": {"content": f"Here you go: {answer}"}}]})

    workspace = db.get(Workspace, refs.workspaces["vibe"])
    used = workspace.generations_used
    critic = ImageCritic(["vision-model"], "key", _client(handler))
    verdict = critic.review(db, workspace, MadeImage(PNG, "image/png", "cloudflare", "flux"), asked="a cat",
                            palette=["#6D4AFF"], channel="linkedin")
    assert verdict.scores == GOOD and verdict.passed and workspace.generations_used == used + 1
    image_part = sent[0]["messages"][0]["content"][1]
    assert image_part["image_url"]["url"].startswith("data:image/png;base64,")
    db.flush()
    assert db.scalars(select(LLMCall).where(LLMCall.purpose == "image_critic")).one().success


@pytest.mark.parametrize("scores", [
    {"matches_post": 5},  # a point missing
    {**GOOD, "clean": 9},  # out of range
    {**GOOD, "clean": True},  # not a number
])
def test_a_critic_answer_without_usable_scores_tries_the_next_model(db, refs, scores):
    """Bad scores count as a failure; with no other model, the image goes unchecked (None)."""
    answer = json.dumps({"scores": scores})
    client = _client(lambda request: httpx2.Response(200, json={"choices": [{"message": {"content": answer}}]}))
    critic = ImageCritic(["vision-model"], "key", client)
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    assert critic.review(db, workspace, MadeImage(PNG, "image/png", "x", "y"), asked="a cat", palette=[],
                         channel="linkedin") is None


def test_a_redraw_no_service_can_make_keeps_the_first_image_and_says_so(client, auth, refs):
    """The critic asks for a redraw, the services refuse (e.g. a rate limit): image 1 is kept, with a note."""
    piece = a_draft(client, auth, refs)
    answers = iter([PNG, None])

    class OnceService(FakeService):
        def make(self, prompt, width, height, base):
            self._data = next(answers)
            return super().make(prompt, width, height, base)

    use_services(OnceService("cloudflare"))
    use_critic(FakeCritic(WEAK))
    res = make(client, auth, piece["id"])
    critique = res.json()["image"]["critique"]
    assert res.status_code == 200 and critique["kept_round"] == 1 and "no image service" in critique["notes"]


# ---------- a description refused as unsafe ----------


class RefusingService(FakeService):
    """A service that refuses every description as unsafe content, like Cloudflare's NSFW filter."""

    def make(self, prompt, width, height, base):
        self.asked.append((prompt, (width, height), base))
        raise ContentRefused(f"{self.name} answered 400: Input prompt contains NSFW content")


def test_a_refused_description_stops_and_no_other_service_is_asked(client, auth, refs):
    """422 saying why; the next, possibly less strict, service is never asked, and no image is saved."""
    piece = a_draft(client, auth, refs)
    backup = FakeService("pollinations")
    use_services(RefusingService("cloudflare"), backup)
    res = make(client, auth, piece["id"])
    assert res.status_code == 422 and "unsafe content" in res.json()["detail"]
    assert backup.asked == []
    post = client.get(f"/api/v1/review/posts/{piece['id']}", headers=auth("creator")).json()
    assert post["image"] is None


@pytest.mark.parametrize("body, refusal", [
    ({"errors": [{"message": "AiError: Input prompt contains NSFW content.", "code": 8007}]}, True),
    ({"errors": [{"message": "Invalid input: steps must be at most 8"}]}, False),
])
def test_cloudflares_safety_refusal_is_told_apart_from_other_errors(body, refusal):
    """A 400 for NSFW content raises ContentRefused; any other 400 is an ordinary failure, so the next is tried."""
    service = Cloudflare("acct", "key", "@cf/black-forest-labs/flux-1-schnell",
                         _client(lambda request: httpx2.Response(400, json=body)))
    with pytest.raises(ImageError) as caught:
        service.make("a cat", 1024, 1024, None)
    assert isinstance(caught.value, ContentRefused) is refusal


# ---------- errors the browser can read ----------


def _crash(error: Exception):
    def save(data, content_type):
        raise error
    return save


def test_a_file_store_failure_is_503_with_cors_headers(client, auth, refs, monkeypatch):
    """When R2 refuses to keep a new image, the browser gets a readable 503 naming R2, not a "Network Error"."""
    use_services(FakeService("cloudflare"))
    piece = a_draft(client, auth, refs)
    monkeypatch.setattr(images, "save", _crash(FileStoreError("Cloudflare R2 refused PUT post-images/x.png (403)")))
    origin = config.settings.cors_origins[0]
    res = client.post(f"{PIECES}/{piece['id']}/images/ai", json={"description": "a marketer at a laptop"},
                      headers={**auth("creator"), "Origin": origin})
    assert res.status_code == 503
    assert "Cloudflare R2 refused" in res.json()["detail"]
    assert res.headers["access-control-allow-origin"] == origin


def test_any_other_crash_is_a_readable_500_with_cors_headers(client, auth, refs, monkeypatch):
    """An error no route expected becomes a JSON 500 the website can show, with CORS headers."""
    use_services(FakeService("cloudflare"))
    piece = a_draft(client, auth, refs)
    monkeypatch.setattr(images, "save", _crash(RuntimeError("disk on fire")))
    origin = config.settings.cors_origins[0]
    res = client.post(f"{PIECES}/{piece['id']}/images/ai", json={"description": "a marketer at a laptop"},
                      headers={**auth("creator"), "Origin": origin})
    assert res.status_code == 500
    assert res.json()["detail"] == CRASHED
    assert "disk on fire" not in res.text  # the details stay in the server log
    assert res.headers["access-control-allow-origin"] == origin
