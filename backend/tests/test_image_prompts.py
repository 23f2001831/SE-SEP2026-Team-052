"""Image prompts for free models: colours by name, room for a headline, a small copy for the critic, and ideas."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from sqlalchemy import select

from app.main import app
from app.models import LLMCall, Workspace
from app.services import images
from app.services.images import MadeImage
from app.services.llm import LLMRouter, get_llm
from tests.test_generation import use_model
from tests.test_images import FakeService, a_draft, make, use_services

PIECES = "/api/v1/pieces"


@pytest.fixture(autouse=True)
def offline_llm():
    """Offline unless a test gives a model; no test here reaches the network."""
    app.dependency_overrides[get_llm] = lambda: LLMRouter(providers=[])
    yield
    app.dependency_overrides.pop(get_llm, None)


def ideas(client, auth, piece_id, who="creator"):
    return client.post(f"{PIECES}/{piece_id}/images/ideas", headers=auth(who))


# ---------- the prompt ----------


@pytest.mark.parametrize("code, name", [
    ("#7C5CFF", "violet"), ("#C8F23A", "lime green"), ("#FF5A1F", "orange"), ("#1E2A78", "dark blue"),
    ("#FFD6E0", "pink"), ("#14B8A6", "teal"), ("#111111", "black"), ("#F5F0E8", "white"), ("#808080", "grey"),
])
def test_brand_colours_get_names_an_image_model_understands(code, name):
    """A colour code becomes a plain colour word; greys and near-whites are named as such, not by their hue."""
    assert images.colour_name(code) == name


def test_a_colour_that_isnt_a_code_is_left_out():
    """Something that isn't #RRGGBB gives no name, and repeated names are listed once."""
    assert images.colour_name("purple-ish") is None
    assert images.colour_names(["#7C5CFF", "#6D4AFF", "oops"]) == ["violet"]


def test_the_prompt_puts_the_description_first_then_layout_style_and_named_colours():
    """Most important first: the description, where the empty space goes for the shape, the style, the colours in
    words (no codes), and clean surfaces said positively (no "no text", which can make text appear)."""
    prompt = images.build_prompt("A student with a coffee cup on campus steps.", "photo", ["#7C5CFF", "#C8F23A"],
                                 "instagram")
    assert prompt.startswith("A student with a coffee cup on campus steps. Square frame")
    assert images.STYLES["photo"] in prompt and "violet and lime green" in prompt
    assert "#" not in prompt and "No text" not in prompt and "Clean, unmarked surfaces" in prompt


def test_wide_channels_leave_the_left_side_open():
    """LinkedIn, Facebook and the blog get a wide layout with space on the left; Instagram's is square."""
    for channel in ("linkedin", "facebook", "blog"):
        assert "plain open space on the left" in images.build_prompt("A cat", "photo", [], channel)
    assert "Colour accents" not in images.build_prompt("A cat", "photo", [], "linkedin")  # no palette, no colours


def test_a_made_image_is_asked_with_the_new_prompt(client, auth, refs):
    """Making an AI image sends the service the description, the LinkedIn layout and the brand colours in words."""
    piece = a_draft(client, auth, refs)
    service = FakeService("cloudflare")
    use_services(service)
    make(client, auth, piece["id"], style="3d")
    prompt = service.asked[0][0]
    assert prompt.startswith("a marketer at a laptop. Wide frame") and "Colour accents of" in prompt
    assert "#" not in prompt


# ---------- the small copy for the critic ----------


def _png(width: int, height: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), (124, 92, 255)).save(out, "PNG")
    return out.getvalue()


def test_the_critic_gets_a_512_px_copy():
    """A 1216x640 image is sent as a JPEG 512 px wide, keeping its shape."""
    small = images.small_copy(MadeImage(_png(1216, 640), "image/png", "cloudflare", "flux"))
    with Image.open(io.BytesIO(small.data)) as picture:
        assert picture.size == (512, 269) and picture.format == "JPEG"
    assert small.content_type == "image/jpeg" and small.provider == "cloudflare"


def test_a_small_or_unreadable_image_is_sent_as_it_is():
    """An image already 512 px or less, or bytes that aren't a picture, aren't changed."""
    tiny = MadeImage(_png(300, 200), "image/png", "x", "y")
    broken = MadeImage(b"\x89PNG not really", "image/png", "x", "y")
    assert images.small_copy(tiny) is tiny and images.small_copy(broken) is broken


def test_the_vision_model_is_shown_the_small_copy(db, refs):
    """The real critic puts the 512 px JPEG in its request, not the full image."""
    import base64
    import json

    import httpx2

    from app.services.image_critic import ImageCritic
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        scores = {"matches_post": 5, "brand_colours": 5, "no_text": 5, "clean": 5}
        return httpx2.Response(200, json={"choices": [{"message": {"content": json.dumps({"scores": scores})}}]})

    critic = ImageCritic(["vision"], "key", httpx2.Client(transport=httpx2.MockTransport(handler)))
    workspace = db.get(Workspace, refs.workspaces["vibe"])
    critic.review(db, workspace, MadeImage(_png(1024, 1024), "image/png", "c", "m"), asked="a cat",
                  palette=["#7C5CFF"], channel="instagram")
    content = sent[0]["messages"][0]["content"]
    url = content[1]["image_url"]["url"]
    assert url.startswith("data:image/jpeg;base64,")
    with Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as picture:
        assert picture.size == (512, 512)
    assert "violet" in content[0]["text"] and "#7C5CFF" not in content[0]["text"]  # the colours in words


# ---------- suggest from post ----------


def test_ideas_come_from_the_post_in_three_angles(client, db, auth, refs):
    """A model's three ideas come back in the order people, product, idea; the post's text is in the prompt; one
    generation is used and the call is logged as image_ideas."""
    piece = a_draft(client, auth, refs)
    db.expire_all()  # the draft was made in another session
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    calls: list = []
    use_model([{"ideas": [{"angle": "idea", "description": "A paper plane over a city"},
                          {"angle": "people", "description": "A student zipping up a jacket at a bus stop"},
                          {"angle": "product", "description": "The jacket on a hanger, morning light"}]}], calls)
    res = ideas(client, auth, piece["id"])
    assert res.status_code == 200
    body = res.json()
    assert [i["angle"] for i in body["ideas"]] == ["people", "product", "idea"] and body["notice"] is None
    assert body["ideas"][0]["description"] == "A student zipping up a jacket at a bus stop."
    assert piece["body"][:30] in calls[0]["messages"][1]["content"]
    db.expire_all()
    assert db.get(Workspace, refs.workspaces["vibe"]).generations_used == used + 1
    assert db.scalars(select(LLMCall.purpose).where(LLMCall.purpose == "image_ideas")).all() == ["image_ideas"]


def test_long_or_odd_ideas_are_cleaned(client, auth, refs):
    """An idea is cut to 40 words; unknown angles, empty descriptions and repeats are dropped."""
    piece = a_draft(client, auth, refs)
    use_model([{"ideas": [{"angle": "people", "description": "word " * 60},
                          {"angle": "people", "description": "A second people idea"},
                          {"angle": "mood", "description": "Not an angle"},
                          {"angle": "product", "description": "  "}]}])
    got = ideas(client, auth, piece["id"]).json()["ideas"]
    assert [i["angle"] for i in got] == ["people"] and len(got[0]["description"].split()) == 40


def test_without_a_model_one_idea_is_built_from_the_brief(client, db, auth, refs):
    """Offline: one idea from the audience and the offer, a notice saying why, and no generation used."""
    piece = a_draft(client, auth, refs)
    db.expire_all()  # the draft was made in another session
    used = db.get(Workspace, refs.workspaces["vibe"]).generations_used
    body = ideas(client, auth, piece["id"]).json()
    assert len(body["ideas"]) == 1 and "Students in cold cities" in body["ideas"][0]["description"]
    assert "15% off" in body["ideas"][0]["description"] and "No AI model answered" in body["notice"]
    db.expire_all()
    assert db.get(Workspace, refs.workspaces["vibe"]).generations_used == used


def test_an_unreadable_answer_still_gives_the_brief_idea(client, auth, refs):
    """A model answer with no ideas gives the brief's idea and says the answer couldn't be read."""
    piece = a_draft(client, auth, refs)
    use_model([{"something": "else"}])
    body = ideas(client, auth, piece["id"]).json()
    assert len(body["ideas"]) == 1 and "couldn't be read" in body["notice"]


@pytest.mark.parametrize("who, status", [("approver", 403), ("omar", 404)])
def test_only_who_can_change_the_post_asks_for_ideas(client, auth, refs, who, status):
    """403 for the Approver; 404 for someone in another workspace."""
    piece = a_draft(client, auth, refs)
    assert ideas(client, auth, piece["id"], who).status_code == status
