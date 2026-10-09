import httpx

from .base import BaseProvider, ProviderError


def _get_settings():
    from app.core.config import settings

    return settings


class GroqProvider(BaseProvider):
    name = "groq"

    def __init__(self, model: str):
        self.model = model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        settings = _get_settings()
        if not settings.GROQ_API_KEY:
            raise ProviderError("missing GROQ_API_KEY", status=401)
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={"model": self.model, "messages": messages},
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise ProviderError(f"groq timeout: {exc}", status=599)
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"groq error: {exc}", status=exc.response.status_code
            )


__all__ = ["GroqProvider"]
