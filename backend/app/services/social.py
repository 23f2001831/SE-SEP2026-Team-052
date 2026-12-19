"""Posting to real social networks: Bluesky, Mastodon, LinkedIn, Facebook and Instagram.

Each network has two small functions: a check that proves the saved login works (it returns the account's
name), and a post that publishes the text, with the post's image if it has one, and returns a link to the
live post. Every call goes through client(), so the tests swap in a fake network.

What each network needs, saved on the Integrations page:
- Bluesky:  the account handle (alex.bsky.social) and an app password (Bluesky: Settings > Privacy and
            security > App passwords). The server is https://bsky.social unless the account lives elsewhere.
- Mastodon: the server URL (https://mastodon.social) and an access token with write:statuses and write:media
            (Mastodon: Preferences > Development > New application).
- LinkedIn: the organization id (the number in the company page's admin URL) and an access token with
            w_organization_social, which needs LinkedIn's Community Management API approval.
- Facebook: the Page id and a Page access token with pages_manage_posts (from a Meta developer app).

- Instagram: the Instagram account id and an access token with instagram_content_publish, for a business or
            creator account. A token from Instagram login (starts "IG") goes to graph.instagram.com; a Page
            token from Facebook login goes to graph.facebook.com. Instagram won't take the image itself: it
            downloads it from a link, so PUBLIC_BASE_URL must be an address the internet can reach.
"""

from __future__ import annotations

import io
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx2

from app.core.config import settings
from app.models import WorkspaceIntegration
from app.services import images

LIVE = ("bluesky", "mastodon", "linkedin", "facebook", "instagram")  # the networks we post to for real
NAMES = {"bluesky": "Bluesky", "mastodon": "Mastodon", "linkedin": "LinkedIn", "facebook": "Facebook",
         "instagram": "Instagram"}
BLUESKY_SERVER = "https://bsky.social"
LIMITS = {"bluesky": 300, "mastodon": 500, "linkedin": 3000, "facebook": 63206, "instagram": 2200}  # characters per post
BLUESKY_IMAGE_BYTES = 1_000_000  # Bluesky refuses bigger images

# What each network needs before it can post: (field on the integration, how to name it to the person)
NEEDS = {
    "bluesky": [("handle", "the account handle"), ("api_key", "an app password")],
    "mastodon": [("endpoint_url", "the server URL"), ("api_key", "an access token")],
    "linkedin": [("account_id", "the organization id"), ("api_key", "an access token")],
    "facebook": [("account_id", "the Page id"), ("api_key", "a Page access token")],
    "instagram": [("account_id", "the Instagram account id"), ("api_key", "an access token")],
}
PUBLIC_ADDRESS = "a public address for the API (PUBLIC_BASE_URL in backend/.env)"


class SocialError(Exception):
    """The network refused or couldn't be reached; the message says why, in plain words."""


@dataclass
class Picture:
    data: bytes
    content_type: str
    alt: str = ""


@dataclass
class Posted:
    url: str | None
    post_id: str
    note: str = ""  # anything the person should know, e.g. "shortened to 300 characters"


def is_live(row: WorkspaceIntegration) -> bool:
    """A network we support, with a login saved: its posts go out for real instead of to the simulator."""
    return row.platform in LIVE and bool(row.api_key)


def missing(row: WorkspaceIntegration) -> str:
    """What still has to be filled in before this network can post ("" when nothing is missing)."""
    gaps = [label for field, label in NEEDS.get(row.platform, []) if not getattr(row, field).strip()]
    if row.platform == "instagram" and not settings.public_base_url:
        gaps.append(PUBLIC_ADDRESS)
    return f"Add {' and '.join(gaps)}" if gaps else ""


def client() -> httpx2.Client:
    return httpx2.Client(timeout=settings.social_timeout_seconds)


def check(row: WorkspaceIntegration) -> str:
    """Sign in with the saved login and return the account's name; raises SocialError if it doesn't work."""
    with client() as http:
        return CHECKS[row.platform](http, row)


def post(row: WorkspaceIntegration, text: str, picture: Picture | None = None) -> Posted:
    """Publish the text (and picture) to the network; raises SocialError if the network refuses."""
    text, note = _shorten(text, LIMITS[row.platform])
    with client() as http:
        posted = POSTS[row.platform](http, row, text, picture)
    posted.note = "; ".join(n for n in (note, posted.note) if n)
    return posted


# ---------- shared helpers ----------


def _send(http: httpx2.Client, method: str, url: str, network: str, **kwargs) -> httpx2.Response:
    try:
        res = http.request(method, url, **kwargs)
    except httpx2.HTTPError as exc:
        raise SocialError(f"Couldn't reach {network} ({type(exc).__name__})") from exc
    if res.status_code >= 400:
        raise SocialError(f"{network} refused it ({res.status_code}): {_reason(res)}")
    return res


def _reason(res: httpx2.Response) -> str:
    """The network's own explanation, from whichever field it uses."""
    try:
        body = res.json()
    except ValueError:
        return res.text[:200] or "no details"
    if isinstance(body, dict):
        for key in ("message", "error_description", "error"):
            value = body.get(key)
            if isinstance(value, dict):  # Facebook: {"error": {"message": ...}}
                value = value.get("message")
            if isinstance(value, str) and value:
                return value[:200]
    return str(body)[:200]


def _shorten(text: str, limit: int) -> tuple[str, str]:
    if len(text) <= limit:
        return text, ""
    return text[: limit - 1].rstrip() + "…", f"shortened to {limit} characters for this network"


def _extension(content_type: str) -> str:
    return {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(content_type, ".png")


# ---------- Bluesky ----------


def _bluesky_session(http: httpx2.Client, row: WorkspaceIntegration) -> tuple[str, str, str, dict]:
    server = (row.endpoint_url or BLUESKY_SERVER).rstrip("/")
    data = _send(http, "POST", f"{server}/xrpc/com.atproto.server.createSession", "Bluesky",
                 json={"identifier": row.handle.strip().lstrip("@"), "password": row.api_key}).json()
    return server, data["did"], data["handle"], {"Authorization": f"Bearer {data['accessJwt']}"}


def _bluesky_check(http: httpx2.Client, row: WorkspaceIntegration) -> str:
    return "@" + _bluesky_session(http, row)[2]


def _facets(text: str) -> list[dict]:
    """Make hashtags and links clickable: Bluesky marks them by byte position, not character position."""
    facets = []
    patterns = ((r"(?<!\w)#(\w+)", "tag"), (r"https?://\S+", "link"))
    for pattern, kind in patterns:
        for match in re.finditer(pattern, text):
            start = len(text[: match.start()].encode())
            end = start + len(match.group(0).encode())
            feature = ({"$type": "app.bsky.richtext.facet#tag", "tag": match.group(1)} if kind == "tag"
                       else {"$type": "app.bsky.richtext.facet#link", "uri": match.group(0)})
            facets.append({"index": {"byteStart": start, "byteEnd": end}, "features": [feature]})
    return facets


def _bluesky_post(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    server, did, handle, auth = _bluesky_session(http, row)
    record: dict = {"$type": "app.bsky.feed.post", "text": text,
                    "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
    if facets := _facets(text):
        record["facets"] = facets
    note = ""
    if picture and len(picture.data) > BLUESKY_IMAGE_BYTES:
        note = "image left out: Bluesky takes images up to 1 MB"
    elif picture:
        blob = _send(http, "POST", f"{server}/xrpc/com.atproto.repo.uploadBlob", "Bluesky", content=picture.data,
                     headers={**auth, "Content-Type": picture.content_type}).json()["blob"]
        record["embed"] = {"$type": "app.bsky.embed.images", "images": [{"alt": picture.alt, "image": blob}]}
    uri = _send(http, "POST", f"{server}/xrpc/com.atproto.repo.createRecord", "Bluesky", headers=auth,
                json={"repo": did, "collection": "app.bsky.feed.post", "record": record}).json()["uri"]
    return Posted(url=f"https://bsky.app/profile/{handle}/post/{uri.rsplit('/', 1)[-1]}", post_id=uri, note=note)


# ---------- Mastodon ----------


def _mastodon_auth(row: WorkspaceIntegration) -> tuple[str, dict]:
    return row.endpoint_url.rstrip("/"), {"Authorization": f"Bearer {row.api_key}"}


def _mastodon_check(http: httpx2.Client, row: WorkspaceIntegration) -> str:
    server, auth = _mastodon_auth(row)
    return "@" + _send(http, "GET", f"{server}/api/v1/accounts/verify_credentials", "Mastodon", headers=auth).json()["acct"]


def _mastodon_post(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    server, auth = _mastodon_auth(row)
    status: dict = {"status": text, "visibility": "public"}
    if picture:
        media = _send(http, "POST", f"{server}/api/v2/media", "Mastodon", headers=auth,
                      files={"file": ("post" + _extension(picture.content_type), picture.data, picture.content_type)},
                      data={"description": picture.alt}).json()
        status["media_ids"] = [media["id"]]
    data = _send(http, "POST", f"{server}/api/v1/statuses", "Mastodon", headers=auth, json=status).json()
    return Posted(url=data.get("url"), post_id=str(data["id"]))


# ---------- LinkedIn ----------

LINKEDIN = "https://api.linkedin.com/rest"
LINKEDIN_RESERVED = re.compile(r"([\\|{}@\[\]()<>#*_~])")


def _linkedin_headers(row: WorkspaceIntegration) -> dict:
    return {"Authorization": f"Bearer {row.api_key}", "LinkedIn-Version": settings.linkedin_api_version,
            "X-Restli-Protocol-Version": "2.0.0"}


def _linkedin_org(row: WorkspaceIntegration) -> str:
    """The organization's number, whether the person pasted 12345 or urn:li:organization:12345."""
    return row.account_id.strip().rsplit(":", 1)[-1]


def _linkedin_text(text: str) -> str:
    """LinkedIn reads ( ) [ ] @ # and friends as markup, so escape them, then turn #word back into a hashtag."""
    escaped = LINKEDIN_RESERVED.sub(r"\\\1", text)
    return re.sub(r"\\#(\w+)", r"{hashtag|\\#|\1}", escaped)


def _linkedin_check(http: httpx2.Client, row: WorkspaceIntegration) -> str:
    org = _send(http, "GET", f"{LINKEDIN}/organizations/{_linkedin_org(row)}", "LinkedIn",
                headers=_linkedin_headers(row)).json()
    return org.get("localizedName") or f"organization {_linkedin_org(row)}"


def _linkedin_post(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    headers = _linkedin_headers(row)
    author = f"urn:li:organization:{_linkedin_org(row)}"
    body: dict = {
        "author": author,
        "commentary": _linkedin_text(text),
        "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "lifecycleState": "PUBLISHED",
        "isReshareDisabledByAuthor": False,
    }
    if picture:  # an image is uploaded first, then the post points at it
        upload = _send(http, "POST", f"{LINKEDIN}/images?action=initializeUpload", "LinkedIn", headers=headers,
                       json={"initializeUploadRequest": {"owner": author}}).json()["value"]
        _send(http, "PUT", upload["uploadUrl"], "LinkedIn", content=picture.data,
              headers={"Authorization": headers["Authorization"], "Content-Type": picture.content_type})
        body["content"] = {"media": {"id": upload["image"], "altText": picture.alt}}
    res = _send(http, "POST", f"{LINKEDIN}/posts", "LinkedIn", headers=headers, json=body)
    urn = res.headers.get("x-restli-id", "")
    return Posted(url=f"https://www.linkedin.com/feed/update/{urn}/" if urn else None, post_id=urn)


# ---------- Facebook ----------


def _graph() -> str:
    return f"https://graph.facebook.com/{settings.facebook_graph_version}"


def _facebook_check(http: httpx2.Client, row: WorkspaceIntegration) -> str:
    # A Page token speaks as the Page, so "me" is the Page itself. Anything else is a personal (user) token,
    # which Facebook refuses for posting ("publish_actions ... deprecated").
    me = _send(http, "GET", f"{_graph()}/me", "Facebook", params={"fields": "id,name", "access_token": row.api_key}).json()
    if str(me.get("id")) != row.account_id.strip():
        raise SocialError(
            f"That token belongs to {me.get('name') or 'someone else'}, not to Page {row.account_id.strip()}. "
            "Use the Page's own token: run me/accounts in the Graph API Explorer and copy the access_token next to your Page."
        )
    return me.get("name") or f"Page {row.account_id}"


PERSONAL_TOKEN = ("Facebook refused a personal (user) token. Use the Page's own token: in the Graph API Explorer "
                  "set 'User or Page' to your Page and copy the token it shows.")


def _facebook_post(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    try:
        return _facebook_send(http, row, text, picture)
    except SocialError as error:  # Facebook's words for "that's a user token" mention a long-gone permission
        if "publish_actions" in str(error):
            raise SocialError(PERSONAL_TOKEN) from error
        raise


def _facebook_send(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    page = row.account_id.strip()
    form = {"message": text, "access_token": row.api_key}
    if picture:  # a photo post: the text becomes its caption
        data = _send(http, "POST", f"{_graph()}/{page}/photos", "Facebook", data=form,
                     files={"source": ("post" + _extension(picture.content_type), picture.data, picture.content_type)}).json()
        post_id = data.get("post_id") or data["id"]
    else:
        post_id = _send(http, "POST", f"{_graph()}/{page}/feed", "Facebook", data=form).json()["id"]
    return Posted(url=f"https://www.facebook.com/{post_id}", post_id=str(post_id))


# ---------- Instagram ----------

INSTAGRAM_RATIO = (4 / 5, 1.91)  # Instagram refuses images narrower than 4:5 or wider than 1.91:1
INSTAGRAM_READY_TRIES = 10  # the uploaded image is checked once a second until Instagram has fetched it


def _instagram_graph(row: WorkspaceIntegration) -> str:
    """Instagram-login tokens start with IG and use graph.instagram.com; Facebook Page tokens use Facebook's."""
    if row.api_key.startswith("IG"):
        return f"https://graph.instagram.com/{settings.facebook_graph_version}"
    return _graph()


def _instagram_check(http: httpx2.Client, row: WorkspaceIntegration) -> str:
    account = _send(http, "GET", f"{_instagram_graph(row)}/{row.account_id.strip()}", "Instagram",
                    params={"fields": "username", "access_token": row.api_key}).json()
    return "@" + account.get("username", row.account_id)


def _jpeg(data: bytes) -> bytes:
    """Instagram only takes JPEGs: flatten any transparency onto white and pad the image into a shape it allows."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as source:
        picture = source.convert("RGBA")
    width, height = picture.size
    low, high = INSTAGRAM_RATIO
    if width / height < low:  # too tall: widen it
        width = round(height * low)
    elif width / height > high:  # too wide: make it taller
        height = round(width / high)
    canvas = Image.new("RGB", (width, height), "white")
    canvas.paste(picture, ((width - picture.width) // 2, (height - picture.height) // 2), picture)
    out = io.BytesIO()
    canvas.save(out, "JPEG", quality=90)
    return out.getvalue()


def _instagram_post(http: httpx2.Client, row: WorkspaceIntegration, text: str, picture: Picture | None) -> Posted:
    if picture is None:
        raise SocialError("Instagram posts need an image: pick one for the post first")
    if not settings.public_base_url:
        raise SocialError(f"Instagram downloads the image from a link: add {PUBLIC_ADDRESS}")
    graph, account, token = _instagram_graph(row), row.account_id.strip(), row.api_key
    key = images.save(_jpeg(picture.data), "image/jpeg")  # a copy Instagram can fetch, removed afterwards
    try:
        container = _send(http, "POST", f"{graph}/{account}/media", "Instagram", data={
            "image_url": images.public_url(key), "caption": text, "alt_text": picture.alt, "access_token": token,
        }).json()["id"]
        _instagram_wait(http, graph, container, token)
        media = _send(http, "POST", f"{graph}/{account}/media_publish", "Instagram",
                      data={"creation_id": container, "access_token": token}).json()["id"]
    finally:
        images.delete(key)
    link = _send(http, "GET", f"{graph}/{media}", "Instagram",
                 params={"fields": "permalink", "access_token": token}).json().get("permalink")
    return Posted(url=link, post_id=str(media))


def _instagram_wait(http: httpx2.Client, graph: str, container: str, token: str) -> None:
    """Instagram fetches the image in the background; publishing before it's done fails."""
    for _ in range(INSTAGRAM_READY_TRIES):
        status = _send(http, "GET", f"{graph}/{container}", "Instagram",
                       params={"fields": "status_code", "access_token": token}).json().get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise SocialError("Instagram couldn't fetch the image: check that PUBLIC_BASE_URL reaches this API")
        time.sleep(1)
    raise SocialError("Instagram took too long to fetch the image; try again")


CHECKS = {"bluesky": _bluesky_check, "mastodon": _mastodon_check, "linkedin": _linkedin_check,
          "facebook": _facebook_check, "instagram": _instagram_check}
POSTS = {"bluesky": _bluesky_post, "mastodon": _mastodon_post, "linkedin": _linkedin_post,
         "facebook": _facebook_post, "instagram": _instagram_post}
