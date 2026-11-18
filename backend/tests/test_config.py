"""Settings: database drivers the app can use, and backend/.env handling."""

import pytest

from app.core import config


@pytest.mark.parametrize("raw, expected", [
    ("postgresql+asyncpg://postgres:postgres@localhost:5432/studio",
     "postgresql+psycopg://postgres:postgres@localhost:5432/studio"),
    ("postgres://vibe:vibe@db:5432/vibe", "postgresql+psycopg://vibe:vibe@db:5432/vibe"),
    ("postgresql://vibe:vibe@localhost/vibe", "postgresql+psycopg://vibe:vibe@localhost/vibe"),
    ("postgresql+psycopg2://vibe@localhost/vibe", "postgresql+psycopg://vibe@localhost/vibe"),
    ("postgresql+psycopg://vibe@localhost/vibe", "postgresql+psycopg://vibe@localhost/vibe"),
    ("sqlite+aiosqlite:///./vibe.db", "sqlite:///./vibe.db"),
    ("sqlite:///./vibe.db", "sqlite:///./vibe.db"),
])
def test_database_url_uses_an_installed_driver(raw, expected):
    """Async or other drivers become psycopg (PostgreSQL) or the built-in one (SQLite); others are kept."""
    assert config.database_url(raw) == expected


def test_settings_swap_an_asyncpg_url(monkeypatch):
    """DATABASE_URL from the old test-demo .env loads as a psycopg URL instead of failing on asyncpg."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/studio")
    assert config.load_settings().database_url == "postgresql+psycopg://postgres:postgres@localhost:5432/studio"

