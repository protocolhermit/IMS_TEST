"""FreeSWITCH Sandbox SUT Adapter."""
from pathlib import Path
from typing import Optional
import asyncio
from .base import BaseSUTAdapter
from ims_test.network.probe import probe_socket


class FreeSwitchAdapter(BaseSUTAdapter):
    def __init__(self, conf_dir: Path, sip_port: int = 5080):
        self.conf_dir = conf_dir
        self.sip_port = sip_port
        self.proc: Optional[asyncio.subprocess.Process] = None

    async def start(self):
        if not self.conf_dir.exists():
            return
        self.proc = await asyncio.create_subprocess_exec(
            "freeswitch", "-nonat", "-conf", str(self.conf_dir),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

    async def stop(self):
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=2.0)
            except Exception:
                self.proc.kill()

    async def is_healthy(self) -> bool:
        return await probe_socket("127.0.0.1", self.sip_port)
