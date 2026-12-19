"""Brand kits: guidelines, logos, saved corrections and the brand check (US3, US10, US12)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from sqlalchemy import select

from app.core import config
from app.models import AuditLog, BrandKit, Campaign
from app.services import font_store, logo_store

KITS = "/api/v1/brand-kits"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
WOFF2 = b"wOF2" + b"\x00" * 60
TTF = b"\x00\x01\x00\x00" + b"\x00" * 60
SVG = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'


@pytest.fixture(autouse=True)
def uploads(tmp_path, monkeypatch):
    """Logo files go to a temporary folder, with a 1 KB limit so size checks are quick."""
    test_settings = replace(config.settings, upload_dir=tmp_path, max_logo_bytes=1024)
    monkeypatch.setattr(logo_store, "settings", test_settings)
    monkeypatch.setattr(font_store, "settings", test_settings)
    monkeypatch.setattr("app.api.v1.brand_kits.settings", test_settings)
    return tmp_path


def upload(client, headers, kit_id, data=PNG, name="logo.png", label="Primary"):
    return client.post(f"{KITS}/{kit_id}/logos", files={"file": (name, data, "image/png")}, data={"label": label},
                       headers=headers)


def test_members_list_their_workspaces_kits(client, auth):
    """A Creator lists Vibe Studio's two brand kits with tone, banned words, hashtags, palette and fonts."""
    kits = client.get(KITS, headers=auth("creator")).json()
    assert [k["name"] for k in kits] == ["Vibe Studio", "Partner co-marketing"]
    assert kits[0]["banned_words"] == ["synergy", "leverage"] and kits[0]["fonts"][0]["name"] == "Space Grotesk"


def test_manager_creates_a_kit_with_normalised_fields(client, auth):
    """201; hashtags get a #, and duplicate words and hashtags are dropped regardless of case."""
    body = {"name": "Holiday", "tone": "warm", "hashtags": ["gifts", "#Gifts", "#joy"],
            "banned_words": ["cheap", " Cheap ", "deal"], "palette": ["#112233"],
            "fonts": [{"name": "Inter", "usage": "body"}]}
    res = client.post(KITS, json=body, headers=auth("manager"))
    assert res.status_code == 201
    kit = res.json()
    assert kit["hashtags"] == ["#gifts", "#joy"] and kit["banned_words"] == ["cheap", "deal"]
    assert kit["logos"] == [] and kit["corrections"] == []


@pytest.mark.parametrize("body", [
    {"name": "x", "palette": ["purple"]},
    {"name": "x", "hashtags": ["two words"]},
    {"name": "   "},
    {"name": "x", "fonts": [{"name": ""}]},
])
def test_invalid_kit_fields_are_422(client, auth, body):
    """A colour that isn't #RRGGBB, a hashtag with a space, a blank name or a font with no name is 422."""
    assert client.post(KITS, json=body, headers=auth("manager")).status_code == 422


@pytest.mark.parametrize("who", ["creator", "approver"])
def test_only_managers_change_kits(client, auth, refs, who):
    """Creating or editing a kit as a Creator or an Approver is 403."""
    assert client.post(KITS, json={"name": "x"}, headers=auth(who)).status_code == 403
    assert client.patch(f"{KITS}/{refs.brand_kits['vibe']}", json={"tone": "x"}, headers=auth(who)).status_code == 403


def test_update_changes_only_what_was_sent_and_is_audited(client, db, auth, refs):
    """PATCH with a new tone changes the tone, keeps the hashtags and records which fields changed."""
    kit_id = refs.brand_kits["vibe"]
    res = client.patch(f"{KITS}/{kit_id}", json={"tone": "calm and clear"}, headers=auth("manager"))
    assert res.status_code == 200
    assert res.json()["tone"] == "calm and clear" and res.json()["hashtags"] == ["#vibestudio", "#shipit", "#genz"]
    row = db.scalar(select(AuditLog).where(AuditLog.verb == "updated brand kit"))
    assert row.comment == "tone"


def test_another_workspaces_kit_is_404(client, auth, refs):
    """Lena at Harbor Coffee gets 404 for Vibe Studio's kit."""
    assert client.get(f"{KITS}/{refs.brand_kits['vibe']}", headers=auth("lena")).status_code == 404


def test_delete_kit_keeps_campaigns(client, db, auth, refs):
    """Deleting the partner kit is 204; its campaign stays, with no kit."""
    kit_id = refs.brand_kits["partner"]
    assert client.delete(f"{KITS}/{kit_id}", headers=auth("manager")).status_code == 204
    campaign = db.get(Campaign, refs.campaigns["stories"])
    db.refresh(campaign)
    assert campaign.brand_kit_id is None


def test_the_last_kit_cant_be_deleted(client, auth, refs):
    """Harbor Coffee has one kit; deleting it is 409."""
    assert client.delete(f"{KITS}/{refs.brand_kits['harbor']}", headers=auth("lena")).status_code == 409


# ---------- logos ----------


def test_upload_and_download_a_logo(client, auth, refs, uploads):
    """201 with the logo's details; members download the same bytes, with headers that stop scripts running."""
    kit_id = refs.brand_kits["vibe"]
    res = upload(client, auth("manager"), kit_id)
    assert res.status_code == 201
    logo = res.json()
    assert logo["content_type"] == "image/png" and logo["size_bytes"] == len(PNG) and logo["label"] == "Primary"
    assert len(list((uploads / "logos").iterdir())) == 1
    got = client.get(f"{KITS}/{kit_id}/logos/{logo['id']}", headers=auth("creator"))
    assert got.status_code == 200 and got.content == PNG
    assert got.headers["content-type"] == "image/png" and "sandbox" in got.headers["content-security-policy"]


def test_svg_type_is_read_from_the_content(client, auth, refs):
    """An SVG sent as 'image/png' named logo.png is stored as image/svg+xml."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], data=SVG)
    assert res.status_code == 201 and res.json()["content_type"] == "image/svg+xml"


def test_not_an_image_is_415(client, auth, refs):
    """A text file renamed to logo.png is 415 and nothing is stored."""
    assert upload(client, auth("manager"), refs.brand_kits["vibe"], data=b"hello, not an image").status_code == 415


def test_too_large_is_413(client, auth, refs, uploads):
    """A PNG over the size limit is 413 and no file is written."""
    res = upload(client, auth("manager"), refs.brand_kits["vibe"], data=PNG + b"\x00" * 2048)
    assert res.status_code == 413
    assert not (uploads / "logos").exists() or list((uploads / "logos").iterdir()) == []


def test_creators_cant_upload(client, auth, refs):
    """A Creator's upload is 403."""
    assert upload(client, auth("creator"), refs.brand_kits["vibe"]).status_code == 403


def test_delete_logo_removes_the_file(client, auth, refs, uploads):
    """Deleting a logo is 204 and removes its file; downloading it afterwards is 404."""
    kit_id = refs.brand_kits["vibe"]
    logo_id = upload(client, auth("manager"), kit_id).json()["id"]
    assert client.delete(f"{KITS}/{kit_id}/logos/{logo_id}", headers=auth("manager")).status_code == 204
    assert list((uploads / "logos").iterdir()) == []
    assert client.get(f"{KITS}/{kit_id}/logos/{logo_id}", headers=auth("manager")).status_code == 404


def test_logo_of_another_kit_is_404(client, auth, refs):
    """Asking for a Vibe Studio logo through the partner kit's URL is 404."""
    logo_id = upload(client, auth("manager"), refs.brand_kits["vibe"]).json()["id"]
    res = client.get(f"{KITS}/{refs.brand_kits['partner']}/logos/{logo_id}", headers=auth("manager"))
    assert res.status_code == 404


# ---------- font files ----------


def upload_font(client, headers, kit_id, data=WOFF2, family="Vibe Display", usage="headings"):
    return client.post(f"{KITS}/{kit_id}/fonts", files={"file": ("vibe.woff2", data, "application/octet-stream")},
                       data={"family": family, "usage": usage}, headers=headers)


def test_upload_and_download_a_font_file(client, auth, refs, uploads):
    """201 with the font's details, listed on the kit; any member downloads the same bytes as font/woff2."""
    kit_id = refs.brand_kits["vibe"]
    res = upload_font(client, auth("manager"), kit_id)
    assert res.status_code == 201, res.text
    font = res.json()
    assert font["family"] == "Vibe Display" and font["usage"] == "headings" and font["content_type"] == "font/woff2"
    assert client.get(f"{KITS}/{kit_id}", headers=auth("creator")).json()["font_files"][0]["id"] == font["id"]
    got = client.get(f"{KITS}/{kit_id}/fonts/{font['id']}", headers=auth("creator"))
    assert got.status_code == 200 and got.content == WOFF2 and got.headers["content-type"] == "font/woff2"


def test_a_ttf_is_recognised_from_its_bytes(client, auth, refs):
    """A TrueType file is stored as font/ttf whatever its name or the browser's claim."""
    res = upload_font(client, auth("manager"), refs.brand_kits["vibe"], data=TTF)
    assert res.status_code == 201 and res.json()["content_type"] == "font/ttf"


@pytest.mark.parametrize("data, family, status", [
    (PNG, "Vibe", 415),  # an image is not a font
    (b"hello", "Vibe", 415),
    (WOFF2 + b"\x00" * 2048, "Vibe", 413),  # over the 1 KB test limit
    (WOFF2, "   ", 422),  # no name to pick it by
])
def test_bad_font_uploads_are_refused(client, auth, refs, uploads, data, family, status):
    """Only real font files under the size limit, with a name, are kept; nothing is written otherwise."""
    assert upload_font(client, auth("manager"), refs.brand_kits["vibe"], data=data, family=family).status_code == status
    assert not (uploads / "fonts").exists() or list((uploads / "fonts").iterdir()) == []


def test_creators_cant_upload_fonts(client, auth, refs):
    """A Creator's font upload is 403."""
    assert upload_font(client, auth("creator"), refs.brand_kits["vibe"]).status_code == 403


def test_a_kit_holds_at_most_six_font_files(client, auth, refs):
    """The seventh font file is 409."""
    kit_id = refs.brand_kits["vibe"]
    for i in range(6):
        assert upload_font(client, auth("manager"), kit_id, family=f"Font {i}").status_code == 201
    assert upload_font(client, auth("manager"), kit_id, family="One too many").status_code == 409


def test_delete_font_removes_the_file(client, auth, refs, uploads):
    """Deleting a font is 204 and removes its file; downloading it afterwards is 404."""
    kit_id = refs.brand_kits["vibe"]
    font_id = upload_font(client, auth("manager"), kit_id).json()["id"]
    assert client.delete(f"{KITS}/{kit_id}/fonts/{font_id}", headers=auth("manager")).status_code == 204
    assert list((uploads / "fonts").iterdir()) == []
    assert client.get(f"{KITS}/{kit_id}/fonts/{font_id}", headers=auth("manager")).status_code == 404


def test_font_of_another_kit_is_404(client, auth, refs):
    """Asking for a Vibe Studio font through the partner kit's URL is 404."""
    font_id = upload_font(client, auth("manager"), refs.brand_kits["vibe"]).json()["id"]
    assert client.get(f"{KITS}/{refs.brand_kits['partner']}/fonts/{font_id}", headers=auth("manager")).status_code == 404


def test_a_campaign_carries_its_kits_font_files(client, auth, refs):
    """The studio gets the uploaded families with the campaign, and where to fetch each file."""
    kit_id = refs.brand_kits["vibe"]
    font_id = upload_font(client, auth("manager"), kit_id).json()["id"]
    body = client.post("/api/v1/campaigns", headers=auth("manager"), json={
        "title": "Fonts", "brief": "A campaign to check the fonts come along.", "channels": ["instagram"],
        "brand_kit_id": kit_id, "approver_id": refs.users["approver"]}).json()
    assert "Vibe Display" in body["brand_kit"]["fonts"]
    assert body["brand_kit"]["font_files"] == [{"family": "Vibe Display", "url": f"/brand-kits/{kit_id}/fonts/{font_id}"}]


@pytest.mark.parametrize("fonts, heading, body", [
    ([{"name": "Inter", "usage": "body"}, {"name": "Fraunces", "usage": "headings"}], "Fraunces", "Inter"),
    ([{"name": "Sora"}, {"name": "Manrope"}], "Sora", "Manrope"),
    ([{"name": "Sora"}], "Sora", "Sora"),
    ([], "", ""),
])
def test_a_campaign_carries_its_kits_heading_and_body_fonts(client, auth, refs, fonts, heading, body):
    """The fonts marked for headings and body win over list order; unmarked, the first two are used."""
    kit_id = client.post(KITS, json={"name": "Type", "fonts": fonts}, headers=auth("manager")).json()["id"]
    kit = client.post("/api/v1/campaigns", headers=auth("manager"), json={
        "title": "Type", "brief": "A campaign to check the font roles come along.", "channels": ["instagram"],
        "brand_kit_id": kit_id, "approver_id": refs.users["approver"]}).json()["brand_kit"]
    assert (kit["heading_font"], kit["body_font"]) == (heading, body)


def test_a_campaign_lists_its_kits_logos_to_choose_from(client, auth, refs):
    """With the campaign come the kit's logos (id and label), so the brief can pick one."""
    kit_id = refs.brand_kits["vibe"]
    logo_id = upload(client, auth("manager"), kit_id, label="White").json()["id"]
    body = client.post("/api/v1/campaigns", headers=auth("manager"), json={
        "title": "Logos", "brief": "A campaign to check the logos come along.", "channels": ["instagram"],
        "brand_kit_id": kit_id, "approver_id": refs.users["approver"]}).json()
    assert body["brand_kit"]["logos"] == [{"id": logo_id, "label": "White"}]


# ---------- saved corrections ----------


def test_manager_saves_and_removes_a_correction(client, auth, refs):
    """201 with the correction and who saved it; saving it again is 409; removing it is 200 and it's gone."""
    url = f"{KITS}/{refs.brand_kits['vibe']}/corrections"
    res = client.post(url, json={"text": "Say 'drop', never 'sale'."}, headers=auth("manager"))
    assert res.status_code == 201
    saved = res.json()["corrections"][-1]
    assert saved["text"] == "Say 'drop', never 'sale'." and saved["created_by"] == "manager@demo.dev"
    assert client.post(url, json={"text": "say 'drop', NEVER 'sale'."}, headers=auth("manager")).status_code == 409
    res = client.delete(f"{url}/{saved['id']}", headers=auth("manager"))
    assert res.status_code == 200 and res.json()["corrections"] == []


def test_creators_cant_save_brand_corrections(client, auth, refs):
    """A Creator saving a brand-wide correction is 403."""
    res = client.post(f"{KITS}/{refs.brand_kits['vibe']}/corrections", json={"text": "No emoji"},
                      headers=auth("creator"))
    assert res.status_code == 403


# ---------- brand check ----------


def test_check_flags_banned_words_and_hashtags(client, auth, refs):
    """Checking an Instagram caption with 'synergy' and four hashtags returns both flags."""
    res = client.post(f"{KITS}/{refs.brand_kits['vibe']}/check",
                      json={"text": "Pure synergy #a #b #c #d", "channel": "instagram"}, headers=auth("creator"))
    assert res.status_code == 200
    assert [f["kind"] for f in res.json()["flags"]] == ["banned_word", "hashtags"]


def test_check_unknown_channel_is_422(client, auth, refs):
    """A check for channel 'email' is 422."""
    res = client.post(f"{KITS}/{refs.brand_kits['vibe']}/check", json={"text": "hi", "channel": "email"},
                      headers=auth("creator"))
    assert res.status_code == 422


def test_kit_changes_apply_to_the_next_check(client, auth, refs):
    """After a Manager bans 'drop', the next check of the same text flags it."""
    kit_id = refs.brand_kits["vibe"]
    text = {"text": "The spring drop is here", "channel": "linkedin"}
    assert client.post(f"{KITS}/{kit_id}/check", json=text, headers=auth("creator")).json()["flags"] == []
    client.patch(f"{KITS}/{kit_id}", json={"banned_words": ["drop"]}, headers=auth("manager"))
    flags = client.post(f"{KITS}/{kit_id}/check", json=text, headers=auth("creator")).json()["flags"]
    assert [f["kind"] for f in flags] == ["banned_word"]


def test_new_workspace_starts_with_one_empty_kit(client, db, refs):
    """Signing up creates exactly one brand kit, named after the workspace and empty."""
    res = client.post("/api/v1/auth/register", json={"email": "a@acme.dev", "password": "long-enough",
                                                     "workspace_name": "Acme"})
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    kits = client.get(KITS, headers=headers).json()
    assert [(k["name"], k["banned_words"]) for k in kits] == [("Acme", [])]
    assert db.scalar(select(BrandKit.name).where(BrandKit.workspace_id == res.json()["user"]["workspace_id"])) \
        == "Acme"
