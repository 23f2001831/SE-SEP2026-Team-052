class BasePublisher:
    name = "base"

    async def publish(self, piece_id: str, body: str) -> tuple[bool, str]:
        raise NotImplementedError
