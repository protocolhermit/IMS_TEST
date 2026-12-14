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

"""Live Packet Capture & Slicer."""
from pathlib import Path
import asyncio

class PacketCapture:
    def __init__(self, output_pcap: Path, interface: str = "lo", filter_expr: str = ""):
        self.output_pcap = output_pcap
        self.interface = interface
        self.filter_expr = filter_expr
        self.proc: asyncio.subprocess.Process | None = None

    async def start(self):
        cmd = ["dumpcap"]
        for iface in self.interface.split(","):  # "lo,ims-br0" -> one pcapng, both interfaces
            cmd += ["-i", iface]
        cmd += ["-w", str(self.output_pcap), "-q"]
        if self.filter_expr:
            cmd.extend(["-f", self.filter_expr])
        try:
            self.proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        except FileNotFoundError:
            # Fallback if dumpcap is not installed
            self.proc = None

    async def stop(self):
        if self.proc and self.proc.returncode is None:
            try:
                self.proc.terminate()
            except ProcessLookupError:
                return
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=1.0)
            except asyncio.TimeoutError:
                try:
                    self.proc.kill()
                except ProcessLookupError:
                    return
                try:
                    await asyncio.wait_for(self.proc.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    pass
