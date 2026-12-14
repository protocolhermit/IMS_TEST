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
            try:
                self.proc.terminate()
            except ProcessLookupError:
                return
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                try:
                    self.proc.kill()
                except ProcessLookupError:
                    return
                try:
                    await asyncio.wait_for(self.proc.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    pass

    async def is_healthy(self) -> bool:
        return await probe_socket("127.0.0.1", self.sip_port)
