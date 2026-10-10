import asyncio
from datetime import datetime, timedelta, timezone

from conftest import auth_headers, make_campaign, register_user


async def _setup(client, channels=("blog", "x")):
    c = await register_user(client, "maker@x.io")
    r = await register_user(client, "checker@x.io", role="reviewer")
    a = await register_user(client, "chief@x.io", role="admin")
    hc, hr, ha = (auth_headers(u["access_token"]) for u in (c, r, a))
    camp = await make_campaign(client, c["access_token"], channels=list(channels))
    return camp, hc, hr, ha


async def _gen(client, camp, h):
    resp = await client.post(f"/api/v1/campaigns/{camp['id']}/generate", json={}, headers=h)
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_structured_core_and_flags(client):
    camp, hc, *_ = await _setup(client)
    out = await _gen(client, camp, hc)
    core = out["core_message"]
    assert core["key_points"] and core["cta"]
    pid = next(p["id"] for p in out["pieces"] if p["channel"] == "x")
    d = (await client.get(f"/api/v1/content/{pid}", headers=hc)).json()
    assert isinstance(d["versions"][0]["grounding"]["flags"], list)
    assert d["created_at"].endswith("Z")


async def test_regenerate_archives_old_drafts(client):
    camp, hc, *_ = await _setup(client)
    await _gen(client, camp, hc)
    await _gen(client, camp, hc)
    live = (await client.get("/api/v1/content", params={"campaign_id": camp["id"]}, headers=hc)).json()
    assert len(live) == 2
    assert all(p["body_preview"] for p in live)
    archived = (await client.get("/api/v1/content", params={"campaign_id": camp["id"], "status": "archived"}, headers=hc)).json()
    assert len(archived) == 2


async def test_banned_word_flag_and_edit(client):
    camp, hc, *_ = await _setup(client, channels=("linkedin",))
    pid = (await _gen(client, camp, hc))["pieces"][0]["id"]
    kit = (await client.post("/api/v1/brandkits", json={"name": "K", "banned_words": ["synergy"]}, headers=hc)).json()
    await client.put(f"/api/v1/campaigns/{camp['id']}", json={**camp, "brand_kit_id": kit["id"]}, headers=hc)
    resp = await client.post(f"/api/v1/content/{pid}/select", json={"body": "Pure synergy, folks."}, headers=hc)
    assert resp.status_code == 200, resp.text
    flags = resp.json()["versions"][-1]["grounding"]["flags"]
    assert any(f["code"] == "banned_word" for f in flags)


async def test_tweak_creates_new_version_with_options(client):
    camp, hc, *_ = await _setup(client, channels=("instagram",))
    pid = (await _gen(client, camp, hc))["pieces"][0]["id"]
    resp = await client.post(f"/api/v1/content/{pid}/tweak", json={"instruction": "shorter"}, headers=hc)
    assert resp.status_code == 200, resp.text
    d = resp.json()
    assert len(d["versions"]) == 2 and d["status"] == "draft"


async def test_visual_png(client):
    camp, hc, *_ = await _setup(client, channels=("instagram",))
    pid = (await _gen(client, camp, hc))["pieces"][0]["id"]
    resp = await client.get(f"/api/v1/content/{pid}/visual.png", headers=hc)
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.content[:4] == b"\x89PNG"


async def test_reschedule_and_cancel(client):
    camp, hc, hr, _ = await _setup(client, channels=("blog",))
    pid = (await _gen(client, camp, hc))["pieces"][0]["id"]
    await client.post(f"/api/v1/review/{pid}/submit", headers=hc)
    assert (await client.post(f"/api/v1/review/{pid}/approve", headers=hr)).status_code == 200
    t1 = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    t2 = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    assert (await client.post(f"/api/v1/schedule/{pid}", json={"scheduled_at": past}, headers=hc)).status_code == 400
    assert (await client.post(f"/api/v1/schedule/{pid}", json={"scheduled_at": t1}, headers=hc)).status_code == 200
    resp = await client.post(f"/api/v1/schedule/{pid}", json={"scheduled_at": t2}, headers=hc)
    assert resp.status_code == 200 and resp.json()["scheduled_at"].startswith(t2[:13])
    resp = await client.post(f"/api/v1/schedule/{pid}/cancel", headers=hc)
    assert resp.json()["status"] == "approved" and resp.json()["scheduled_at"] is None


async def test_notifications_and_analytics(client):
    camp, hc, hr, ha = await _setup(client, channels=("blog",))
    pid = (await _gen(client, camp, hc))["pieces"][0]["id"]
    await client.post(f"/api/v1/review/{pid}/submit", headers=hc)
    rn = (await client.get("/api/v1/notifications", headers=hr)).json()
    assert any(n["kind"] == "in_review" for n in rn)
    await client.post(f"/api/v1/review/{pid}/request-changes", json={"comment": "tighter"}, headers=hr)
    cn = (await client.get("/api/v1/notifications", headers=hc)).json()
    assert any("tighter" in n["message"] for n in cn)
    s = (await client.get("/api/v1/analytics/summary", headers=ha)).json()
    assert s["pieces"] == 1 and s["decisions"]["changes_requested"] == 1
    assert s["llm"]["calls"] >= 2
    assert (await client.get("/api/v1/analytics/summary", headers=hc)).json()["llm"] is None


async def test_background_generation_job(client, db_session, monkeypatch):
    from app.services import jobs

    class _Ctx:
        async def __aenter__(self):
            return db_session

        async def __aexit__(self, *exc):
            return False

    monkeypatch.setattr(jobs, "SESSION_FACTORY", lambda: _Ctx())
    camp, hc, *_ = await _setup(client, channels=("blog", "instagram"))
    resp = await client.post(f"/api/v1/campaigns/{camp['id']}/generate/jobs", json={}, headers=hc)
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["id"]
    for _ in range(50):
        job = (await client.get(f"/api/v1/jobs/{job_id}", headers=hc)).json()
        if job["status"] in ("done", "failed"):
            break
        await asyncio.sleep(0.05)
    assert job["status"] == "done", job
    assert job["steps"] == {"core": "done", "blog": "done", "instagram": "done"}
    assert len(job["result"]["piece_ids"]) == 2
