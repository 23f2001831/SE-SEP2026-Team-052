"""Settings read from environment variables, with safe defaults for local work.

Every setting has a default that runs the API on a laptop with no setup:
a SQLite file next to the backend, and the offline "fake" model. Set the
variables (or put them in backend/.env) to change that. ``APP_ENV=production``
refuses to start with the development secret.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEV_SECRET = "dev-only-secret-change-me-before-deploying-0123456789"


# Drivers this app doesn't install, mapped to the ones it does. The app is
# synchronous: PostgreSQL goes through psycopg 3 and SQLite through the
# standard library, whatever an older .env (such as the asyncpg one from the
# test-demo scaffold) says.
DRIVER_FOR_SCHEME = {
    "postgres": "postgresql+psycopg",
    "postgresql": "postgresql+psycopg",
    "postgresql+asyncpg": "postgresql+psycopg",
    "postgresql+psycopg2": "postgresql+psycopg",
    "postgresql+pg8000": "postgresql+psycopg",
    "sqlite+aiosqlite": "sqlite",
    "sqlite+pysqlite": "sqlite",
}


def database_url(raw: str) -> str:
    """``raw`` with its driver swapped for one the app has installed (see DRIVER_FOR_SCHEME)."""
    scheme, sep, rest = raw.partition("://")
    if not sep:
        return raw
    return f"{DRIVER_FOR_SCHEME.get(scheme.lower(), scheme)}://{rest}"


def _anchored(url: str) -> str:
    """A relative SQLite path, such as sqlite:///./vibe.db, made relative to backend/ instead of the current
    folder, so alembic, the seed and the API use the same file wherever they're started from."""
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        return url
    path = url[len(prefix):]
    if not path or path.startswith(":memory:") or path.startswith("file:") or Path(path).is_absolute():
        return url
    return prefix + str((BACKEND_DIR / path).resolve())


def _load_dotenv(path: Path) -> None:
    """Read KEY=VALUE lines from backend/.env without overriding real env vars.

    Skipped when IGNORE_DOTENV=1, which the tests set so a local .env can't change them.
    """
    if os.getenv("IGNORE_DOTENV") == "1" or not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be a whole number, got {raw!r}") from exc


def _str(name: str, default: str) -> str:
    """The variable's value, or ``default`` when it is unset or blank."""
    return (os.getenv(name) or "").strip() or default


def _list(name: str, default: str) -> list[str]:
    return [item.strip() for item in _str(name, default).split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_env: str
    database_url: str
    secret_key: str
    access_token_minutes: int
    refresh_token_days: int
    invite_days: int
    cors_origins: list[str]
    upload_dir: Path
    max_logo_bytes: int
    llm_providers: list[str]
    llm_timeout_seconds: int
    provider_keys: dict[str, str] = field(default_factory=dict)
    provider_models: dict[str, str] = field(default_factory=dict)
    # Every model to rotate through per provider; provider_models holds the first of each.
    provider_model_lists: dict[str, list[str]] = field(default_factory=dict)
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    image_model: str = "@cf/black-forest-labs/flux-1-schnell"
    image_timeout_seconds: int = 60

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def problems(self) -> list[str]:
        """Settings that are fine on a laptop but unsafe on a shared server."""
        found = []
        if self.secret_key == DEV_SECRET or len(self.secret_key) < 32:
            found.append("SECRET_KEY is the development default or shorter than 32 characters")
        if "*" in self.cors_origins:
            found.append("CORS_ORIGINS allows every origin")
        return found


# Free models per provider, rotated so no single model's rate limit stops the app. Override with
# <PROVIDER>_MODELS (comma-separated) or <PROVIDER>_MODEL (just one). The OpenRouter list is the live
# ":free" catalog of December 2026 (https://openrouter.ai/api/v1/models); free models come and go, and a
# model that answers 404 is set aside for an hour, so a stale entry costs one failed call.
DEFAULT_MODELS = {
    "openrouter": "nvidia/nemotron-3.5-lightning:free,google/gemma-4-31b-it:free,"
                  "nvidia/nemotron-3-ultra-550b-a55b:free,google/gemma-4-26b-a4b-it:free",
    "groq": "openai/gpt-oss-20b,llama-3.3-70b-versatile",
    "gemini": "gemini-3.6-flash",
    "cerebras": "gpt-oss-120b",
    "mistral": "mistral-small-latest",
}


def _models(name: str) -> list[str]:
    """<PROVIDER>_MODELS when set; otherwise the defaults, with <PROVIDER>_MODEL (an older .env's single
    model) moved to the front."""
    prefix = name.upper()
    defaults = _list(f"{prefix}_MODELS", DEFAULT_MODELS[name])
    first = _str(f"{prefix}_MODEL", "")
    if (os.getenv(f"{prefix}_MODELS") or "").strip() or not first:
        return defaults
    return [first, *(m for m in defaults if m != first)]


def load_settings() -> Settings:
    _load_dotenv(BACKEND_DIR / ".env")
    model_lists = {name: _models(name) for name in DEFAULT_MODELS}
    settings = Settings(
        app_env=_str("APP_ENV", "development").lower(),
        database_url=_anchored(database_url(_str("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'vibe.db'}"))),
        secret_key=_str("SECRET_KEY", DEV_SECRET),
        access_token_minutes=_int("ACCESS_TOKEN_MINUTES", 30),
        refresh_token_days=_int("REFRESH_TOKEN_DAYS", 14),
        invite_days=_int("INVITE_DAYS", 7),
        cors_origins=_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,"
                                            "http://127.0.0.1:8000"),
        upload_dir=BACKEND_DIR / _str("UPLOAD_DIR", "uploads"),
        max_logo_bytes=_int("MAX_LOGO_BYTES", 2 * 1024 * 1024),
        # Every model of these providers takes turns answering; providers without an API key are
        # skipped, and "fake" (offline, deterministic) answers only when none of them can.
        llm_providers=_list("LLM_PROVIDERS", "openrouter,groq,gemini,cerebras,mistral"),
        llm_timeout_seconds=_int("LLM_TIMEOUT_SECONDS", 30),
        provider_keys={name: _str(f"{name.upper()}_API_KEY", "") for name in DEFAULT_MODELS},
        provider_models={name: models[0] for name, models in model_lists.items()},
        provider_model_lists=model_lists,
        # Post images: Cloudflare Workers AI. Without both values, image generation answers 503.
        cloudflare_account_id=_str("CLOUDFLARE_ACCOUNT_ID", ""),
        cloudflare_api_token=_str("CLOUDFLARE_API_TOKEN", ""),
        image_model=_str("IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
        image_timeout_seconds=_int("IMAGE_TIMEOUT_SECONDS", 60),
    )
    if settings.is_production and settings.problems():
        raise RuntimeError("Refusing to start in production: " + "; ".join(settings.problems()))
    return settings


settings = load_settings()
