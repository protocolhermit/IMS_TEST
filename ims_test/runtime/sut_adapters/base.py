"""Base SUT Adapter class."""
from abc import ABC, abstractmethod


class BaseSUTAdapter(ABC):
    @abstractmethod
    async def start(self):
        pass

    @abstractmethod
    async def stop(self):
        pass

    @abstractmethod
    async def is_healthy(self) -> bool:
        pass
