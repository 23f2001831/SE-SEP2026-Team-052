"""Settings: database drivers the app can use, and backend/.env handling."""

import os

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


def test_dotenv_fills_gaps_but_never_overrides(tmp_path, monkeypatch):
    """A .env value is used only when the variable isn't already set, and not at all with IGNORE_DOTENV=1."""
    env = tmp_path / ".env"
    env.write_text("# comment\nINVITE_DAYS=3\nGROQ_MODEL='from-file'\n", encoding="utf-8")
    monkeypatch.setenv("GROQ_MODEL", "from-shell")
    monkeypatch.setenv("INVITE_DAYS", "7")
    monkeypatch.delenv("INVITE_DAYS")  # unset now, and unset again after the test

    monkeypatch.setenv("IGNORE_DOTENV", "1")
    config._load_dotenv(env)
    assert "INVITE_DAYS" not in os.environ

    monkeypatch.setenv("IGNORE_DOTENV", "0")
    config._load_dotenv(env)
    monkeypatch.setenv("IGNORE_DOTENV", "1")  # so load_settings doesn't read the real backend/.env
    settings = config.load_settings()
    assert settings.invite_days == 3 and settings.provider_models["groq"] == "from-shell"


def test_relative_sqlite_path_is_inside_backend(monkeypatch, tmp_path):
    """sqlite:///./vibe.db means backend/vibe.db wherever the command runs, so alembic, the seed and the API agree."""
    monkeypatch.setenv("IGNORE_DOTENV", "1")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./vibe.db")
    monkeypatch.chdir(tmp_path)
    assert config.load_settings().database_url == f"sqlite:///{config.BACKEND_DIR / 'vibe.db'}"
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    assert config.load_settings().database_url == "sqlite://"


def test_each_provider_rotates_through_several_models(monkeypatch):
    """<PROVIDER>_MODELS lists the models in turn; a single <PROVIDER>_MODEL goes first, before the defaults."""
    monkeypatch.setenv("IGNORE_DOTENV", "1")
    monkeypatch.setenv("OPENROUTER_MODELS", "a:free, b:free")
    monkeypatch.setenv("GROQ_MODEL", "my-model")
    monkeypatch.delenv("GROQ_MODELS", raising=False)
    settings = config.load_settings()
    assert settings.provider_model_lists["openrouter"] == ["a:free", "b:free"]
    assert settings.provider_models["openrouter"] == "a:free"
    groq = settings.provider_model_lists["groq"]
    assert groq[0] == "my-model" and len(groq) > 1 and len(set(groq)) == len(groq)
