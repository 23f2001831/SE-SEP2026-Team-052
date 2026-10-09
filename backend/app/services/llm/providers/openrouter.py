import httpx

from .base import BaseProvider, ProviderError


def _get_settings():
    from app.core.config import settings

    return settings


class OpenRouterProvider(BaseProvider):
    name = "openrouter"

    def __init__(self, model: str):
        self.model = model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        settings = _get_settings()
        if not settings.OPENROUTER_API_KEY:
            raise ProviderError("missing OPENROUTER_API_KEY", status=401)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "http://localhost:5173",
                        "X-Title": "SE Studio",
                    },
                    json={"model": self.model, "messages": messages},
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise ProviderError(f"openrouter timeout: {exc}", status=599)
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"openrouter error: {exc}", status=exc.response.status_code
            )


__all__ = ["OpenRouterProvider"]
