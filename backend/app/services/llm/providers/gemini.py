import httpx

from .base import BaseProvider, ProviderError


def _get_settings():
    from app.core.config import settings

    return settings


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(self, model: str):
        self.model = model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        settings = _get_settings()
        if not settings.GEMINI_API_KEY:
            raise ProviderError("missing GEMINI_API_KEY", status=401)
        parts = []
        if system:
            parts.append({"text": f"System: {system}"})
        parts.append({"text": prompt})
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={settings.GEMINI_API_KEY}"
        )
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    url, json={"contents": [{"parts": parts}]}
                )
                resp.raise_for_status()
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]
        except httpx.TimeoutException as exc:
            raise ProviderError(f"gemini timeout: {exc}", status=599)
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"gemini error: {exc}", status=exc.response.status_code
            )


__all__ = ["GeminiProvider"]
