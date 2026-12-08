"""Guards around the AI routes and every response: per-person AI limits, security headers, production warnings."""

from dataclasses import replace

from app.core import config
from app.core.deps import ai_requests
from app.core.rate_limit import RequestLimiter

CAMPAIGNS = "/api/v1/campaigns"


def test_too_many_ai_requests_is_429_with_retry_after(client, auth, refs, monkeypatch):
    """Past the per-minute limit the copilot answers 429 with Retry-After, and the next person is unaffected."""
    monkeypatch.setattr(ai_requests, "limit", 2)
    url = f"{CAMPAIGNS}/{refs.campaigns['spring']}/chat"
    for _ in range(2):
        assert client.post(url, json={"message": "hello"}, headers=auth("creator")).status_code == 200
    res = client.post(url, json={"message": "hello"}, headers=auth("creator"))
    assert res.status_code == 429 and int(res.headers["retry-after"]) >= 1
    assert client.post(url, json={"message": "hello"}, headers=auth("manager")).status_code == 200


def test_the_limit_frees_up_as_requests_age_out():
    limiter = RequestLimiter(limit=1, window=60)
    assert limiter.hit("a", now=0) == 0
    assert limiter.hit("a", now=30) == 31
    assert limiter.hit("a", now=61) == 0


def test_every_response_carries_the_security_headers(client):
    res = client.get("/health")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY" and res.headers["referrer-policy"] == "no-referrer"


def test_production_warns_about_sqlite_and_missing_ai_keys():
    settings = replace(config.settings, database_url="sqlite:///x.db", provider_keys={"openrouter": ""})
    assert len(settings.warnings()) == 2
    good = replace(settings, database_url="postgresql+psycopg://db/vibe", provider_keys={"openrouter": "k"})
    assert good.warnings() == []
