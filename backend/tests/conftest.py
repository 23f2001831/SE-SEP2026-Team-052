import os

os.environ["TESTING"] = "1"
os.environ["LLM_MODE"] = "fake"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["OPEN_ROLE_SIGNUP"] = "1"

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from app.core.deps import get_db
from app.main import app
from app.models.base import Base


@pytest_asyncio.fixture(autouse=True)
def _reset_rate_limits():
    # Limits are per-IP and every test client is 127.0.0.1.
    from app.core.limiter import limiter

    limiter.reset()
    yield


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


async def register_user(client, email, password="pass1234", role="creator"):
    resp = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "role": role},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def make_campaign(client, token, **kwargs):
    payload = {
        "title": "Launch",
        "brief": "Launch the new product",
        "objectives": "Awareness",
        "channels": ["blog", "linkedin"],
    }
    payload.update(kwargs)
    resp = await client.post(
        "/api/v1/campaigns", json=payload, headers=auth_headers(token)
    )
    assert resp.status_code == 201, resp.text
    return resp.json()
