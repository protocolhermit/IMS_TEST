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
            self.proc.terminate()
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=1.0)
            except Exception:
                self.proc.kill()
