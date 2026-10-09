from .base import BasePublisher


class MetaStubPublisher(BasePublisher):
    name = "meta"

    async def publish(self, piece_id: str, body: str) -> tuple[bool, str]:
        raise NotImplementedError("stub for later")
