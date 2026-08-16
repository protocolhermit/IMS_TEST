"""External SUT Adapter."""
from .base import BaseSUTAdapter
from ims_test.network.probe import probe_socket


class ExternalAdapter(BaseSUTAdapter):
    def __init__(self, host: str, sip_port: int):
        self.host = host
        self.sip_port = sip_port

    async def start(self):
        pass

    async def stop(self):
        pass

    async def is_healthy(self) -> bool:
        return await probe_socket(self.host, self.sip_port)
