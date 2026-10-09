from .base import BasePublisher


class LinkedinStubPublisher(BasePublisher):
    name = "linkedin"

    async def publish(self, piece_id: str, body: str) -> tuple[bool, str]:
        raise NotImplementedError("stub for later")
