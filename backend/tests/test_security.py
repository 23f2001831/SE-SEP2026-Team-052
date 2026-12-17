"""Security headers, request size limits, docs exposure and the sign-in and sign-up limits."""

from dataclasses import replace

import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.api.v1 import auth as auth_routes
from app.core import config, hardening

API = "/api/v1"
ALWAYS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
}


def _has_security_headers(res) -> None:
    for name, value in ALWAYS.items():
        assert res.headers[name] == value, name
    assert "camera=()" in res.headers["permissions-policy"]
    assert "content-security-policy" in res.headers


def test_api_responses_carry_security_headers(client, auth):
    """A signed-in JSON response has the security headers, a locked-down CSP and no-store, and no HSTS locally."""
    res = client.get(f"{API}/campaigns", headers=auth("manager"))
    assert res.status_code == 200
    _has_security_headers(res)
    assert res.headers["content-security-policy"] == hardening.API_CSP
    assert res.headers["cache-control"] == "no-store"
    assert "strict-transport-security" not in res.headers


@pytest.mark.parametrize(("method", "path", "status"), [
    ("get", f"{API}/campaigns", 401),
    ("get", f"{API}/no-such-route", 404),
    ("post", f"{API}/auth/login", 422),
])
def test_error_responses_carry_security_headers(client, method, path, status):
    """Errors FastAPI answers itself (401, 404, 422) get the same headers as everything else."""
    res = client.post(path, json={}) if method == "post" else client.get(path)
    assert res.status_code == status
    _has_security_headers(res)


def test_docs_get_a_policy_that_lets_swagger_load(client):
    """/docs may load Swagger UI from jsDelivr; the API itself may load nothing."""
    res = client.get("/docs")
    assert res.status_code == 200
    assert "https://cdn.jsdelivr.net" in res.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]


def test_a_routes_own_header_wins():
    """A header the route sets itself (like the logo download's sandbox CSP) is kept, not replaced."""
    async def page(request):
        return PlainTextResponse("ok", headers={"Content-Security-Policy": "sandbox"})

    with TestClient(hardening.SecurityHeaders(Starlette(routes=[Route("/api/v1/x", page)]))) as tiny:
        res = tiny.get("/api/v1/x")
    assert res.headers["content-security-policy"] == "sandbox"
    assert res.headers["x-content-type-options"] == "nosniff"


def test_production_adds_hsts(client, monkeypatch):
    """In production every response also says to use HTTPS only (Strict-Transport-Security)."""
    monkeypatch.setattr(hardening, "settings", replace(config.settings, app_env="production"))
    res = client.get("/health")
    assert res.headers["strict-transport-security"] == hardening.HSTS


def test_oversized_json_body_is_413(client, auth):
    """A body declared larger than MAX_REQUEST_BYTES is refused with 413 before the route reads it."""
    limit = config.settings.max_request_bytes
    res = client.post(f"{API}/auth/login", content=b"x" * (limit + 1), headers={"Content-Type": "application/json"})
    assert res.status_code == 413
    assert "too large" in res.json()["detail"]
    _has_security_headers(res)


def test_oversized_chunked_body_is_413(client):
    """A body with no Content-Length is counted as it arrives, and refused once it passes the limit."""
    limit = config.settings.max_request_bytes

    def chunks():
        for _ in range(limit // 65536 + 2):
            yield b" " * 65536

    res = client.post(f"{API}/auth/login", content=chunks(), headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_uploads_get_the_logo_limit():
    """Multipart uploads may be as large as a logo plus room for the form fields; JSON gets MAX_REQUEST_BYTES."""
    assert hardening.body_limit("multipart/form-data; boundary=x") == config.settings.max_logo_bytes + 64 * 1024
    assert hardening.body_limit("application/json") == config.settings.max_request_bytes


def test_bodies_document_413(client):
    """Every operation with a request body documents the 413 the size limit can send."""
    from app.main import app

    for path, item in app.openapi()["paths"].items():
        for method, operation in item.items():
            if isinstance(operation, dict) and "requestBody" in operation:
                assert "413" in operation["responses"], f"{method.upper()} {path}"


@pytest.mark.parametrize(("env", "docs"), [
    ({"APP_ENV": "development"}, True),
    ({"APP_ENV": "production"}, False),
    ({"APP_ENV": "production", "DOCS_ENABLED": "true"}, True),
])
def test_docs_are_off_in_production_unless_enabled(monkeypatch, env, docs):
    """Swagger, ReDoc and /openapi.json are served locally, and in production only with DOCS_ENABLED=true."""
    monkeypatch.setenv("SECRET_KEY", "s" * 48)
    monkeypatch.setenv("CORS_ORIGINS", "https://studio.example.com")
    monkeypatch.delenv("DOCS_ENABLED", raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert config.load_settings().docs_enabled is docs


def test_cors_allows_only_the_methods_and_headers_the_app_uses(client):
    """Preflights for PATCH with Authorization and for PUT (saving an integration) pass; TRACE, which no route
    uses, doesn't."""
    origin = config.settings.cors_origins[0]
    ok = client.options(f"{API}/campaigns/1", headers={
        "Origin": origin, "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type,x-workspace-id"})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == origin
    put = client.options(f"{API}/integrations/bluesky", headers={"Origin": origin, "Access-Control-Request-Method": "PUT"})
    assert put.status_code == 200
    refused = client.options(f"{API}/campaigns/1", headers={"Origin": origin, "Access-Control-Request-Method": "TRACE"})
    assert refused.status_code == 400


def test_sign_ups_are_limited_per_address(client):
    """The 11th sign-up from one address within an hour is 429 with Retry-After."""
    for n in range(10):
        res = client.post(f"{API}/auth/register", json={"email": f"new{n}@example.org", "password": "long-enough"})
        assert res.status_code == 201, res.text
    res = client.post(f"{API}/auth/register", json={"email": "one.more@example.org", "password": "long-enough"})
    assert res.status_code == 429
    assert int(res.headers["retry-after"]) > 0


def test_failed_sign_ins_are_limited_per_address_across_emails(client, refs):
    """After 30 failures from one address over many emails, even a new email from it gets 429."""
    for n in range(30):
        res = client.post(f"{API}/auth/login", json={"email": f"guess{n}@example.org", "password": "wrong"})
        assert res.status_code == 401
    res = client.post(f"{API}/auth/login", json={"email": "creator@demo.dev", "password": "123456"})
    assert res.status_code == 429


def test_unknown_email_is_checked_against_a_decoy(client, refs, monkeypatch):
    """An unknown email still runs a password check, so it isn't refused faster than a wrong password."""
    calls = []
    monkeypatch.setattr(auth_routes, "verify_decoy", lambda password: calls.append(password) or False)
    res = client.post(f"{API}/auth/login", json={"email": "nobody@example.org", "password": "anything"})
    assert res.status_code == 401
    assert calls == ["anything"]
    assert client.post(f"{API}/auth/login", json={"email": "creator@demo.dev", "password": "wrong"}).status_code == 401
    assert calls == ["anything"]


def test_production_warns_about_sqlite_and_missing_ai_keys():
    """Production still starts on SQLite or with no AI key, but says so; a full setup has no warnings."""
    base = replace(config.settings, app_env="production", database_url="sqlite:///vibe.db",
                   provider_keys={"openrouter": "", "groq": "", "gemini": ""})
    assert len(base.warnings()) == 2
    ready = replace(base, database_url="postgresql+psycopg://vibe@db/vibe", provider_keys={"groq": "key"})
    assert ready.warnings() == []
