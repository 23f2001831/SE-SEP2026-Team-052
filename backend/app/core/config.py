from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    JWT_SECRET: str = "dev-secret-change-me"
    ACCESS_EXPIRE_MIN: int = 30
    REFRESH_EXPIRE_DAYS: int = 7

    OPENROUTER_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""

    LLM_MODE: str = "fake"
    LLM_TIERS: str = (
        "openrouter:meta-llama/llama-3.2-3b-instruct:free,"
        "openrouter:mistralai/mistral-7b-instruct:free,"
        "gemini:gemini-1.5-flash,"
        "groq:llama-3.1-8b-instant"
    )
    CORS_ORIGINS: str = "*"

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
