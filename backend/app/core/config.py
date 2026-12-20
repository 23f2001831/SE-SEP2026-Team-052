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
    max_post_image_bytes: int
    max_request_bytes: int
    docs_enabled: bool
    publish_interval_seconds: int
    cloudflare_api_token: str
    cloudflare_image_model: str
    llm_providers: list[str]
    llm_timeout_seconds: int
    provider_keys: dict[str, str] = field(default_factory=dict)
    provider_models: dict[str, str] = field(default_factory=dict)
    # Which provider each AI role asks first (the writer-critic loop). The critic prefers a
    # different provider from the writer, so a model never grades its own writing.
    writer_providers: list[str] = field(default_factory=list)
    critic_providers: list[str] = field(default_factory=list)
    # Post images (AI option): services tried in this order. One runs when it has what it needs
    # (a key, and for Cloudflare an account id; OpenRouter also needs a model, as its images cost credit).
    image_providers: list[str] = field(default_factory=list)
    image_keys: dict[str, str] = field(default_factory=dict)
    image_models: dict[str, str] = field(default_factory=dict)
    cloudflare_account_id: str = ""
    image_timeout_seconds: int = 90
    # Vision models on OpenRouter that check AI images, asked in this order (free ones by default)
    image_critic_models: list[str] = field(default_factory=list)
    max_image_bytes: int = 5 * 1024 * 1024
    # Real social networks: the API versions we call (both networks retire old versions, so these can be bumped)
    linkedin_api_version: str = "202609"
    facebook_graph_version: str = "v24.0"
    social_timeout_seconds: int = 20
    # Where the internet reaches this API (a deployed server, or a tunnel such as `ngrok http 8000`).
    # Instagram fetches a post's image from here; without it, Instagram stays on the simulator.
    public_base_url: str = ""
    # Cloudflare R2, for uploaded files on a server whose disk doesn't last (Render's free plan). All four set:
    # files go to the bucket; any missing: files go to UPLOAD_DIR.
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = ""
    # Sign in with Google: the OAuth client id (Google Cloud > Credentials). Empty: no Google sign-in.
    google_client_id: str = ""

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

    def warnings(self) -> list[str]:
        """Settings that work in production but are probably not what was meant."""
        found = []
        if self.database_url.startswith("sqlite"):
            found.append("DATABASE_URL is SQLite; use PostgreSQL when more than one person uses the app")
        if not any(self.provider_keys.values()):
            found.append("no AI provider key is set, so every answer comes from the offline writer")
        return found


def load_settings() -> Settings:
    _load_dotenv(BACKEND_DIR / ".env")
    app_env = _str("APP_ENV", "development").lower()
    settings = Settings(
        app_env=app_env,
        database_url=_anchored(database_url(_str("DATABASE_URL", f"sqlite:///{BACKEND_DIR / 'vibe.db'}"))),
        secret_key=_str("SECRET_KEY", DEV_SECRET),
        access_token_minutes=_int("ACCESS_TOKEN_MINUTES", 30),
        refresh_token_days=_int("REFRESH_TOKEN_DAYS", 14),
        invite_days=_int("INVITE_DAYS", 7),
        cors_origins=_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,"
                                            "http://127.0.0.1:8000"),
        upload_dir=BACKEND_DIR / _str("UPLOAD_DIR", "uploads"),
        max_logo_bytes=_int("MAX_LOGO_BYTES", 2 * 1024 * 1024),
        max_post_image_bytes=_int("MAX_POST_IMAGE_BYTES", 5 * 1024 * 1024),
        # Any other request body (JSON); uploads get the logo limit plus room for the form fields.
        max_request_bytes=_int("MAX_REQUEST_BYTES", 1024 * 1024),
        # /docs, /redoc and /openapi.json: on for local work, off in production unless DOCS_ENABLED=true.
        docs_enabled=_str("DOCS_ENABLED", "false" if app_env == "production" else "true").lower() == "true",
        # How often the scheduler publishes posts whose time has come; 0 turns it off.
        publish_interval_seconds=_int("PUBLISH_INTERVAL_SECONDS", 10),
        cloudflare_api_token=_str("CLOUDFLARE_API_TOKEN", ""),
        cloudflare_image_model=_str("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
        # Tried in this order; providers without an API key are skipped, and
        # "fake" (offline, deterministic) always answers last.
        llm_providers=_list("LLM_PROVIDERS", "openrouter,groq,gemini"),
        llm_timeout_seconds=_int("LLM_TIMEOUT_SECONDS", 30),
        provider_keys={
            "openrouter": _str("OPENROUTER_API_KEY", ""),
            "groq": _str("GROQ_API_KEY", ""),
            "gemini": _str("GEMINI_API_KEY", ""),
            # The critic's own Groq model: the same key, a different model family from the writer's, so it is fast
            # and still doesn't grade its own writing.
            "groq_critic": _str("GROQ_API_KEY", ""),
        },
        provider_models={
            "openrouter": _str("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"),
            "groq": _str("GROQ_MODEL", "openai/gpt-oss-20b"),
            "gemini": _str("GEMINI_MODEL", "gemini-3.6-flash"),
            "groq_critic": _str("GROQ_CRITIC_MODEL", "qwen/qwen3.8-27b"),
        },
        writer_providers=_list("WRITER_PROVIDERS", "gemini,groq,openrouter"),
        critic_providers=_list("CRITIC_PROVIDERS", "groq_critic,openrouter,gemini"),
        image_providers=_list("IMAGE_PROVIDERS", "cloudflare,together,openrouter,pollinations"),
        image_keys={
            "cloudflare": _str("CLOUDFLARE_API_TOKEN", ""),
            "together": _str("TOGETHER_API_KEY", ""),
            "openrouter": _str("OPENROUTER_API_KEY", ""),
            "pollinations": _str("POLLINATIONS_API_KEY", ""),  # optional: without one it still works, watermarked
        },
        image_models={
            "cloudflare": _str("CLOUDFLARE_IMAGE_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
            "together": _str("TOGETHER_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell-Free"),
            "openrouter": _str("OPENROUTER_IMAGE_MODEL", ""),  # paid: e.g. google/gemini-3.1-flash-lite-image
            "pollinations": _str("POLLINATIONS_IMAGE_MODEL", "flux"),
        },
        cloudflare_account_id=_str("CLOUDFLARE_ACCOUNT_ID", ""),
        image_timeout_seconds=_int("IMAGE_TIMEOUT_SECONDS", 90),
        image_critic_models=_list("IMAGE_CRITIC_MODELS", "nvidia/nemotron-3.5-super-vl:free,google/gemma-4-31b-it:free"),
        max_image_bytes=_int("MAX_IMAGE_BYTES", 5 * 1024 * 1024),
        linkedin_api_version=_str("LINKEDIN_API_VERSION", "202609"),
        facebook_graph_version=_str("FACEBOOK_GRAPH_VERSION", "v24.0"),
        social_timeout_seconds=_int("SOCIAL_TIMEOUT_SECONDS", 20),
        public_base_url=_str("PUBLIC_BASE_URL", "").rstrip("/"),
        r2_account_id=_str("R2_ACCOUNT_ID", ""),
        r2_access_key_id=_str("R2_ACCESS_KEY_ID", ""),
        r2_secret_access_key=_str("R2_SECRET_ACCESS_KEY", ""),
        r2_bucket=_str("R2_BUCKET", ""),
        google_client_id=_str("GOOGLE_CLIENT_ID", ""),
    )
    if settings.is_production and settings.problems():
        raise RuntimeError("Refusing to start in production: " + "; ".join(settings.problems()))
    return settings


settings = load_settings()
