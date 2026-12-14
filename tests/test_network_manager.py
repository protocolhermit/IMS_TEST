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

import pytest
import asyncio
from ims_test.network.manager import NetworkError, NetworkManager
from ims_test.network.probe import probe_socket

@pytest.mark.asyncio
async def test_network_manager_port_allocation():
    net_mgr = NetworkManager(mode="port")
    port1 = net_mgr.allocate_port("UE_A", 5060)
    port2 = net_mgr.allocate_port("UE_B", 5060)
    assert port1 != port2
    assert port1 > 0 and port2 > 0
    # Same actor should return same port
    assert net_mgr.allocate_port("UE_A", 5060) == port1

    # Cleanup clears allocations
    net_mgr.cleanup()
    assert len(net_mgr.allocated_ports) == 0

@pytest.mark.asyncio
async def test_network_manager_alias_mode():
    net_mgr = NetworkManager(mode="alias")
    port1 = net_mgr.allocate_port("UE_A", 5060)
    port2 = net_mgr.allocate_port("UE_B", 5060)
    assert port1 == 5060
    assert port2 == 5060

@pytest.mark.asyncio
async def test_socket_probe():
    # Start a dummy listener on an ephemeral port
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    assert await probe_socket("127.0.0.1", port, timeout=1.0) is True
    server.close()
    await server.wait_closed()
    assert await probe_socket("127.0.0.1", port, timeout=0.2) is False


def _fake_ip(calls, fail_on=None):
    def run(self, *args):
        calls.append(args)
        if fail_on and fail_on in args:
            raise NetworkError(f"boom {fail_on}")
    return run


def test_alias_provision_adds_only_non_local_ips_and_cleanup_removes_them(monkeypatch):
    calls = []
    monkeypatch.setattr(NetworkManager, "_ip", _fake_ip(calls))
    net_mgr = NetworkManager(mode="alias")
    net_mgr.provision([
        ("UE_A", "10.200.1.10", 5060),
        ("UE_B", "10.200.1.11", 5060),   # same port, different IP: allowed
        ("HSS", "10.200.1.10", 3868),    # same IP twice: one alias
        ("LOCAL", "127.0.0.2", 5060),    # 127/8 is already bindable on lo
    ])
    assert calls == [
        ("addr", "add", "10.200.1.10/32", "dev", "lo"),
        ("addr", "add", "10.200.1.11/32", "dev", "lo"),
    ]
    calls.clear()
    assert net_mgr.cleanup() is None
    assert calls == [
        ("addr", "del", "10.200.1.11/32", "dev", "lo"),
        ("addr", "del", "10.200.1.10/32", "dev", "lo"),
    ]
    assert net_mgr.added_aliases == []


def test_alias_provision_rejects_ip_port_clash_before_touching_lo(monkeypatch):
    calls = []
    monkeypatch.setattr(NetworkManager, "_ip", _fake_ip(calls))
    with pytest.raises(NetworkError, match="UE_B and UE_A both bind 10.200.1.10:5060"):
        NetworkManager(mode="alias").provision([
            ("UE_A", "10.200.1.10", 5060), ("UE_B", "10.200.1.10", 5060),
        ])
    assert calls == []


def test_alias_provision_rolls_back_on_failure(monkeypatch):
    calls = []
    monkeypatch.setattr(NetworkManager, "_ip", _fake_ip(calls, fail_on="10.200.1.11/32"))
    net_mgr = NetworkManager(mode="alias")
    with pytest.raises(NetworkError):
        net_mgr.provision([("A", "10.200.1.10", 1), ("B", "10.200.1.11", 1)])
    assert calls[-1] == ("addr", "del", "10.200.1.10/32", "dev", "lo")
    assert net_mgr.added_aliases == []


def test_port_mode_provision_is_noop_and_bad_mode_rejected(monkeypatch):
    monkeypatch.setattr(NetworkManager, "_ip", lambda *a: pytest.fail("ip called in port mode"))
    NetworkManager(mode="port").provision([("A", "10.200.1.10", 5060), ("B", "10.200.1.10", 5060)])
    with pytest.raises(ValueError):
        NetworkManager(mode="bogus")


def _record_netns(monkeypatch, fail_on=None):
    calls = []
    def ip(self, *args):
        calls.append(("ip",) + args)
        if fail_on and fail_on in args:
            raise NetworkError(f"boom {fail_on}")
    monkeypatch.setattr(NetworkManager, "_ip", ip)
    monkeypatch.setattr(NetworkManager, "_nft", lambda self, script: calls.append(("nft", script)))
    monkeypatch.setattr(NetworkManager, "_sysctl", lambda self, k, v: calls.append(("sysctl", k, v)))
    return calls


def test_netns_isolates_non_loopback_actors_and_cleans_up(monkeypatch):
    calls = _record_netns(monkeypatch)
    net_mgr = NetworkManager(mode="netns")
    net_mgr.provision([
        ("S_CSCF_STUB", "10.200.1.10", 5060),
        ("UE_B", "10.200.1.11", 5060),
        ("HSS", "127.0.0.1", 3868),  # loopback: stays in the host namespace
    ])
    assert net_mgr.namespaces == {"S_CSCF_STUB": "ims-s-cscf-stub", "UE_B": "ims-ue-b"}
    assert net_mgr.gateways == {"S_CSCF_STUB": "10.200.1.254", "UE_B": "10.200.1.254"}
    assert ("ip", "link", "add", "ims-br0", "type", "bridge") in calls
    assert [c for c in calls if c[:3] == ("ip", "addr", "add")] == [("ip", "addr", "add", "10.200.1.254/24", "dev", "ims-br0")]
    assert ("sysctl", "net/ipv4/conf/ims-br0/route_localnet", "1") in calls
    nft = [c[1] for c in calls if c[0] == "nft"][0]
    assert 'iifname "ims-br0" ip daddr { 10.200.1.254 } dnat to 127.0.0.1' in nft
    assert ("ip", "-n", "ims-s-cscf-stub", "addr", "add", "10.200.1.10/24", "dev", "imsp0") in calls
    assert ("ip", "-n", "ims-ue-b", "route", "add", "default", "via", "10.200.1.254") in calls
    assert not any("127.0.0.1" in c for c in calls if c[0] == "ip")

    assert net_mgr.wrap("S_CSCF_STUB", ["sipp", "-x"]) == ["ip", "netns", "exec", "ims-s-cscf-stub", "sipp", "-x"]
    assert net_mgr.wrap("HSS", ["x"]) == ["x"]
    assert net_mgr.sut_host_for("S_CSCF_STUB", "127.0.0.1") == "10.200.1.254"
    assert net_mgr.sut_host_for("S_CSCF_STUB", "192.0.2.5") == "192.0.2.5"
    assert net_mgr.sut_host_for("HSS", "127.0.0.1") == "127.0.0.1"
    assert net_mgr.capture_interfaces == "lo,ims-br0"

    calls.clear()
    assert net_mgr.cleanup() is None
    assert calls == [
        ("ip", "netns", "del", "ims-ue-b"),
        ("ip", "netns", "del", "ims-s-cscf-stub"),
        ("nft", "delete table ip ims_test\n"),
        ("ip", "link", "del", "ims-br0"),
    ]
    assert net_mgr.namespaces == {} and net_mgr.capture_interfaces == "lo"


def test_netns_all_loopback_touches_nothing(monkeypatch):
    calls = _record_netns(monkeypatch)
    net_mgr = NetworkManager(mode="netns")
    net_mgr.provision([("A", "127.0.0.1", 5060), ("B", "127.0.0.1", 5070)])
    assert calls == [] and net_mgr.namespaces == {}


@pytest.mark.parametrize("endpoints, msg", [
    ([("A", "10.200.1.10", 5060), ("B", "10.200.1.10", 5070)], "both use 10.200.1.10"),
    ([("A", "10.200.1.254", 5060)], "reserved for the bridge gateway"),
    ([("A", "10.200.1.0", 5060)], "network or broadcast"),
    ([("A", "10.200.1.255", 5060)], "network or broadcast"),
    ([("A", "fd00::10", 5060)], "only IPv4"),
])
def test_netns_rejects_bad_layouts_before_touching_host(monkeypatch, endpoints, msg):
    calls = _record_netns(monkeypatch)
    with pytest.raises(NetworkError, match=msg):
        NetworkManager(mode="netns").provision(endpoints)
    assert calls == []


def test_netns_disambiguates_colliding_actor_names_and_flushes_nft_table(monkeypatch):
    calls = _record_netns(monkeypatch)
    net_mgr = NetworkManager(mode="netns")
    net_mgr.provision([
        ("UE_A", "10.200.1.10", 5060),
        ("UE-A", "10.200.1.11", 5060),
    ])
    assert len(set(net_mgr.namespaces.values())) == 2
    assert net_mgr.namespaces["UE_A"] == "ims-ue-a"
    assert net_mgr.namespaces["UE-A"] == "ims-ue-a-1"
    nft = [c[1] for c in calls if c[0] == "nft"][0]
    assert "flush table ip ims_test" in nft


def test_netns_rolls_back_on_failure(monkeypatch):
    calls = _record_netns(monkeypatch, fail_on="imsp1")
    net_mgr = NetworkManager(mode="netns")
    with pytest.raises(NetworkError):
        net_mgr.provision([("A", "10.200.1.10", 1), ("B", "10.200.2.10", 1)])
    undo = calls[calls.index(next(c for c in calls if "imsp1" in c)) + 1:]
    assert undo == [
        ("ip", "netns", "del", "ims-b"),
        ("ip", "netns", "del", "ims-a"),
        ("nft", "delete table ip ims_test\n"),
        ("ip", "link", "del", "ims-br0"),
    ]
    assert net_mgr.namespaces == {}
