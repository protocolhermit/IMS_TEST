"""Network Manager supporting IP Aliases, Netns, and Port Multiplexing."""
from typing import Dict


class NetworkManager:
    """Manages port allocation and network isolation modes for test actors."""

    def __init__(self, mode: str = "port"):
        self.mode = mode
        self.allocated_ports: Dict[str, int] = {}
        self._next_port = 20000

    def allocate_port(self, actor_name: str, requested_port: int) -> int:
        """Allocate a port for the given actor according to network mode."""
        if self.mode == "alias":
            return requested_port

        if actor_name not in self.allocated_ports:
            self.allocated_ports[actor_name] = self._next_port
            self._next_port += 1

        return self.allocated_ports[actor_name]

    def cleanup(self):
        """Clean up allocated ports and network resources."""
        self.allocated_ports.clear()
