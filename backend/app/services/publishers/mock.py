import asyncio

from .base import BasePublisher


class MockPublisher(BasePublisher):
    name = "mock"

    async def publish(self, piece_id: str, body: str) -> tuple[bool, str]:
        await asyncio.sleep(0.01)
        return True, f"mock-published:{piece_id}"
