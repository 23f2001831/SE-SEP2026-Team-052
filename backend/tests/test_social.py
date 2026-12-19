"""Posting to real networks (Bluesky, Mastodon, LinkedIn, Facebook, Instagram) through a fake network."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from PIL import Image

from app.core.config import settings
from app.models import ContentPiece, PostImage, WorkspaceIntegration
from app.services import images, social

PNG = b"\x89PNG\r\n\x1a\n-fake-image-bytes"


class FakeNetwork:
    """Answers each request from a list of (method, url fragment, response); keeps every request it got."""

    def __init__(self, *answers: tuple[str, str, httpx2.Response]):
        self.answers = list(answers)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        for method, fragment, response in self.answers:
            if request.method == method and fragment in str(request.url):
                return response
        return httpx2.Response(404, json={"message": f"unexpected {request.method} {request.url}"})

    def sent(self, fragment: str) -> httpx2.Request:
        return next(r for r in self.requests if fragment in str(r.url))


@pytest.fixture
def network(monkeypatch):
    """Route every social call through a FakeNetwork the test fills in."""
    holder: dict = {}

    def use(*answers):
        fake = FakeNetwork(*answers)
        holder["fake"] = fake
        return fake

    monkeypatch.setattr(social, "client", lambda: httpx2.Client(transport=httpx2.MockTransport(lambda r: holder["fake"](r))))
    return use


def row(platform: str, **fields) -> WorkspaceIntegration:
    base = {"handle": "", "endpoint_url": "", "account_id": "", "api_key": ""}
    return WorkspaceIntegration(platform=platform, name=platform, **{**base, **fields})


BLUESKY_SESSION = ("POST", "createSession", httpx2.Response(200, json={
    "did": "did:plc:abc", "handle": "vibe.bsky.social", "accessJwt": "jwt-1"}))


def test_bluesky_post_uploads_the_image_and_makes_hashtags_clickable(network):
    """A Bluesky post signs in, uploads the image, and marks hashtags by byte position (so emoji before them count)."""
    fake = network(
        BLUESKY_SESSION,
        ("POST", "uploadBlob", httpx2.Response(200, json={"blob": {"$type": "blob", "ref": {"$link": "bafy"}}})),
        ("POST", "createRecord", httpx2.Response(200, json={"uri": "at://did:plc:abc/app.bsky.feed.post/3kxyz"})),
    )
    text = "☔ Drops Friday #monsoon"
    posted = social.post(row("bluesky", handle="@vibe.bsky.social", api_key="app-pass"), text,
                         social.Picture(PNG, "image/png", alt="rain jacket"))

    assert posted.url == "https://bsky.app/profile/vibe.bsky.social/post/3kxyz"
    assert json.loads(fake.sent("createSession").content) == {"identifier": "vibe.bsky.social", "password": "app-pass"}
    upload = fake.sent("uploadBlob")
    assert upload.content == PNG and upload.headers["Authorization"] == "Bearer jwt-1"
    record = json.loads(fake.sent("createRecord").content)["record"]
    assert record["embed"]["images"][0]["alt"] == "rain jacket"
    tag = record["facets"][0]
    start = len("☔ Drops Friday ".encode())
    assert tag["index"] == {"byteStart": start, "byteEnd": start + len("#monsoon")}
    assert tag["features"][0]["tag"] == "monsoon"


def test_a_long_post_is_shortened_to_the_networks_limit(network):
    """Bluesky takes 300 characters, so a longer post is cut with an ellipsis and the result says so."""
    fake = network(BLUESKY_SESSION, ("POST", "createRecord", httpx2.Response(200, json={"uri": "at://x/y/z"})))
    posted = social.post(row("bluesky", handle="vibe.bsky.social", api_key="k"), "word " * 100)

    text = json.loads(fake.sent("createRecord").content)["record"]["text"]
    assert len(text) == 300 and text.endswith("…")
    assert "shortened to 300 characters" in posted.note


def test_an_image_over_1mb_is_left_out_of_a_bluesky_post(network):
    """Bluesky refuses images over 1 MB, so the text still goes out and the result says the image was left out."""
    fake = network(BLUESKY_SESSION, ("POST", "createRecord", httpx2.Response(200, json={"uri": "at://x/y/z"})))
    posted = social.post(row("bluesky", handle="v", api_key="k"), "hi", social.Picture(b"x" * 1_000_001, "image/png"))

    assert not any("uploadBlob" in str(r.url) for r in fake.requests)
    assert "image left out" in posted.note


def test_mastodon_post_attaches_the_image_then_publishes(network):
    """A Mastodon post uploads the image to the server first, then publishes the status pointing at it."""
    fake = network(
        ("POST", "/api/v2/media", httpx2.Response(200, json={"id": "m1"})),
        ("POST", "/api/v1/statuses", httpx2.Response(200, json={"id": "111", "url": "https://mastodon.social/@vibe/111"})),
    )
    posted = social.post(row("mastodon", endpoint_url="https://mastodon.social/", api_key="tok"), "Hello",
                         social.Picture(PNG, "image/png"))

    assert posted.url == "https://mastodon.social/@vibe/111"
    assert fake.sent("/api/v2/media").headers["Authorization"] == "Bearer tok"
    assert json.loads(fake.sent("/api/v1/statuses").content) == {"status": "Hello", "visibility": "public", "media_ids": ["m1"]}


def test_linkedin_post_escapes_markup_keeps_hashtags_and_uploads_the_image(network):
    """LinkedIn reads ( ) and @ as markup, so they're escaped; hashtags stay hashtags; the image is uploaded first."""
    fake = network(
        ("POST", "images?action=initializeUpload", httpx2.Response(200, json={"value": {
            "uploadUrl": "https://upload.linkedin.test/abc", "image": "urn:li:image:C1"}})),
        ("PUT", "upload.linkedin.test", httpx2.Response(201)),
        ("POST", "/rest/posts", httpx2.Response(201, headers={"x-restli-id": "urn:li:share:99"})),
    )
    posted = social.post(row("linkedin", account_id="urn:li:organization:42", api_key="tok"),
                         "New drop (free tote) #monsoon", social.Picture(PNG, "image/png"))

    assert posted.url == "https://www.linkedin.com/feed/update/urn:li:share:99/"
    assert fake.sent("upload.linkedin.test").content == PNG
    body = json.loads(fake.sent("/rest/posts").content)
    assert body["author"] == "urn:li:organization:42"
    assert body["commentary"] == r"New drop \(free tote\) {hashtag|\#|monsoon}"
    assert body["content"]["media"]["id"] == "urn:li:image:C1"
    assert fake.sent("/rest/posts").headers["LinkedIn-Version"]


def test_facebook_photo_post_links_to_the_page_post(network):
    """A Facebook post with an image goes to the Page's photos, with the text as its caption."""
    fake = network(("POST", "/12345/photos", httpx2.Response(200, json={"id": "777", "post_id": "12345_777"})))
    posted = social.post(row("facebook", account_id="12345", api_key="page-token"), "Hi", social.Picture(PNG, "image/jpeg"))

    assert posted.url == "https://www.facebook.com/12345_777"
    assert b"page-token" in fake.sent("/12345/photos").content


def test_a_refusal_becomes_a_plain_error_with_the_networks_reason(network):
    """When the network says no, the error carries its own reason, not a stack trace."""
    network(("GET", "/me", httpx2.Response(400, json={"error": {"message": "Invalid OAuth access token"}})))
    with pytest.raises(social.SocialError, match="Facebook refused it \\(400\\): Invalid OAuth access token"):
        social.check(row("facebook", account_id="999", api_key="bad"))


def test_facebook_check_accepts_a_page_token_and_turns_away_a_personal_one(network):
    """Testing Facebook passes only with the Page's own token; a personal token gets told where the right one is."""
    network(("GET", "/me", httpx2.Response(200, json={"id": "12345", "name": "Vibe Studio"})))
    assert social.check(row("facebook", account_id="12345", api_key="page-token")) == "Vibe Studio"

    with pytest.raises(social.SocialError, match="belongs to Vibe Studio, not to Page 999.*me/accounts"):
        social.check(row("facebook", account_id="999", api_key="user-token"))


def test_facebook_post_with_a_personal_token_says_to_use_the_page_token(network):
    """Facebook's 'publish_actions deprecated' refusal becomes a plain hint to use the Page's own token."""
    refusal = {"error": {"message": "(#200) The permission(s) publish_actions are not available."}}
    network(("POST", "/12345/feed", httpx2.Response(403, json=refusal)))
    with pytest.raises(social.SocialError, match="personal \\(user\\) token.*'User or Page'"):
        social.post(row("facebook", account_id="12345", api_key="user-token"), "Hi", None)


def test_missing_says_what_to_fill_in_for_each_network():
    """Each network lists exactly what's missing before it can post for real."""
    assert social.missing(row("bluesky")) == "Add the account handle and an app password"
    assert social.missing(row("mastodon", api_key="t")) == "Add the server URL"
    assert social.missing(row("linkedin", account_id="1", api_key="t")) == ""
    assert social.missing(row("blog")) == ""  # not a live network: nothing to add
    assert social.missing(row("instagram", account_id="1", api_key="t")).startswith("Add a public address")


def test_a_manager_connects_bluesky_and_sends_a_real_test_post(client, auth, network):
    """Saving a Bluesky login switches it to live; testing signs in and connects it; a test post returns its link."""
    before = next(i for i in client.get("/api/v1/integrations", headers=auth("manager")).json() if i["platform"] == "bluesky")
    assert before["mode"] == "simulator" and before["setup_needed"] == "Add the account handle and an app password"

    assert client.put("/api/v1/integrations/bluesky", json={"handle": "x"}, headers=auth("creator")).status_code == 403
    saved = client.put("/api/v1/integrations/bluesky", json={"handle": "@vibe.bsky.social", "api_key": "app-pass"},
                       headers=auth("manager")).json()
    assert saved["mode"] == "live" and saved["setup_needed"] == "" and saved["api_key_hint"] == "••••pass"

    network(BLUESKY_SESSION,
            ("POST", "uploadBlob", httpx2.Response(200, json={"blob": {"ref": "b"}})),
            ("POST", "createRecord", httpx2.Response(200, json={"uri": "at://did:plc:abc/app.bsky.feed.post/3k"})))
    tested = client.post("/api/v1/integrations/bluesky/test", headers=auth("manager")).json()
    assert tested["ok"] is True and tested["message"] == "Signed in to Bluesky as @vibe.bsky.social"
    assert tested["integration"]["connected"] is True

    sent = client.post("/api/v1/integrations/bluesky/test-post", json={"caption": "Hello"}, headers=auth("manager")).json()
    assert sent["ok"] is True and sent["url"] == "https://bsky.app/profile/vibe.bsky.social/post/3k"


def test_testing_a_network_without_its_login_says_what_to_add(client, auth):
    """Testing Mastodon before saving its server and token explains what to add instead of calling anyone."""
    res = client.post("/api/v1/integrations/mastodon/test", headers=auth("manager")).json()
    assert res["ok"] is False
    assert res["message"] == "Add the server URL and an access token; until then Mastodon posts go to the simulator."


def test_publish_now_sends_the_post_and_its_image_to_mastodon(client, db, auth, refs, network, tmp_path, monkeypatch):
    """Publishing a post to a live network sends its text and the image the post uses, and returns the live link."""
    monkeypatch.setattr(images, "directory", lambda: tmp_path)
    piece = db.get(ContentPiece, refs.pieces["stories_linkedin_approved"])
    (tmp_path / "pic.png").write_bytes(PNG)
    picture = PostImage(piece_id=piece.id, number=1, kind="gradient", content_type="image/png",
                        size_bytes=len(PNG), storage_key="pic.png")
    db.add(picture)
    db.flush()
    piece.current_image = picture
    db.commit()
    client.put("/api/v1/integrations/mastodon", headers=auth("manager"),
               json={"endpoint_url": "https://mastodon.social", "api_key": "tok", "connected": True})

    fake = network(
        ("POST", "/api/v2/media", httpx2.Response(200, json={"id": "m1"})),
        ("POST", "/api/v1/statuses", httpx2.Response(200, json={"id": "5", "url": "https://mastodon.social/@vibe/5"})),
    )
    res = client.post("/api/v1/calendar/publish-now", json={"post_id": piece.id, "platforms": ["mastodon"]},
                      headers=auth("manager")).json()

    assert res["success"] is True and res["published_urls"] == ["https://mastodon.social/@vibe/5"]
    assert PNG in fake.sent("/api/v2/media").content
    assert json.loads(fake.sent("/api/v1/statuses").content)["status"] == piece.current_version.body


# ---------- Instagram: it downloads the image from a signed public link ----------


@pytest.fixture
def public_address(monkeypatch, tmp_path):
    """The API is reachable at a public address, and post images live in a temporary folder."""
    with_address = replace(settings, public_base_url="https://vibe.example")
    monkeypatch.setattr(social, "settings", with_address)
    monkeypatch.setattr(images, "settings", with_address)
    monkeypatch.setattr(images, "directory", lambda: tmp_path)
    return tmp_path


def png(width: int, height: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (width, height), (255, 0, 0, 128)).save(out, "PNG")
    return out.getvalue()


def form(request: httpx2.Request) -> dict:
    return {k: v[0] for k, v in parse_qs(request.content.decode()).items()}


INSTAGRAM_ANSWERS = (
    ("POST", "/media_publish", httpx2.Response(200, json={"id": "m1"})),
    ("POST", "/17841/media", httpx2.Response(200, json={"id": "c1"})),
    ("GET", "/c1", httpx2.Response(200, json={"status_code": "FINISHED"})),
    ("GET", "/m1", httpx2.Response(200, json={"permalink": "https://www.instagram.com/p/abc/"})),
)


def test_instagram_post_shares_a_signed_jpeg_link_then_publishes_and_cleans_up(network, public_address):
    """An Instagram post hands over a signed link to a JPEG copy, waits until it's fetched, publishes, then deletes the copy."""
    fake = network(*INSTAGRAM_ANSWERS)
    posted = social.post(row("instagram", account_id="17841", api_key="EAAtoken"), "Drops Friday #monsoon",
                         social.Picture(png(400, 400), "image/png", alt="rain jacket"))

    assert posted.url == "https://www.instagram.com/p/abc/" and posted.post_id == "m1"
    sent = form(fake.sent("/17841/media"))
    assert sent["caption"] == "Drops Friday #monsoon" and sent["alt_text"] == "rain jacket"
    link = urlsplit(sent["image_url"])
    key = link.path.rsplit("/", 1)[-1]
    query = {k: v[0] for k, v in parse_qs(link.query).items()}
    assert link.netloc == "vibe.example" and key.endswith(".jpg")
    assert images.link_is_valid(key, int(query["expires"]), query["sig"])
    assert "graph.facebook.com" in str(fake.sent("/17841/media").url)  # a Facebook Page token
    assert form(fake.sent("/media_publish"))["creation_id"] == "c1"
    assert list(public_address.iterdir()) == []  # the copy is gone once Instagram has it


def test_an_instagram_login_token_goes_to_graph_instagram_com(network, public_address):
    """A token from Instagram login (it starts with IG) is sent to graph.instagram.com, not Facebook's graph."""
    fake = network(*INSTAGRAM_ANSWERS)
    social.post(row("instagram", account_id="17841", api_key="IGQtoken"), "Hi", social.Picture(png(400, 400), "image/png"))
    assert str(fake.sent("/17841/media").url).startswith("https://graph.instagram.com/")


def test_instagram_needs_an_image_and_a_public_address(network):
    """Instagram has no text-only posts, and without a public address it can't fetch the image: both say so plainly."""
    network()
    integration = row("instagram", account_id="17841", api_key="EAAtoken")
    with pytest.raises(social.SocialError, match="need an image"):
        social.post(integration, "Hi")
    with pytest.raises(social.SocialError, match="PUBLIC_BASE_URL"):
        social.post(integration, "Hi", social.Picture(png(400, 400), "image/png"))


def test_a_tall_image_is_padded_into_a_shape_instagram_takes():
    """Instagram refuses images narrower than 4:5, so a tall one is widened with white sides, and saved as JPEG."""
    with Image.open(io.BytesIO(social._jpeg(png(100, 300)))) as picture:
        assert picture.format == "JPEG" and picture.size == (240, 300)


def test_the_public_image_link_works_only_while_signed_and_unexpired(client, public_address):
    """The public image route serves a file only for an exact, unexpired signature; anything else is a 404."""
    key = images.save(png(10, 10), "image/png")
    link = urlsplit(images.public_url(key))
    query = {k: v[0] for k, v in parse_qs(link.query).items()}

    assert client.get(f"{link.path}?{link.query}").status_code == 200
    assert client.get(f"{link.path}?expires={query['expires']}&sig={'0' * 64}").status_code == 404
    expired = 1_000_000
    assert client.get(f"{link.path}?expires={expired}&sig={images._signature(key, expired)}").status_code == 404
