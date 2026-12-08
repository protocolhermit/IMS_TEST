"""Async Subprocess Supervisor."""
import asyncio
from pathlib import Path
from typing import Dict, List, Optional


class ProcessSupervisor:
    def __init__(self):
        self.processes: Dict[str, asyncio.subprocess.Process] = {}

    async def spawn_daemon(
        self, name: str, cmd: List[str], log_path: Optional[Path] = None
    ) -> asyncio.subprocess.Process:
        """With log_path, stdout+stderr go to that file. Use it for anything
        long-running whose output nobody reads while it runs (sipp redraws its
        screen to stdout constantly): an unread PIPE fills at 64 KiB and
        blocks the child."""
        if log_path is not None:
            with open(log_path, "wb") as log:
                proc = await asyncio.create_subprocess_exec(*cmd, stdout=log, stderr=asyncio.subprocess.STDOUT)
        else:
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
