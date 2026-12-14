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

"""Adapter that launches a mod_IMS module's own tests/fs_sandbox/start_fs.sh.

Each module (mod_mmtel, mod_atcf, mod_diameter) ships a mature, proven
integration-test sandbox: a dedicated FreeSWITCH conf tree plus a shell
script that seeds its SQLite config/number-analysis databases, generates
TLS certs, and starts Redis where needed, before exec'ing freeswitch. That
bootstrap is non-trivial (see each module's tests/fs_sandbox/start_fs.sh) and
already battle-tested by each module's own run_integration.sh, so this
adapter shells out to it rather than re-implementing sandbox setup in
Python -- the same trade-off FreeSwitchAdapter makes for a bare `freeswitch`
invocation, just pointed at the real fixture instead of an empty conf dir.

mod_mrf and mod_mgcf_mgw have no tests/fs_sandbox at all yet; SANDBOXES
deliberately omits them so a lookup miss fails loudly instead of silently
doing nothing.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional
import asyncio
import os
import re
import shutil
import signal
import tempfile

from .base import BaseSUTAdapter
from ims_test.network.probe import probe_socket


@dataclass(frozen=True)
class SandboxSpec:
    module_dir: str          # sibling directory of IMS_TEST, e.g. "mod_mmtel"
    sip_port: Optional[int]  # None for modules with no SIP profile relevant to tests (mod_diameter)
    esl_port: int
    run_dir: str             # start_fs.sh's `-run` dir; freeswitch.pid lands here
    esl_password: str = "ClueCon"


# sut.component (SUTConfig.component / SUTComponent.name in the DSL) -> sandbox.
# Ports match each module's tests/fs_sandbox/conf/freeswitch.xml verbatim.
SANDBOXES = {
    "MMTEL_AS": SandboxSpec(module_dir="mod_mmtel", sip_port=5080, esl_port=8021, run_dir="/tmp/mm_fs/run"),
    "ATCF": SandboxSpec(module_dir="mod_atcf", sip_port=5180, esl_port=8022, run_dir="/tmp/atcf_fs/run"),
    "DIAMETER_AS": SandboxSpec(module_dir="mod_diameter", sip_port=None, esl_port=8021, run_dir="/tmp/dm_fs/run"),
}

# mod_diameter's sandbox loads no mod_sofia (its own run_integration.sh drives
# every scenario via ESL "originate loopback/<ext>/default", never a real wire
# SIP INVITE) -- there is no SIP port for a DSL step to target. A scenario step
# where actor=="sut" sending a DIAMETER request has nothing to compile to; the
# only way to make the real SUT originate a request is to trigger the same
# dialplan extension its own bash harness uses. See fs_sandbox/conf/
# freeswitch.xml's "default" context (sh_udr/ro_ccr extensions) for the source
# of truth this table mirrors.
DIAMETER_AS_TRIGGER_EXTENSIONS = {
    "UDR": "9001",
    "CCR": "9002",
}


class UnknownSandboxError(Exception):
    """Raised when a scenario names a sut.component with no known sandbox."""


# Security guardrails against untrusted/AI-generated YAML scenarios injecting
# loader/shell hooks via sut.env or shell escapes via FreeSWITCH setup_api.
_BLOCKED_ENV_EXACT = frozenset({
    "PATH", "BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS", "PS4", "IFS",
    "PYTHONPATH", "PYTHONSTARTUP", "PERL5OPT", "RUBYOPT",
})
_BLOCKED_ENV_PREFIXES = ("LD_", "DYLD_")
_BLOCKED_API_HEADS = frozenset({
    "system", "bg_system", "eval", "lua", "luarun", "python", "pyrun", "perl", "jsrun",
})
_BLOCKED_API_INLINE_RE = re.compile(r"\$\{\s*(?:bg_)?system\b", re.IGNORECASE)


def _validate_extra_env(env: Dict[str, str]) -> None:
    for key in env:
        upper = key.upper()
        if upper in _BLOCKED_ENV_EXACT or upper.startswith(_BLOCKED_ENV_PREFIXES):
            raise ValueError(f"Disallowed sut.env key {key!r} (loader/shell injection risk)")


def _validate_setup_api_command(cmd: str) -> None:
    stripped = cmd.strip()
    head = stripped.split(None, 1)[0].lower() if stripped else ""
    if head in _BLOCKED_API_HEADS or _BLOCKED_API_INLINE_RE.search(stripped):
        raise ValueError(f"Disallowed setup_api command {cmd!r} (shell/script execution blocked)")


def _find_fs_cli() -> str:
    return shutil.which("fs_cli") or "/usr/local/freeswitch/bin/fs_cli"


def _resolve_repo_root(module_dir: str, explicit: Optional[Path]) -> Path:
    if explicit is not None:
        return explicit
    env_root = os.environ.get("IMS_TEST_REPO_ROOT")
    if env_root:
        return Path(env_root)
    package_parent = Path(__file__).resolve().parents[4]
    for candidate in (package_parent, Path.cwd(), Path.cwd().parent):
        if (candidate / module_dir).is_dir():
            return candidate
    return package_parent


class ModuleSandboxAdapter(BaseSUTAdapter):
    def __init__(self, component: str, repo_root: Optional[Path] = None, log_dir: Optional[Path] = None,
                 env: Optional[Dict[str, str]] = None, redis_port: Optional[int] = None):
        spec = SANDBOXES.get(component)
        if spec is None:
            raise UnknownSandboxError(
                f"No tests/fs_sandbox is registered for sut.component={component!r}. "
                f"Known components: {sorted(SANDBOXES)}. mod_mrf and mod_mgcf_mgw have no "
                f"sandbox yet -- their scenarios can only be validated/dry-run, not executed."
            )
        self.component = component
        self.spec = spec
        self.extra_env: Dict[str, str] = dict(env or {})
        _validate_extra_env(self.extra_env)
        self.redis_port = redis_port
        self.redis_proc: Optional[asyncio.subprocess.Process] = None
        # IMS_TEST lives as a sibling of the module directories under mod_IMS/.
        self.repo_root = _resolve_repo_root(spec.module_dir, repo_root)
        self.module_root = self.repo_root / spec.module_dir
        self.start_script = self.module_root / "tests" / "fs_sandbox" / "start_fs.sh"
        self.proc: Optional[asyncio.subprocess.Process] = None
        # Per-run directory (the report dir from the CLI), never a fixed /tmp
        # name that concurrent runs clobber or a planted symlink redirects.
        self.log_dir: Optional[Path] = Path(log_dir) if log_dir else None
        # Every start_fs.sh passes `-log $BASE/log` next to `-run $BASE/run`,
        # and FreeSWITCH appends to it across runs -- remember where this run
        # starts so log_contains only sees this run's lines.
        self.fs_log_path = Path(spec.run_dir).parent / "log" / "freeswitch.log"
        self._log_offset = 0

    def capture_run_log(self) -> Optional[str]:
        """This run's slice of freeswitch.log (call after stop()); also saved
        as sut.log in the report dir. None if the sandbox wrote no log."""
        try:
            with open(self.fs_log_path, "rb") as f:
                size = f.seek(0, os.SEEK_END)
                f.seek(self._log_offset if self._log_offset <= size else 0)  # rotated/truncated: take it all
                text = f.read().decode(errors="replace")
        except OSError:
            return None
        if self.log_dir:
            (self.log_dir / "sut.log").write_text(text, encoding="utf-8")
        return text

    async def start(self):
        try:
            self._log_offset = self.fs_log_path.stat().st_size
        except OSError:
            self._log_offset = 0
        if self.redis_port:
            await self._start_redis()
        try:
            await self._start_fs()
        except BaseException:
            await self._stop_redis()  # the caller won't stop() a sandbox that never came up
            raise

    async def _start_fs(self):
        if not self.start_script.is_file():
            raise FileNotFoundError(f"sandbox launcher not found: {self.start_script}")
        # MMTEL_AS and DIAMETER_AS share ESL 8021: a FreeSWITCH left over from
        # an earlier run would answer the readiness probe below and the test
        # would silently run against the wrong instance.
        if await probe_socket("127.0.0.1", self.spec.esl_port, timeout=0.5):
            raise RuntimeError(
                f"ESL port {self.spec.esl_port} is already in use -- another FreeSWITCH "
                f"(e.g. a sandbox left from an earlier run) must be stopped first"
            )
        # freeDiameter's own trace output (fd_log_notice/fd_log_debug) goes
        # straight to the process's stdout/stderr, bypassing FreeSWITCH's
        # own logger entirely -- it's the only place AVP-level rejection
        # reasons for a malformed/non-conformant message show up. Capture it
        # to a file instead of discarding it.
        if self.log_dir is None:
            self.log_dir = Path(tempfile.mkdtemp(prefix=f"{self.component.lower()}_sandbox_"))
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.stdout_log_path = self.log_dir / "sandbox_stdout.log"
        env = {**os.environ, **self.extra_env}
        # Opt-in escape hatch for debugging the sandbox's freeswitch process
        # itself (e.g. LD_PRELOAD-ing a shim that raises fd_g_debug_lvl) --
        # unset by default, so normal runs are unaffected.
        preload = os.environ.get("IMS_TEST_SANDBOX_LD_PRELOAD")
        if preload:
            env["LD_PRELOAD"] = preload
        # the child keeps its own dup of the fd; ours closes right away
        with open(self.stdout_log_path, "wb") as stdout_f:
            self.proc = await asyncio.create_subprocess_exec(
                str(self.start_script),
                cwd=str(self.start_script.parent),
                stdout=stdout_f,
                stderr=asyncio.subprocess.STDOUT,
                env=env,
            )
        # start_fs.sh execs freeswitch after seeding databases/certs, which can
        # take several seconds; poll the ESL port rather than guessing a sleep.
        for _ in range(60):
            if await probe_socket("127.0.0.1", self.spec.esl_port, timeout=0.5):
                break
            if self.proc.returncode is not None and self.proc.returncode != 0:
                log_tail = (
                    self.stdout_log_path.read_text(errors="replace")[-500:].strip()
                    if self.stdout_log_path.is_file()
                    else ""
                )
                rc = self.proc.returncode
                await self.stop()
                raise RuntimeError(
                    f"{self.component} sandbox launcher exited {rc}: {log_tail}"
                )
            await asyncio.sleep(0.5)
        else:
            await self.stop()  # don't leave a half-started daemon holding ports
            raise TimeoutError(
                f"{self.component} sandbox did not open ESL port {self.spec.esl_port} in 30s"
            )
        # A live ESL port doesn't mean modules have finished loading (mod_diameter's
        # CER/CEA handshake in particular happens after FreeSWITCH itself reports
        # UP) -- give it a short settle margin, matching each module's own
        # run_integration.sh "extra seconds for the Diameter peer connection".
        await asyncio.sleep(4)

    def _daemon_pid(self) -> Optional[int]:
        """PID of the sandbox's freeswitch. `-nc` daemonizes it, so it is not
        self.proc (start_fs.sh's pid, which exits right after the fork)."""
        try:
            pid = int((Path(self.spec.run_dir) / "freeswitch.pid").read_text().strip())
            # a stale pid file may name a recycled pid -- only trust a live freeswitch
            if Path(f"/proc/{pid}/comm").read_text().strip() == "freeswitch":
                return pid
        except (OSError, ValueError):
            pass
        return None

    async def _start_redis(self):
        # Same refusal as the ESL check below: a leftover redis on this port
        # would carry another run's keys into this one.
        if await probe_socket("127.0.0.1", self.redis_port, timeout=0.5):
            raise RuntimeError(f"redis port {self.redis_port} is already in use")
        self.redis_proc = await asyncio.create_subprocess_exec(
            "redis-server", "--port", str(self.redis_port), "--bind", "127.0.0.1",
            "--save", "", "--appendonly", "no",
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        )
        for _ in range(20):
            if await probe_socket("127.0.0.1", self.redis_port, timeout=0.5):
                return
            await asyncio.sleep(0.25)
        await self._stop_redis()
        raise TimeoutError(f"redis-server did not open port {self.redis_port}")

    async def _stop_redis(self, timeout: float = 5.0):
        proc = self.redis_proc
        self.redis_proc = None
        if not proc or proc.returncode is not None:
            return
        try:
            proc.terminate()
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(proc.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                return
            await proc.wait()

    async def run_setup_api(self, commands) -> list:
        """Run each setup command via fs_cli; returns error strings."""
        errors = []
        for cmd in commands:
            _validate_setup_api_command(cmd)
            out = await self.fs_cli(cmd)
            if out.lstrip().startswith("-ERR") or "-USAGE" in out:
                errors.append(f"setup_api {cmd!r} failed: {out.strip()[:200]}")
        return errors

    async def stop(self, fs_cli_timeout: float = 5.0, redis_timeout: float = 5.0):
        try:
            try:
                proc = await asyncio.create_subprocess_exec(
                    _find_fs_cli(),
                    "-H", "127.0.0.1", "-P", str(self.spec.esl_port),
                    "-p", self.spec.esl_password,
                    "-x", "shutdown",
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                try:
                    await asyncio.wait_for(proc.wait(), timeout=fs_cli_timeout)
                except asyncio.TimeoutError:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                    await proc.wait()
            except FileNotFoundError:
                pass
            if self.proc and self.proc.returncode is None:  # still seeding, never exec'd
                try:
                    self.proc.kill()
                except ProcessLookupError:
                    pass
                await self.proc.wait()
            # Wait for the daemon itself; SIGKILL it if a graceful shutdown never
            # arrived (e.g. ESL never came up, so fs_cli had nothing to talk to).
            pid = None
            for _ in range(10):
                pid = self._daemon_pid()
                if pid is None:
                    return
                await asyncio.sleep(0.5)
            if pid is not None:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        finally:
            await self._stop_redis(timeout=redis_timeout)

    async def is_healthy(self) -> bool:
        return await probe_socket("127.0.0.1", self.spec.esl_port)

    async def fs_cli(self, command: str, timeout: float = 15.0) -> str:
        """Run a single fs_cli -x command against this sandbox; returns stdout."""
        proc = await asyncio.create_subprocess_exec(
            _find_fs_cli(),
            "-H", "127.0.0.1", "-P", str(self.spec.esl_port),
            "-p", self.spec.esl_password,
            "-x", command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.wait()
            raise
        return out.decode(errors="replace")
