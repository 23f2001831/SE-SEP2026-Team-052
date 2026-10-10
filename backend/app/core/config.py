from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    JWT_SECRET: str = "dev-secret-change-me"
    ACCESS_EXPIRE_MIN: int = 30
    REFRESH_EXPIRE_DAYS: int = 7

    OPENROUTER_API_KEY: str = ""
    OPENCODE_ZEN_API_KEY: str = ""
    OPENCODE_ZEN_BASE_URL: str = "https://api.opencodezen.com/v1"
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""

    LLM_MODE: str = "real"
    LLM_TIERS: str = (
        "openrouter:nvidia/nemotron-3.5-lightning:free,"
        "openrouter:liquid/lfm-2.5-2.6b:free,"
        "openrouter:apodex/apodex-1.1-mini:free,"
        "fake:fake"
    )
    CORS_ORIGINS: str = "*"

    # "production" turns on startup safety checks.
    APP_ENV: str = "development"
    # Let people pick their own role at sign-up (handy for demos/tests).
    # Off by default: new accounts are creators; admins assign roles.
    OPEN_ROLE_SIGNUP: bool = False

    def unsafe_settings(self) -> list[str]:
        problems = []
        if self.JWT_SECRET in ("dev-secret-change-me", "change-me-to-a-long-random-secret") or len(self.JWT_SECRET) < 32:
            problems.append("JWT_SECRET is a default or shorter than 32 chars")
        if self.CORS_ORIGINS.strip() == "*":
            problems.append("CORS_ORIGINS is '*'")
        if self.OPEN_ROLE_SIGNUP:
            problems.append("OPEN_ROLE_SIGNUP is enabled")
        return problems

    def get_tiers(self) -> list[dict]:
        tiers: list[dict] = []
        for item in self.LLM_TIERS.split(","):
            item = item.strip()
            if not item or ":" not in item:
                continue
            provider, model = item.split(":", 1)
            tiers.append({"provider": provider.strip(), "model": model.strip()})
        return tiers or [{"provider": "fake", "model": "fake"}]

    def cors_list(self) -> list[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
