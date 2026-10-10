import os
import time

from .providers.base import BaseProvider, ProviderError
from .providers.fake import FakeProvider

RETRYABLE_STATUSES = {429, 500, 502, 503, 504, 599}
COOLDOWN_TTL_SECONDS = 60


class LLMRouter:
    """Tiered LLM router with cooling + fallback + per-attempt logging.

    Tries tiers in order. On 429/5xx/timeout the failing provider is marked
    cooling (TTL) and the next tier is tried. Each attempt is logged to the
    llm_calls table when a db session is provided (best-effort).
    """

    def __init__(
        self,
        tiers: list[dict] | None = None,
        providers: dict[str, BaseProvider] | None = None,
    ):
        from app.core.config import settings

        self._settings = settings
        self.tiers: list[dict] = (
            tiers if tiers is not None else settings.get_tiers()
        )
        self._providers: dict[str, BaseProvider] = dict(providers or {})
        self._cooling: dict[str, float] = {}

    def _is_fake_mode(self) -> bool:
        return (
            self._settings.LLM_MODE.lower() == "fake"
            or os.getenv("TESTING") == "1"
        )

    def _get_provider(self, name: str, model: str) -> BaseProvider:
        cache_key = f"{name}:{model}" if model else name
        if cache_key in self._providers:
            return self._providers[cache_key]
        if name in self._providers:
            return self._providers[name]
        if self._is_fake_mode():
            provider: BaseProvider = FakeProvider(label=name or "fake")
        elif name == "openrouter":
            from .providers.openrouter import OpenRouterProvider

            provider = OpenRouterProvider(model)
        elif name == "gemini":
            from .providers.gemini import GeminiProvider

            provider = GeminiProvider(model)
        elif name in ("opencode_zen", "opencodezen"):
            from .providers.opencode_zen import OpenCodeZenProvider

            provider = OpenCodeZenProvider(model)
        elif name == "groq":
            from .providers.groq import GroqProvider

            provider = GroqProvider(model)
        else:
            provider = FakeProvider(label=name)
        self._providers[cache_key] = provider
        return provider

    def _is_cooling(self, name: str, model: str = "") -> bool:
        keys = [f"{name}:{model}", name] if model else [name]
        for k in keys:
            until = self._cooling.get(k, 0.0)
            if until and until > time.monotonic():
                return True
            if k in self._cooling:
                self._cooling.pop(k, None)
        return False

    def _mark_cooling(self, name: str, model: str = "") -> None:
        expiry = time.monotonic() + COOLDOWN_TTL_SECONDS
        if model and name in ("openrouter", "opencode_zen"):
            self._cooling[f"{name}:{model}"] = expiry
        else:
            self._cooling[name] = expiry

    async def _log_attempt(
        self,
        db,
        *,
        provider: str,
        model: str,
        text: str,
        latency_ms: int,
        fallback_used: bool,
        campaign_id: str | None,
        attempts: list | None = None,
    ) -> None:
        if attempts is not None:
            # Parallel callers can't share one session: collect, caller persists.
            attempts.append(dict(provider=provider, model=model,
                                 tokens=max(1, len(text) // 4) if text else 0,
                                 latency_ms=latency_ms, fallback_used=fallback_used,
                                 campaign_id=campaign_id))
            return
        if db is None:
            return
        try:
            from app.models.content import LLMCall

            tokens = max(1, len(text) // 4) if text else 0
            db.add(
                LLMCall(
                    provider=provider,
                    model=model,
                    tokens=tokens,
                    latency_ms=latency_ms,
                    fallback_used=fallback_used,
                    campaign_id=campaign_id,
                )
            )
            await db.commit()
        except Exception:
            try:
                await db.rollback()
            except Exception:
                pass

    async def generate(
        self,
        prompt: str,
        system: str | None = None,
        campaign_id: str | None = None,
        db=None,
        attempts: list | None = None,
    ) -> str:
        last_error: Exception | None = None
        attempted = 0
        for tier in self.tiers:
            name = tier.get("provider", "")
            model = tier.get("model", "")
            if self._is_cooling(name, model):
                continue
            provider = self._get_provider(name, model)
            start = time.monotonic()
            try:
                text = await provider.generate(prompt, system)
            except ProviderError as exc:
                latency_ms = int((time.monotonic() - start) * 1000)
                await self._log_attempt(
                    db,
                    provider=name,
                    model=model,
                    text="",
                    latency_ms=latency_ms,
                    fallback_used=True,
                    campaign_id=campaign_id,
                    attempts=attempts,
                )
                if exc.status is None or exc.status in RETRYABLE_STATUSES:
                    self._mark_cooling(name, model)
                last_error = exc
                attempted += 1
                continue
            latency_ms = int((time.monotonic() - start) * 1000)
            await self._log_attempt(
                db,
                provider=name,
                model=model,
                text=text,
                latency_ms=latency_ms,
                fallback_used=attempted > 0,
                campaign_id=campaign_id,
                attempts=attempts,
            )
            return text
        if last_error is not None:
            raise last_error
        raise ProviderError("no LLM tiers available")

    def get_health(self) -> list[dict]:
        health = []
        for tier in self.tiers:
            name = tier.get("provider", "")
            model = tier.get("model", "")
            cooling = self._is_cooling(name, model)
            health.append(
                {
                    "provider": name,
                    "model": model,
                    "cooling": cooling,
                    "healthy": not cooling,
                }
            )
        return health


llm_router = LLMRouter()
