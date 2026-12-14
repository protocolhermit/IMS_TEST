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

"""Network Manager supporting IP Aliases, Netns, and Port Multiplexing."""
import ipaddress
import re
import socket
import subprocess
from typing import Callable, Dict, Iterable, List, Optional, Tuple

MODES = ("port", "alias", "netns")
BRIDGE = "ims-br0"
NFT_TABLE = "ims_test"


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


def is_loopback(ip: str) -> bool:
    return ipaddress.ip_address(ip).is_loopback


class NetworkManager:
    """Manages port allocation and network isolation modes for test actors.

    port:  every actor gets a sequential port >= 20000 (rootless).
    alias: every actor keeps its declared ip:port; declared IPs not already
           bindable are added to `lo` as host routes for the run (needs root).
    netns: every actor with a non-loopback IP runs in its own network
           namespace, wired by a veth pair to bridge `ims-br0`; the bridge
           holds a .254 gateway per /24 that DNATs to the host's 127.0.0.1, so
           a namespaced actor reaches a SUT bound to loopback (needs root).
           Loopback actors stay in the host namespace -- loopback is
           per-namespace, and a SUT that dials 127.0.0.1 can only find them there.
    """

    def __init__(self, mode: str = "port", interface: str = "lo"):
        if mode not in MODES:
            raise ValueError(f"unsupported net mode {mode!r} (supported: {', '.join(MODES)})")
        self.mode = mode
        self.interface = interface
        self.allocated_ports: Dict[str, int] = {}
        self.added_aliases: List[str] = []
        self.namespaces: Dict[str, str] = {}  # actor -> netns name
        self.gateways: Dict[str, str] = {}    # actor -> its bridge gateway IP
        self._undo: List[Callable[[], None]] = []
        self._next_port = 20000

    def allocate_port(self, actor_name: str, requested_port: int) -> int:
        """Allocate a port for the given actor according to network mode."""
        if self.mode in ("alias", "netns"):
            return requested_port

        if actor_name not in self.allocated_ports:
            self.allocated_ports[actor_name] = self._next_port
            self._next_port += 1

        return self.allocated_ports[actor_name]

    @property
    def capture_interfaces(self) -> str:
        """Interfaces dumpcap should listen on (comma-separated)."""
        return f"lo,{BRIDGE}" if self.namespaces else "lo"

    def provision(self, endpoints: Iterable[Tuple[str, str, int]]) -> None:
        """Set up the network for every (actor, ip, port) endpoint.

        Fails before touching the host if two actors share an ip:port, since in
        alias/netns mode nobody is moved off their declared port to dodge a clash.
        Rolls back everything it did if a later step fails.
        """
        if self.mode == "port":
            return
        endpoints = list(endpoints)
        owner: Dict[Tuple[str, int], str] = {}
        for actor, ip, port in endpoints:
            ipaddress.ip_address(ip)  # reject hostnames/garbage up front
            if (ip, port) in owner:
                raise NetworkError(
                    f"{self.mode} mode: {actor} and {owner[(ip, port)]} both bind {ip}:{port}; "
                    "give them distinct IPs in the topology"
                )
            owner[(ip, port)] = actor

        try:
            if self.mode == "alias":
                self._provision_alias(endpoints)
            else:
                self._provision_netns(endpoints)
        except NetworkError:
            self.cleanup()
            raise

    def _provision_alias(self, endpoints: List[Tuple[str, str, int]]) -> None:
        for ip in dict.fromkeys(ip for _, ip, _ in endpoints):
            if _is_local(ip):
                continue
            prefix = 128 if ipaddress.ip_address(ip).version == 6 else 32
            cidr = f"{ip}/{prefix}"
            self._ip("addr", "add", cidr, "dev", self.interface)
            self.added_aliases.append(cidr)
            self._undo.append(lambda c=cidr: self._ip("addr", "del", c, "dev", self.interface))

    def _provision_netns(self, endpoints: List[Tuple[str, str, int]]) -> None:
        actor_ip: Dict[str, str] = {}
        for actor, ip, _ in endpoints:
            if not is_loopback(ip):
                actor_ip.setdefault(actor, ip)
        if not actor_ip:
            return

        ip_owner: Dict[str, str] = {}
        gateway: Dict[str, str] = {}
        for actor, ip in actor_ip.items():
            addr = ipaddress.ip_address(ip)
            if addr.version != 4:
                raise NetworkError(f"netns mode: {actor} has {ip}; only IPv4 is supported")
            if ip in ip_owner:
                raise NetworkError(
                    f"netns mode: {actor} and {ip_owner[ip]} both use {ip}; "
                    "each namespaced actor needs its own IP"
                )
            ip_owner[ip] = actor
            # ponytail: fixed /24 with the gateway on .254; make the prefix a
            # topology field if a scenario ever needs a different subnet shape.
            net = ipaddress.ip_network(f"{ip}/24", strict=False)
            if addr == net.network_address or addr == net.broadcast_address:
                raise NetworkError(
                    f"netns mode: {actor} uses {ip}, which is a /24 network or broadcast address"
                )
            gw = str(net.network_address + 254)
            if ip == gw:
                raise NetworkError(f"netns mode: {actor} uses {ip}, which is reserved for the bridge gateway")
            gateway[actor] = gw

        gws = list(dict.fromkeys(gateway.values()))
        self._ip("link", "add", BRIDGE, "type", "bridge")
        self._undo.append(lambda: self._ip("link", "del", BRIDGE))
        for gw in gws:
            self._ip("addr", "add", f"{gw}/24", "dev", BRIDGE)
        self._ip("link", "set", BRIDGE, "up")
        # Lets packets DNAT'd to 127.0.0.1 in, and the SUT's loopback-sourced
        # replies out, over the bridge. Vanishes with the bridge.
        self._sysctl(f"net/ipv4/conf/{BRIDGE}/route_localnet", "1")
        self._nft(
            f"table ip {NFT_TABLE}\n"
            f"flush table ip {NFT_TABLE}\n"
            f"table ip {NFT_TABLE} {{\n"
            "  chain prerouting {\n"
            "    type nat hook prerouting priority -100; policy accept;\n"
            f'    iifname "{BRIDGE}" ip daddr {{ {", ".join(gws)} }} dnat to 127.0.0.1\n'
            "  }\n"
            "}\n"
        )
        self._undo.append(lambda: self._nft(f"delete table ip {NFT_TABLE}\n"))

        used_ns: set = set()
        for i, (actor, ip) in enumerate(actor_ip.items()):
            base_ns = "ims-" + (re.sub(r"[^a-z0-9]+", "-", actor.lower()).strip("-") or str(i))
            ns = base_ns if base_ns not in used_ns else f"{base_ns}-{i}"
            used_ns.add(ns)
            host_if, ns_if = f"imsv{i}", f"imsp{i}"  # veth names cap at 15 chars
            self._ip("netns", "add", ns)
            self._undo.append(lambda n=ns: self._ip("netns", "del", n))  # takes its veth pair with it
            self._ip("link", "add", host_if, "type", "veth", "peer", "name", ns_if, "netns", ns)
            self._ip("link", "set", host_if, "master", BRIDGE, "up")
            self._ip("-n", ns, "link", "set", "lo", "up")
            self._ip("-n", ns, "addr", "add", f"{ip}/24", "dev", ns_if)
            self._ip("-n", ns, "link", "set", ns_if, "up")
            self._ip("-n", ns, "route", "add", "default", "via", gateway[actor])
            self.namespaces[actor] = ns
            self.gateways[actor] = gateway[actor]

    def wrap(self, actor: str, cmd: List[str]) -> List[str]:
        """Prefix `cmd` so it runs inside the actor's namespace, if it has one."""
        ns = self.namespaces.get(actor)
        return ["ip", "netns", "exec", ns, *cmd] if ns else cmd

    def sut_host_for(self, actor: str, host: str) -> str:
        """The address `actor` must dial to reach a SUT at `host`.

        A namespaced actor can't see the host's loopback; it dials its bridge
        gateway instead, which DNATs to 127.0.0.1. Non-loopback SUT hosts are
        returned unchanged (reaching those from a namespace would also need
        forwarding/masquerade on the host, which this does not set up).
        """
        if actor in self.gateways and is_loopback(host):
            return self.gateways[actor]
        return host

    def _ip(self, *args: str) -> None:
        self._run(["ip", *args])

    def _nft(self, script: str) -> None:
        self._run(["nft", "-f", "-"], stdin=script)

    def _sysctl(self, key: str, value: str) -> None:
        try:
            with open(f"/proc/sys/{key}", "w") as f:
                f.write(value)
        except OSError as e:
            raise NetworkError(f"setting {key.replace('/', '.')}={value} failed: {e}") from e

    def _run(self, cmd: List[str], stdin: Optional[str] = None) -> None:
        try:
            r = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
        except FileNotFoundError as e:
            raise NetworkError(f"{self.mode} mode needs `{cmd[0]}` on PATH") from e
        if r.returncode != 0:
            raise NetworkError(
                f"`{' '.join(cmd)}` failed: {r.stderr.strip()} "
                f"({self.mode} mode needs root / CAP_NET_ADMIN, e.g. sudo .venv/bin/ims-test run ...; "
                f"a crashed earlier run may have left {BRIDGE} / ims-* namespaces behind)"
            )

    def cleanup(self) -> Optional[str]:
        """Release ports and undo, newest first, everything provision() set up.

        Returns an error string if some step could not be undone, else None.
        """
        self.allocated_ports.clear()
        errors = []
        while self._undo:
            try:
                self._undo.pop()()
            except NetworkError as e:
                errors.append(str(e))
        self.added_aliases.clear()
        self.namespaces.clear()
        self.gateways.clear()
        return "; ".join(errors) or None
