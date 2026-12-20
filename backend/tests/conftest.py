"""Shared fixtures, and the recorder behind the course's test-case table.

Fixtures
    db       a session on a fresh, empty database (in-memory SQLite, or
             TEST_DATABASE_URL when set, which CI points at PostgreSQL)
    refs     the demo world from app.seed, added to that database; its ids by name
    client   a TestClient whose requests use that same database
    auth     auth("manager") gives headers signed in as that seeded person
             (keys from app.seed.PEOPLE: creator, approver, manager, platform,
             maya, dev, lena, omar)

Test-case table
    Every test's docstring states the expected result. Run pytest with
    ``--cases FILE`` and each test is written to FILE as one JSON line: the API
    it called, the inputs, the expected result, the actual status and body, and
    whether it passed. ``scripts/test_cases.py`` turns that into the Markdown
    table the M3 and M4 submissions need. The API under test is the last request
    a test makes, or the last one matching ``@pytest.mark.api("METHOD /path")``.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

# The tests use their own settings, never backend/.env or the shell's: a local
# .env (a PostgreSQL URL, real model keys) must not change what they do. This
# runs before the app is imported, because the app reads its settings then.
SETTINGS_ENV = (
    "APP_ENV", "DATABASE_URL", "SECRET_KEY", "ACCESS_TOKEN_MINUTES", "REFRESH_TOKEN_DAYS", "INVITE_DAYS",
    "CORS_ORIGINS", "UPLOAD_DIR", "MAX_LOGO_BYTES", "LLM_PROVIDERS", "LLM_TIMEOUT_SECONDS",
    "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "GROQ_API_KEY", "GROQ_MODEL", "GEMINI_API_KEY", "GEMINI_MODEL",
)
for _name in SETTINGS_ENV:
    os.environ.pop(_name, None)
os.environ["IGNORE_DOTENV"] = "1"
os.environ["DATABASE_URL"] = "sqlite://"  # in memory; each test gets its own database from the fixtures below

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core import config  # noqa: E402
from app.core.rate_limit import LIMITERS  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.db import get_db, make_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.seed import PEOPLE, SeedRefs, seed  # noqa: E402
from app.services import file_store  # noqa: E402

AS_HEADER = "X-Test-As"  # who a request is made as, for the table; ignored by the API


# ---------- database ----------


@pytest.fixture
def engine():
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = make_engine(url)
        Base.metadata.drop_all(engine)
    else:
        engine = make_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def refs(db) -> SeedRefs:
    return seed(db)


@pytest.fixture
def client(session_factory, request) -> Iterator[TestClient]:
    def override() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override
    calls: list[dict[str, Any]] = []
    request.node.stash[CALLS] = calls
    with RecordingClient(_RouteCapture(app, calls), calls) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def auth(refs):
    emails = {key: email for key, email, *_ in PEOPLE}

    def headers(key: str) -> dict[str, str]:
        token = create_access_token(refs.users[key])
        return {"Authorization": f"Bearer {token}", AS_HEADER: emails[key]}

    return headers


@pytest.fixture(autouse=True)
def uploads_folder(tmp_path, monkeypatch) -> Path:
    """Every test keeps its files in its own temporary folder (never backend/uploads, never R2)."""
    monkeypatch.setattr(file_store, "settings", replace(config.settings, upload_dir=tmp_path, r2_bucket=""))
    return tmp_path


@pytest.fixture(autouse=True)
def _fresh_limiters():
    for limiter in LIMITERS:
        limiter.clear()
    yield
    for limiter in LIMITERS:
        limiter.clear()


# ---------- recording requests for the test-case table ----------

CALLS = pytest.StashKey[list]()
OUTCOME = pytest.StashKey[str]()
FAILURE = pytest.StashKey[str]()


class _RouteCapture:
    """ASGI wrapper that notes which route template served each request."""

    def __init__(self, inner, calls: list[dict[str, Any]]):
        self.inner, self.calls = inner, calls

    async def __call__(self, scope, receive, send):
        try:
            await self.inner(scope, receive, send)
        finally:  # also when the app raises, so the table still names the route
            if scope["type"] == "http" and self.calls:
                route = scope.get("route")
                self.calls[-1]["route"] = getattr(route, "path", scope.get("path"))


class RecordingClient(TestClient):
    def __init__(self, asgi_app, calls: list[dict[str, Any]]):
        super().__init__(asgi_app)
        self._calls = calls

    def request(self, method, url, *args, **kwargs):
        headers = dict(kwargs.get("headers") or {})
        who = headers.pop(AS_HEADER, None)
        kwargs["headers"] = headers or None
        call = {"method": method.upper(), "url": str(url), "as": who, "params": kwargs.get("params")}
        if kwargs.get("json") is not None:
            call["json"] = kwargs["json"]
        if kwargs.get("files"):
            call["files"] = sorted(kwargs["files"]) if isinstance(kwargs["files"], dict) else "file upload"
        self._calls.append(call)
        try:
            response = super().request(method, url, *args, **kwargs)
        except Exception as exc:  # the app raised instead of answering; the test decides if that's expected
            call["status"], call["body"] = "raised", type(exc).__name__
            raise
        call["status"] = response.status_code
        call["body"] = _short_body(response)
        return response


SECRET_KEYS = {"access_token", "refresh_token", "token", "invite_url"}


def _mask(value: Any) -> Any:
    """Hide tokens so the table stays readable and never shows a credential."""
    if isinstance(value, dict):
        return {k: "<token>" if k in SECRET_KEYS and isinstance(v, str) else _mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask(v) for v in value]
    return value


def _short_body(response, limit: int = 240) -> str:
    content_type = response.headers.get("content-type", "")
    if "json" not in content_type:
        return f"<{content_type or 'no content'}, {len(response.content)} bytes>" if response.content else ""
    text = json.dumps(_mask(response.json()), ensure_ascii=False, separators=(", ", ": "))
    return text if len(text) <= limit else text[: limit - 1] + "…"


def pytest_addoption(parser):
    parser.addoption("--cases", metavar="FILE", help="write one JSON line per test for the test-case table")


def pytest_configure(config):
    config.addinivalue_line("markers", "api(route): the request this test is about, e.g. 'POST /api/v1/auth/login'")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and report.failed):
        item.stash[OUTCOME] = "Pass" if report.passed else "Fail"
        if report.failed:
            item.stash[FAILURE] = report.longreprtext.strip().splitlines()[-1][:240]


def pytest_runtest_teardown(item):
    path = item.config.getoption("--cases")
    if not path or OUTCOME not in item.stash:
        return
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as out:
        out.write(json.dumps(_case(item), ensure_ascii=False) + "\n")


def _case(item) -> dict[str, Any]:
    doc = (item.function.__doc__ or "").strip()
    expected = " ".join(doc.split("\n\n")[0].split()) if doc else ""
    case: dict[str, Any] = {
        "id": item.nodeid,
        "file": item.path.name,
        "test": item.name,
        "expected": expected,
        "result": item.stash[OUTCOME],
    }
    calls = item.stash.get(CALLS, [])
    marker = item.get_closest_marker("api")
    chosen = None
    if marker:
        case["api"] = marker.args[0]
        method, _, route = marker.args[0].partition(" ")
        chosen = next((c for c in reversed(calls) if c["method"] == method and c.get("route") == route), None)
    elif calls:
        chosen = calls[-1]
        case["api"] = f"{chosen['method']} {chosen.get('route', chosen['url'])}"
    if chosen:
        case["inputs"] = _inputs(chosen)
        case["actual"] = f"{chosen['status']} {chosen['body']}".strip()
    else:
        case.setdefault("api", item.module.__name__.removeprefix("test_"))
        params = getattr(getattr(item, "callspec", None), "params", {})
        case["inputs"] = ", ".join(f"{k}={v!r}" for k, v in params.items())
        case["actual"] = "As expected" if case["result"] == "Pass" else item.stash.get(FAILURE, "Failed")
    if case["result"] == "Fail" and FAILURE in item.stash:
        case["failure"] = item.stash[FAILURE]
    return case


def _inputs(call: dict[str, Any]) -> str:
    parts = [f"{call['method']} {call['url']}"]
    if call.get("params"):
        parts.append("query " + json.dumps(call["params"], ensure_ascii=False))
    if "json" in call:
        parts.append("body " + json.dumps(call["json"], ensure_ascii=False))
    if call.get("files"):
        parts.append(f"files {call['files']}")
    parts.append(f"as {call['as']}" if call.get("as") else "no sign-in")
    return "; ".join(parts)
