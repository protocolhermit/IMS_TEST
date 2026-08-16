"""Process synchronization barrier."""
import asyncio


class SyncBarrier:
    def __init__(self, expected_count: int):
        self.expected_count = expected_count
        self._event = asyncio.Event()
        self._current_count = 0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            self._current_count += 1
            if self._current_count >= self.expected_count:
                self._event.set()
        await self._event.wait()
