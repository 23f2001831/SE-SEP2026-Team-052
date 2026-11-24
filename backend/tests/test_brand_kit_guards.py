"""Brand-kit edge cases found in review: unsafe SVGs, logo limits, blank text and who may write (US3, US10, US12)."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest
from sqlalchemy import func, select

from app.api.v1 import brand_kits
from app.core import config
from app.models import BrandLogo
from app.services import logo_store

KITS = "/api/v1/brand-kits"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SVG_NS = b'xmlns="http://www.w3.org/2000/svg"'

BAD_SVGS = [
    pytest.param(b"<svg " + SVG_NS + b"><script>alert(1)</script></svg>", id="script tag"),
    pytest.param(b"<svg " + SVG_NS + b' onload="alert(1)"></svg>', id="event handler"),
    pytest.param(b"<svg " + SVG_NS + b'><a href="javascript:alert(1)"><text>x</text></a></svg>', id="javascript link"),
    pytest.param(b"<svg " + SVG_NS + b"><foreignObject><p>hi</p></foreignObject></svg>", id="foreignObject"),
    pytest.param(b"<svg " + SVG_NS + b'><image href="https://evil.example/x.png"/></svg>', id="external image"),
    pytest.param(b"<svg " + SVG_NS + b'><rect style="fill:url(https://evil.example/a)"/></svg>', id="external url"),
    pytest.param(b"<svg " + SVG_NS + b"><!--" + b"x" * 1200 + b"--><script>alert(1)</script></svg>",
                 id="script after the first 1 KB"),
    pytest.param(b"<svg " + SVG_NS + b'><a href="#x"><set attributeName="href" to="java&#115;cript:x"/></a></svg>',
                 id="set rewrites a link"),
    pytest.param(b"<svg " + SVG_NS + b'><image href="#a"><animate attributeName="href" values="https://x.example/x"/>'
                 b"</image></svg>", id="animate loads from outside"),
]


@pytest.fixture(autouse=True)
def uploads(tmp_path, monkeypatch):
    """Logo files go to a temporary folder, with a 4 KB limit."""
    test_settings = replace(config.settings, upload_dir=tmp_path, max_logo_bytes=4096)
    monkeypatch.setattr(logo_store, "settings", test_settings)
    monkeypatch.setattr("app.api.v1.brand_kits.settings", test_settings)
    return tmp_path


def stored(uploads):
    """The logo files on disk."""
    folder = uploads / "logos"
    return sorted(folder.iterdir()) if folder.exists() else []


def upload(client, headers, kit_id, data=PNG, name="logo.png", label="Primary"):
    return client.post(f"{KITS}/{kit_id}/logos", files={"file": (name, data, "image/png")}, data={"label": label},
                       headers=headers)


# ---------- SVG safety ----------


@pytest.mark.parametrize("svg", BAD_SVGS)
def test_unsafe_svgs_are_415(client, auth, refs, uploads, svg):
    """An SVG with a script, an event handler, a javascript link, a foreignObject or a link outside the file is 415, wherever in the file it sits, and nothing is stored."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], data=svg, name="logo.svg")
    assert res.status_code == 415
    assert stored(uploads) == []


def test_a_plain_svg_with_gradients_is_accepted(client, auth, refs):
    """An SVG that only uses #references inside itself (a gradient, a use element) is 201."""
    svg = (b"<svg " + SVG_NS + b' width="10" height="10"><defs><linearGradient id="g">'
           b'<stop offset="0" stop-color="#000"/></linearGradient></defs>'
           b'<rect width="10" height="10" fill="url(#g)"/><use href="#g"/></svg>')
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], data=svg, name="logo.svg")
    assert res.status_code == 201 and res.json()["content_type"] == "image/svg+xml"


# ---------- upload rules ----------


def test_a_kit_holds_a_limited_number_of_logos(client, auth, refs, uploads):
    """After the limit is reached, one more logo is 409 and nothing more is stored."""
    limit = brand_kits.MAX_LOGOS_PER_KIT
    kit_id = refs.brand_kits["vibe"]
    for n in range(limit):
        assert upload(client, auth("manager"), kit_id, label=f"Logo {n}").status_code == 201
    assert upload(client, auth("manager"), kit_id, label="One too many").status_code == 409
    assert len(stored(uploads)) == limit


def test_a_blank_label_is_422(client, auth, refs, uploads):
    """A logo whose label is only spaces is 422 and nothing is stored."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], label="   ")
    assert res.status_code == 422
    assert stored(uploads) == []


def test_a_failed_save_leaves_no_file_behind(client, db, auth, refs, uploads, monkeypatch):
    """If saving the logo's record fails, the uploaded file is removed again and no row exists."""
    def boom(*args, **kwargs):
        raise RuntimeError("database went away")

    monkeypatch.setattr("app.api.v1.brand_kits.record", boom)
    with pytest.raises(RuntimeError):
        upload(client, auth("manager"), refs.brand_kits["vibe"])
    assert stored(uploads) == []
    assert db.scalar(select(func.count(BrandLogo.id))) == 0


@pytest.mark.parametrize("data,kind", [
    (b"\xff\xd8\xff\xe0" + b"\x00" * 32, "image/jpeg"),
    (b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 32, "image/webp"),
])
def test_jpeg_and_webp_are_recognised_from_their_bytes(client, auth, refs, data, kind):
    """A JPEG and a WebP are stored with their real content types, whatever the upload claims."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], data=data)
    assert res.status_code == 201 and res.json()["content_type"] == kind


def test_the_file_name_doesnt_decide_the_type(client, auth, refs):
    """A real PNG named logo.txt is accepted as image/png."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], name="logo.txt")
    assert res.status_code == 201 and res.json()["content_type"] == "image/png"


@pytest.mark.parametrize("name", ["../../evil.png", 'a"b;c.png'])
def test_the_uploaded_file_name_never_decides_where_the_file_goes(client, auth, refs, uploads, name):
    """Whatever the uploaded name, the file is stored under a random name inside the logos folder, and downloads fine."""
    kit_id = refs.brand_kits["vibe"]
    res = upload(client, auth("manager"), kit_id, name=name)
    assert res.status_code == 201
    files = stored(uploads)
    assert len(files) == 1 and re.fullmatch(r"[0-9a-f]{32}\.png", files[0].name)
    assert not (uploads / "evil.png").exists() and not (uploads.parent / "evil.png").exists()
    got = client.get(f"{KITS}/{kit_id}/logos/{res.json()['id']}", headers=auth("manager"))
    assert got.status_code == 200 and got.content == PNG


def test_downloads_are_attachments_that_browsers_wont_sniff(client, auth, refs):
    """A downloaded logo is sent as an attachment with nosniff and a script-blocking policy."""
    kit_id = refs.brand_kits["vibe"]
    logo = upload(client, auth("manager"), kit_id).json()
    got = client.get(f"{KITS}/{kit_id}/logos/{logo['id']}", headers=auth("creator"))
    assert got.headers["x-content-type-options"] == "nosniff"
    assert got.headers["content-disposition"].startswith("attachment")
    assert "default-src 'none'" in got.headers["content-security-policy"]


def test_deleting_a_kit_removes_its_logo_files(client, auth, refs, uploads):
    """Deleting a kit that has a logo is 204 and the logo file leaves the disk."""
    kit_id = refs.brand_kits["partner"]
    assert upload(client, auth("manager"), kit_id).status_code == 201
    assert len(stored(uploads)) == 1
    assert client.delete(f"{KITS}/{kit_id}", headers=auth("manager")).status_code == 204
    assert stored(uploads) == []


# ---------- text rules ----------


@pytest.mark.parametrize("text", ["   ", "  a  ", "ab", ""])
def test_blank_or_tiny_corrections_are_422(client, auth, refs, text):
    """A correction that is empty, only spaces, or under 3 characters once trimmed is 422."""
    res = client.post(f"{KITS}/{refs.brand_kits['vibe']}/corrections", json={"text": text}, headers=auth("manager"))
    assert res.status_code == 422


def test_corrections_are_saved_tidy(client, auth, refs):
    """Extra spaces inside and around a correction are collapsed before it is saved."""
    res = client.post(f"{KITS}/{refs.brand_kits['vibe']}/corrections", json={"text": "  Say   'drop',  not 'sale'  "},
                      headers=auth("manager"))
    assert res.status_code == 201 and res.json()["corrections"][-1]["text"] == "Say 'drop', not 'sale'"


def test_hashtag_length_is_limited(client, auth):
    """A hashtag of 100 characters including the # is 201; one character more is 422."""
    h = auth("manager")
    ok = client.post(KITS, json={"name": "x", "hashtags": ["a" * 99]}, headers=h)
    assert ok.status_code == 201 and ok.json()["hashtags"] == ["#" + "a" * 99]
    assert client.post(KITS, json={"name": "y", "hashtags": ["a" * 100]}, headers=h).status_code == 422


def test_the_settings_tab_shares_the_hashtag_limit(client, auth):
    """The Settings tab's brand hashtags follow the same length limit: 422."""
    res = client.patch("/api/v1/admin/settings", json={"brand": {"hashtags": ["a" * 100]}}, headers=auth("manager"))
    assert res.status_code == 422


# ---------- who may do what ----------


@pytest.mark.parametrize("who", ["creator", "approver", "platform"])
def test_only_managers_upload_logos(client, auth, refs, who):
    """An upload by a Creator, an Approver or the platform admin is 403."""
    assert upload(client, auth(who), refs.brand_kits["vibe"]).status_code == 403


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_delete_logos_kits_and_corrections(client, auth, refs, who):
    """Deleting a logo, a kit or a correction as a Creator or an Approver is 403."""
    kit_id = refs.brand_kits["vibe"]
    logo_id = upload(client, auth("manager"), kit_id).json()["id"]
    assert client.delete(f"{KITS}/{kit_id}/logos/{logo_id}", headers=auth(who)).status_code == 403
    assert client.delete(f"{KITS}/{kit_id}", headers=auth(who)).status_code == 403
    assert client.delete(f"{KITS}/{kit_id}/corrections/1", headers=auth(who)).status_code == 403


def test_an_unknown_correction_is_404(client, auth, refs):
    """Removing a correction that doesn't exist is 404."""
    url = f"{KITS}/{refs.brand_kits['vibe']}/corrections/99999"
    assert client.delete(url, headers=auth("manager")).status_code == 404


def test_another_workspace_cant_write_to_a_kit(client, auth, refs):
    """Lena, a Manager at Harbor Coffee, gets 404 for every write and the check on a Vibe Studio kit."""
    kit_id = refs.brand_kits["vibe"]
    lena = auth("lena")
    logo_id = upload(client, auth("manager"), kit_id).json()["id"]
    assert upload(client, lena, kit_id).status_code == 404
    assert client.patch(f"{KITS}/{kit_id}", json={"tone": "x"}, headers=lena).status_code == 404
    assert client.delete(f"{KITS}/{kit_id}/logos/{logo_id}", headers=lena).status_code == 404
    assert client.post(f"{KITS}/{kit_id}/corrections", json={"text": "No emoji"}, headers=lena).status_code == 404
    check = {"text": "hi", "channel": "linkedin"}
    assert client.post(f"{KITS}/{kit_id}/check", json=check, headers=lena).status_code == 404
    assert client.delete(f"{KITS}/{kit_id}", headers=lena).status_code == 404