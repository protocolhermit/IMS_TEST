"""Network Manager supporting IP Aliases, Netns, and Port Multiplexing."""
import ipaddress
import socket
import subprocess
from typing import Dict, Iterable, List, Optional, Tuple

MODES = ("port", "alias")


class NetworkError(RuntimeError):
    """Raised when the requested network layout cannot be provisioned."""


def _is_local(ip: str) -> bool:
    """True if this host can already bind `ip` (e.g. 127.0.0.0/8 on lo)."""
    family = socket.AF_INET6 if ipaddress.ip_address(ip).version == 6 else socket.AF_INET
    with socket.socket(family, socket.SOCK_DGRAM) as s:
        try:
            s.bind((ip, 0))
            return True
        except OSError:
            return False


class NetworkManager:
    """Manages port allocation and network isolation modes for test actors.

    port:  every actor gets a sequential port >= 20000 (rootless).
    alias: every actor keeps its declared ip:port; declared IPs not already
           bindable are added to `lo` as host routes for the run (needs root).
    """

    def __init__(self, mode: str = "port", interface: str = "lo"):
        if mode not in MODES:
            raise ValueError(f"unsupported net mode {mode!r} (supported: {', '.join(MODES)})")
        self.mode = mode
        self.interface = interface
        self.allocated_ports: Dict[str, int] = {}
        self.added_aliases: List[str] = []
        self._next_port = 20000

    def allocate_port(self, actor_name: str, requested_port: int) -> int:
        """Allocate a port for the given actor according to network mode."""
        if self.mode == "alias":
            return requested_port

        if actor_name not in self.allocated_ports:
            self.allocated_ports[actor_name] = self._next_port
            self._next_port += 1

        return self.allocated_ports[actor_name]

    def provision(self, endpoints: Iterable[Tuple[str, str, int]]) -> None:
        """Alias mode: add every (actor, ip, port) endpoint's IP to the interface.

        Fails before touching the interface if two actors share an ip:port, since
        in alias mode nobody is moved off their declared port to dodge a clash.
        """
        if self.mode != "alias":
            return
        endpoints = list(endpoints)
        owner: Dict[Tuple[str, int], str] = {}
        for actor, ip, port in endpoints:
            ipaddress.ip_address(ip)  # reject hostnames/garbage up front
            if (ip, port) in owner:
                raise NetworkError(
                    f"alias mode: {actor} and {owner[(ip, port)]} both bind {ip}:{port}; "
                    "give them distinct IPs in the topology"
                )
            owner[(ip, port)] = actor

        try:
            for ip in dict.fromkeys(ip for _, ip, _ in endpoints):
                if _is_local(ip):
                    continue
                prefix = 128 if ipaddress.ip_address(ip).version == 6 else 32
                self._ip("addr", "add", f"{ip}/{prefix}", "dev", self.interface)
                self.added_aliases.append(f"{ip}/{prefix}")
        except NetworkError:
            self.cleanup()
            raise

    def _ip(self, *args: str) -> None:
        try:
            r = subprocess.run(["ip", *args], capture_output=True, text=True)
        except FileNotFoundError as e:
            raise NetworkError("alias mode needs iproute2's `ip` on PATH") from e
        if r.returncode != 0:
            raise NetworkError(
                f"`ip {' '.join(args)}` failed: {r.stderr.strip()} "
                "(alias mode needs root / CAP_NET_ADMIN, e.g. sudo .venv/bin/ims-test run ...)"
            )

    def cleanup(self) -> Optional[str]:
        """Release ports and remove only the aliases this run added.

        Returns an error string if some alias could not be removed, else None.
        """
        self.allocated_ports.clear()
        errors = []
        while self.added_aliases:
            cidr = self.added_aliases.pop()
            try:
                self._ip("addr", "del", cidr, "dev", self.interface)
            except NetworkError as e:
                errors.append(str(e))
        return "; ".join(errors) or None
