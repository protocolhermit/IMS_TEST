"""Unit tests for Process Supervisor, Sync Barrier, and SUT Adapters."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch
import pytest

from ims_test.runtime.barrier import SyncBarrier
from ims_test.runtime.supervisor import ProcessSupervisor
from ims_test.runtime.sut_adapters.base import BaseSUTAdapter
from ims_test.runtime.sut_adapters.external import ExternalAdapter
from ims_test.runtime.sut_adapters.freeswitch import FreeSwitchAdapter
from ims_test.runtime import (
    ProcessSupervisor as ExportedSupervisor,
    SyncBarrier as ExportedBarrier,
    BaseSUTAdapter as ExportedBaseSUT,
    FreeSwitchAdapter as ExportedFreeSwitch,
    ExternalAdapter as ExportedExternal,
)


@pytest.mark.asyncio
async def test_sync_barrier_coordination():
    barrier = SyncBarrier(expected_count=2)
    order = []

    async def worker(wid: int):
        await asyncio.sleep(0.05 * wid)
        order.append(f"ready_{wid}")
        await barrier.wait()
        order.append(f"released_{wid}")

    await asyncio.gather(worker(1), worker(2))
    assert order[:2] == ["ready_1", "ready_2"]
    assert "released_1" in order[2:]
    assert "released_2" in order[2:]


@pytest.mark.asyncio
async def test_process_supervisor_dummy_command():
    supervisor = ProcessSupervisor()
    proc = await supervisor.spawn_daemon("echo_proc", ["echo", "test_output"])
    stdout, stderr = await proc.communicate()
    assert b"test_output" in stdout
    await supervisor.terminate_all()
    assert len(supervisor.processes) == 0


@pytest.mark.asyncio
async def test_process_supervisor_terminate_running_process():
    supervisor = ProcessSupervisor()
    # Spawn a sleeping process
    proc = await supervisor.spawn_daemon("sleep_proc", ["sleep", "10"])
    assert proc.returncode is None
    assert "sleep_proc" in supervisor.processes
    await supervisor.terminate_all()
    assert len(supervisor.processes) == 0
    assert proc.returncode is not None


@pytest.mark.asyncio
async def test_external_sut_adapter():
    adapter = ExternalAdapter(host="127.0.0.1", sip_port=5060)
    await adapter.start()
    await adapter.stop()
    with patch("ims_test.runtime.sut_adapters.external.probe_socket", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = True
        healthy = await adapter.is_healthy()
        assert healthy is True
        mock_probe.assert_called_once_with("127.0.0.1", 5060)


@pytest.mark.asyncio
async def test_freeswitch_sut_adapter(tmp_path: Path):
    non_existent_conf = tmp_path / "nonexistent"
    adapter = FreeSwitchAdapter(conf_dir=non_existent_conf, sip_port=5080)
    await adapter.start()
    assert adapter.proc is None

    conf_dir = tmp_path / "freeswitch_conf"
    conf_dir.mkdir()
    adapter2 = FreeSwitchAdapter(conf_dir=conf_dir, sip_port=5080)

    with patch("asyncio.create_subprocess_exec", new_callable=AsyncMock) as mock_exec:
        from unittest.mock import MagicMock
        fake_proc = MagicMock()
        fake_proc.returncode = None
        fake_proc.wait = AsyncMock(return_value=0)
        mock_exec.return_value = fake_proc

        await adapter2.start()
        assert adapter2.proc is fake_proc
        mock_exec.assert_called_once_with(
            "freeswitch", "-nonat", "-conf", str(conf_dir),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )

        await adapter2.stop()
        fake_proc.terminate.assert_called_once()


@pytest.mark.asyncio
async def test_runtime_exports():
    assert ExportedSupervisor is ProcessSupervisor
    assert ExportedBarrier is SyncBarrier
    assert ExportedBaseSUT is BaseSUTAdapter
    assert ExportedFreeSwitch is FreeSwitchAdapter
    assert ExportedExternal is ExternalAdapter
