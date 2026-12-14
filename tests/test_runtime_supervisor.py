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


@pytest.mark.asyncio
async def test_module_sandbox_refuses_busy_esl_port():
    import dataclasses
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter
    srv = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
    port = srv.sockets[0].getsockname()[1]
    adapter = ModuleSandboxAdapter("ATCF")
    adapter.spec = dataclasses.replace(adapter.spec, esl_port=port)
    with pytest.raises(RuntimeError, match="already in use"):
        await adapter.start()
    assert adapter.proc is None  # never launched
    srv.close()


def test_module_sandbox_captures_only_this_runs_log(tmp_path):
    import asyncio
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter
    adapter = ModuleSandboxAdapter("ATCF", log_dir=tmp_path)
    adapter.fs_log_path = tmp_path / "freeswitch.log"
    assert adapter.capture_run_log() is None  # no log yet
    adapter.fs_log_path.write_text("old run\n")
    adapter._log_offset = adapter.fs_log_path.stat().st_size  # what start() records
    with open(adapter.fs_log_path, "a") as f:
        f.write("this run\n")
    assert adapter.capture_run_log() == "this run\n"
    assert (tmp_path / "sut.log").read_text() == "this run\n"
    adapter.fs_log_path.write_text("new\n")  # rotated: shorter than offset
    assert adapter.capture_run_log() == "new\n"


def test_module_sandbox_setup_api_reports_errors():
    import asyncio
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter
    adapter = ModuleSandboxAdapter("MMTEL_AS")
    replies = {"good": "+OK registered\n", "bad": "-ERR no such command\n", "usage": "-USAGE: mmtel register ...\n"}
    async def fake_fs_cli(cmd):
        return replies[cmd]
    adapter.fs_cli = fake_fs_cli
    errs = asyncio.run(adapter.run_setup_api(["good", "bad", "usage"]))
    assert len(errs) == 2 and "'bad'" in errs[0] and "'usage'" in errs[1]


def test_module_sandbox_redis_cleaned_up_when_start_fails(tmp_path):
    import asyncio, shutil, socket
    import pytest
    from ims_test.network.probe import probe_socket
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter
    if not shutil.which("redis-server"):
        pytest.skip("redis-server not installed")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    adapter = ModuleSandboxAdapter("MMTEL_AS", log_dir=tmp_path, redis_port=port)
    adapter.start_script = tmp_path / "missing_start_fs.sh"  # sandbox start fails after redis is up

    async def run():
        with pytest.raises(FileNotFoundError):
            await adapter.start()
        return await probe_socket("127.0.0.1", port, timeout=0.5)
    assert asyncio.run(run()) is False
    assert adapter.redis_proc is None


@pytest.mark.asyncio
async def test_module_sandbox_stop_times_out_hung_fs_cli_and_kills_daemon_and_redis():
    from unittest.mock import MagicMock
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    adapter = ModuleSandboxAdapter("MMTEL_AS")

    hung_fs_cli = MagicMock()
    hung_fs_cli.returncode = None
    fs_cli_killed = asyncio.Event()

    async def fs_cli_wait():
        await fs_cli_killed.wait()
        return -9

    def kill_fs_cli():
        hung_fs_cli.returncode = -9
        fs_cli_killed.set()

    hung_fs_cli.wait = AsyncMock(side_effect=fs_cli_wait)
    hung_fs_cli.kill = MagicMock(side_effect=kill_fs_cli)

    redis_proc = MagicMock()
    redis_proc.returncode = None
    redis_killed = asyncio.Event()

    async def redis_wait():
        await redis_killed.wait()
        return -9

    def kill_redis():
        redis_proc.returncode = -9
        redis_killed.set()

    redis_proc.terminate = MagicMock()
    redis_proc.kill = MagicMock(side_effect=kill_redis)
    redis_proc.wait = AsyncMock(side_effect=redis_wait)
    adapter.redis_proc = redis_proc

    # Simulate self.proc exiting right as stop() attempts kill()
    stale_launcher = MagicMock()
    stale_launcher.returncode = None
    stale_launcher.kill = MagicMock(side_effect=ProcessLookupError)
    stale_launcher.wait = AsyncMock(return_value=0)
    adapter.proc = stale_launcher

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=hung_fs_cli)), \
         patch.object(adapter, "_daemon_pid", return_value=424242), \
         patch("ims_test.runtime.sut_adapters.module_sandbox.os.kill") as mock_os_kill, \
         patch("ims_test.runtime.sut_adapters.module_sandbox.asyncio.sleep", new=AsyncMock()):
        await asyncio.wait_for(adapter.stop(fs_cli_timeout=0.05, redis_timeout=0.05), timeout=1.0)

    hung_fs_cli.kill.assert_called_once()
    mock_os_kill.assert_called_once()
    assert mock_os_kill.call_args.args[0] == 424242
    redis_proc.terminate.assert_called_once()
    redis_proc.kill.assert_called_once()
    assert adapter.redis_proc is None


@pytest.mark.asyncio
async def test_module_sandbox_fs_cli_times_out_and_kills_proc():
    from unittest.mock import MagicMock
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    adapter = ModuleSandboxAdapter("MMTEL_AS")
    hung = MagicMock()
    hung.returncode = None
    killed = asyncio.Event()

    async def communicate():
        await killed.wait()
        return (b"", b"")

    def do_kill():
        hung.returncode = -9
        killed.set()

    hung.communicate = AsyncMock(side_effect=communicate)
    hung.kill = MagicMock(side_effect=do_kill)
    hung.wait = AsyncMock(return_value=-9)

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(return_value=hung)):
        with pytest.raises(asyncio.TimeoutError):
            await adapter.fs_cli("status", timeout=0.05)

    hung.kill.assert_called_once()


@pytest.mark.asyncio
async def test_process_supervisor_replaces_duplicate_name_and_reaps_killed_proc():
    from unittest.mock import MagicMock

    supervisor = ProcessSupervisor()

    first = MagicMock()
    first.returncode = None
    first.terminate = MagicMock()
    first.wait = AsyncMock(return_value=0)

    second = MagicMock()
    second.returncode = None
    second.terminate = MagicMock()
    second.kill = MagicMock()
    second.wait = AsyncMock(side_effect=[asyncio.TimeoutError, -9])

    exited = MagicMock()
    exited.returncode = None
    exited.terminate = MagicMock(side_effect=ProcessLookupError)
    exited.kill = MagicMock(side_effect=ProcessLookupError)
    exited.wait = AsyncMock(return_value=0)

    with patch("asyncio.create_subprocess_exec", new=AsyncMock(side_effect=[first, second, exited])):
        await supervisor.spawn_daemon("dup", ["sleep", "10"])
        # Re-spawning same name must terminate/reap the previous daemon instead of leaking it
        await supervisor.spawn_daemon("dup", ["sleep", "10"])
        first.terminate.assert_called_once()
        first.wait.assert_awaited_once()

        await supervisor.spawn_daemon("raced", ["sleep", "10"])

    await supervisor.terminate_all()
    second.kill.assert_called_once()
    assert second.wait.await_count == 2  # waited after terminate, then reaped after kill
    assert supervisor.processes == {}


@pytest.mark.asyncio
async def test_freeswitch_adapter_stop_reaps_after_kill_and_handles_process_lookup(tmp_path: Path):
    from unittest.mock import MagicMock

    adapter = FreeSwitchAdapter(conf_dir=tmp_path, sip_port=5080)
    proc = MagicMock()
    proc.returncode = None
    proc.terminate = MagicMock()
    proc.kill = MagicMock()
    proc.wait = AsyncMock(side_effect=[asyncio.TimeoutError, -9])
    adapter.proc = proc

    await adapter.stop()
    proc.kill.assert_called_once()
    assert proc.wait.await_count == 2

    # Already-exited process raising ProcessLookupError must not crash stop()
    proc2 = MagicMock()
    proc2.returncode = None
    proc2.terminate = MagicMock(side_effect=ProcessLookupError)
    adapter.proc = proc2
    await adapter.stop()


@pytest.mark.asyncio
async def test_module_sandbox_start_fails_fast_when_launcher_exits_nonzero(tmp_path: Path):
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    script = tmp_path / "start_fs.sh"
    script.write_text("#!/bin/sh\necho 'bad sqlite override' >&2\nexit 2\n", encoding="utf-8")
    script.chmod(0o755)

    adapter = ModuleSandboxAdapter("MMTEL_AS", log_dir=tmp_path / "logs")
    adapter.start_script = script

    with patch("ims_test.runtime.sut_adapters.module_sandbox.probe_socket", new=AsyncMock(return_value=False)), \
         patch.object(adapter, "stop", new=AsyncMock()):
        with pytest.raises(RuntimeError, match=r"exited 2.*bad sqlite override"):
            await asyncio.wait_for(adapter.start(), timeout=2.0)


@pytest.mark.parametrize("bad_env", [
    {"LD_PRELOAD": "/tmp/evil.so"},
    {"PATH": "/tmp/evil"},
    {"BASH_ENV": "/tmp/evil.sh"},
    {"PYTHONPATH": "/tmp/evil"},
])
def test_module_sandbox_rejects_dangerous_env_keys(bad_env):
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    with pytest.raises(ValueError, match="Disallowed sut.env"):
        ModuleSandboxAdapter("MMTEL_AS", env=bad_env)


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_cmd", [
    "system id",
    "bg_system rm -rf /tmp/x",
    "eval ${system(id)}",
    "mmtel register ${system(id)}",
    "lua evil.lua",
])
async def test_module_sandbox_setup_api_blocks_shell_escape_commands(bad_cmd):
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    adapter = ModuleSandboxAdapter("MMTEL_AS")
    adapter.fs_cli = AsyncMock(return_value="+OK")
    with pytest.raises(ValueError, match="Disallowed setup_api"):
        await adapter.run_setup_api([bad_cmd])
    adapter.fs_cli.assert_not_awaited()


def test_module_sandbox_daemon_pid_checks_comm(tmp_path: Path):
    import dataclasses
    from ims_test.runtime.sut_adapters.module_sandbox import ModuleSandboxAdapter

    adapter = ModuleSandboxAdapter("ATCF")
    adapter.spec = dataclasses.replace(adapter.spec, run_dir=str(tmp_path))
    assert adapter._daemon_pid() is None  # no pid file

    pid_file = tmp_path / "freeswitch.pid"
    pid_file.write_text("not-a-pid")
    assert adapter._daemon_pid() is None

    # Current test process is python, not freeswitch -> must be rejected as recycled PID
    import os
    pid_file.write_text(str(os.getpid()))
    assert adapter._daemon_pid() is None

    # Mock /proc/<pid>/comm returning "freeswitch"
    orig_read_text = Path.read_text

    def fake_read_text(self, *args, **kwargs):
        if str(self) == f"/proc/{os.getpid()}/comm":
            return "freeswitch\n"
        return orig_read_text(self, *args, **kwargs)

    with patch.object(Path, "read_text", fake_read_text):
        assert adapter._daemon_pid() == os.getpid()
