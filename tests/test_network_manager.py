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
    # Start a dummy listener
    server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 15099)
    assert await probe_socket("127.0.0.1", 15099, timeout=1.0) is True
    server.close()
    await server.wait_closed()
    assert await probe_socket("127.0.0.1", 15099, timeout=0.2) is False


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
        NetworkManager(mode="netns")
