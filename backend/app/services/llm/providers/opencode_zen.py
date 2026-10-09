import httpx

from .base import BaseProvider, ProviderError


def _get_settings():
    from app.core.config import settings

    return settings


class OpenCodeZenProvider(BaseProvider):
    name = "opencode_zen"

    def __init__(self, model: str = "default"):
        self.model = model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        settings = _get_settings()
        api_key = getattr(settings, "OPENCODE_ZEN_API_KEY", "")
        base_url = getattr(settings, "OPENCODE_ZEN_BASE_URL", "https://api.opencodezen.com/v1").rstrip("/")

        if not api_key:
            raise ProviderError("missing OPENCODE_ZEN_API_KEY", status=401)

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        model_name = self.model if self.model and self.model != "default" else "default"

        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                resp = await client.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json={"model": model_name, "messages": messages},
                )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"]
        except httpx.TimeoutException as exc:
            raise ProviderError(f"opencode_zen timeout: {exc}", status=599)
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"opencode_zen error: {exc}", status=exc.response.status_code
            )
        except Exception as exc:
            raise ProviderError(f"opencode_zen unexpected error: {exc}", status=500)


__all__ = ["OpenCodeZenProvider"]
