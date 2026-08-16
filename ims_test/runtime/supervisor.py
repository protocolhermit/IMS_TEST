"""Async Subprocess Supervisor."""
import asyncio
from typing import Dict, List


class ProcessSupervisor:
    def __init__(self):
        self.processes: Dict[str, asyncio.subprocess.Process] = {}

    async def spawn_daemon(self, name: str, cmd: List[str]) -> asyncio.subprocess.Process:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self.processes[name] = proc
        return proc

    async def terminate_all(self):
        for name, proc in list(self.processes.items()):
            if proc.returncode is None:
                try:
                    proc.terminate()
                    await asyncio.wait_for(proc.wait(), timeout=1.0)
                except Exception:
                    proc.kill()
        self.processes.clear()
