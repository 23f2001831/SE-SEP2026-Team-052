from .base import BaseProvider, ProviderError


class FakeProvider(BaseProvider):
    """Deterministic provider for tests and offline dev.

    Returns template text: "CORE: <summary> | CHANNEL <ch>: <prompt snippet>".
    Set fail_with to simulate an HTTP failure (e.g. 429) for fallback tests.
    """

    def __init__(self, fail_with: int | None = None, label: str = "fake"):
        self.fail_with = fail_with
        self.name = label

    async def generate(self, prompt: str, system: str | None = None) -> str:
        if self.fail_with is not None:
            raise ProviderError(
                f"fake provider failure (status={self.fail_with})",
                status=self.fail_with,
            )
        snippet = " ".join(prompt.split())[:120]
        channel_bit = snippet[:60]
        return f"CORE: {snippet} | CHANNEL fake: {channel_bit}"
