import pytest
import asyncio
from ims_test.network.manager import NetworkManager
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
