# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Protocol Hermit <protocolhermit@gmail.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""Async Subprocess Supervisor."""
import asyncio
from pathlib import Path
from typing import Dict, List, Optional


async def _terminate_proc(proc: asyncio.subprocess.Process, timeout: float = 1.0) -> None:
    if proc.returncode is not None:
        return
    try:
        proc.terminate()
    except ProcessLookupError:
        return
    try:
        await asyncio.wait_for(proc.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            pass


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
        existing = self.processes.get(name)
        if existing is not None and existing.returncode is None:
            await _terminate_proc(existing)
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
            await _terminate_proc(proc)
        self.processes.clear()
