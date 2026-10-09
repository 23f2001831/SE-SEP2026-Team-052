class ProviderError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class BaseProvider:
    name = "base"

    async def generate(self, prompt: str, system: str | None = None) -> str:
        raise NotImplementedError
