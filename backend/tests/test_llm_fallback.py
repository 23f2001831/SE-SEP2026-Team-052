from app.services.llm.providers.fake import FakeProvider
from app.services.llm.router import LLMRouter


async def test_fallback_on_429_uses_next_tier():
    failing = FakeProvider(fail_with=429, label="tier1")
    working = FakeProvider(label="tier2")
    router = LLMRouter(
        tiers=[
            {"provider": "tier1", "model": "m1"},
            {"provider": "tier2", "model": "m2"},
        ],
        providers={"tier1": failing, "tier2": working},
    )
    text = await router.generate("hello world")
    assert "CORE:" in text
    assert "hello world" in text

    health = {h["provider"]: h for h in router.get_health()}
    assert health["tier1"]["cooling"] is True
    assert health["tier1"]["healthy"] is False
    assert health["tier2"]["healthy"] is True


async def test_fake_mode_used_in_testing(client):
    # generate endpoint runs through the shared router in fake mode
    from conftest import auth_headers, register_user

    user = await register_user(client, "f@example.com", role="creator")
    resp = await client.post(
        "/api/v1/campaigns",
        json={"title": "T", "channels": ["blog"]},
        headers=auth_headers(user["access_token"]),
    )
    assert resp.status_code == 201, resp.text
    campaign = resp.json()
    resp = await client.post(
        f"/api/v1/campaigns/{campaign['id']}/generate",
        json={"channels": ["blog"]},
        headers=auth_headers(user["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    piece_id = resp.json()["pieces"][0]["id"]

    resp = await client.get(
        f"/api/v1/content/{piece_id}",
        headers=auth_headers(user["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()["versions"][0]["body"]
    assert body.startswith("# T")


async def test_llm_health_no_keys_exposed(client):
    from conftest import auth_headers, register_user

    admin = await register_user(client, "admin@example.com", role="admin")
    resp = await client.get(
        "/api/v1/admin/llm-health",
        headers=auth_headers(admin["access_token"]),
    )
    assert resp.status_code == 200, resp.text
    payload = resp.text.lower()
    for secret_word in ("openrouter_api_key", "gemini_api_key", "groq_api_key",
                         "sk-or-", "sk-ant"):
        assert secret_word not in payload
    assert "tiers" in resp.json()

    resp = await client.get(
        "/api/v1/admin/llm-calls",
        headers=auth_headers(admin["access_token"]),
    )
    assert resp.status_code == 200, resp.text
