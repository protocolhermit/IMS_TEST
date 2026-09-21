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
from typing import Optional
import asyncio
import os

from .base import BaseSUTAdapter
from ims_test.network.probe import probe_socket


@dataclass(frozen=True)
class SandboxSpec:
    module_dir: str          # sibling directory of IMS_TEST, e.g. "mod_mmtel"
    sip_port: Optional[int]  # None for modules with no SIP profile relevant to tests (mod_diameter)
    esl_port: int
    esl_password: str = "ClueCon"


# sut.component (SUTConfig.component / SUTComponent.name in the DSL) -> sandbox.
# Ports match each module's tests/fs_sandbox/conf/freeswitch.xml verbatim.
SANDBOXES = {
    "MMTEL_AS": SandboxSpec(module_dir="mod_mmtel", sip_port=5080, esl_port=8021),
    "ATCF": SandboxSpec(module_dir="mod_atcf", sip_port=5180, esl_port=8022),
    "DIAMETER_AS": SandboxSpec(module_dir="mod_diameter", sip_port=None, esl_port=8021),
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


class ModuleSandboxAdapter(BaseSUTAdapter):
    def __init__(self, component: str, repo_root: Optional[Path] = None):
        spec = SANDBOXES.get(component)
        if spec is None:
            raise UnknownSandboxError(
                f"No tests/fs_sandbox is registered for sut.component={component!r}. "
                f"Known components: {sorted(SANDBOXES)}. mod_mrf and mod_mgcf_mgw have no "
                f"sandbox yet -- their scenarios can only be validated/dry-run, not executed."
            )
        self.component = component
        self.spec = spec
        # IMS_TEST lives as a sibling of the module directories under mod_IMS/.
        self.repo_root = repo_root or Path(__file__).resolve().parents[4]
        self.module_root = self.repo_root / spec.module_dir
        self.start_script = self.module_root / "tests" / "fs_sandbox" / "start_fs.sh"
        self.proc: Optional[asyncio.subprocess.Process] = None

    async def start(self):
        if not self.start_script.is_file():
            raise FileNotFoundError(f"sandbox launcher not found: {self.start_script}")
        # freeDiameter's own trace output (fd_log_notice/fd_log_debug) goes
        # straight to the process's stdout/stderr, bypassing FreeSWITCH's
        # own logger entirely -- it's the only place AVP-level rejection
        # reasons for a malformed/non-conformant message show up. Capture it
        # to a file instead of discarding it.
        self.stdout_log_path = Path(f"/tmp/{self.component.lower()}_sandbox_stdout.log")
        stdout_f = open(self.stdout_log_path, "wb")
        env = dict(os.environ)
        # Opt-in escape hatch for debugging the sandbox's freeswitch process
        # itself (e.g. LD_PRELOAD-ing a shim that raises fd_g_debug_lvl) --
        # unset by default, so normal runs are unaffected.
        preload = os.environ.get("IMS_TEST_SANDBOX_LD_PRELOAD")
        if preload:
            env["LD_PRELOAD"] = preload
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
            await asyncio.sleep(0.5)
        else:
            raise TimeoutError(
                f"{self.component} sandbox did not open ESL port {self.spec.esl_port} in 30s"
            )
        # A live ESL port doesn't mean modules have finished loading (mod_diameter's
        # CER/CEA handshake in particular happens after FreeSWITCH itself reports
        # UP) -- give it a short settle margin, matching each module's own
        # run_integration.sh "extra seconds for the Diameter peer connection".
        await asyncio.sleep(4)

    async def stop(self):
        proc = await asyncio.create_subprocess_exec(
            "/usr/local/freeswitch/bin/fs_cli",
            "-H", "127.0.0.1", "-P", str(self.spec.esl_port),
            "-p", self.spec.esl_password,
            "-x", "shutdown",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        await proc.wait()
        if self.proc and self.proc.returncode is None:
            try:
                await asyncio.wait_for(self.proc.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self.proc.kill()

    async def is_healthy(self) -> bool:
        return await probe_socket("127.0.0.1", self.spec.esl_port)

    async def fs_cli(self, command: str) -> str:
        """Run a single fs_cli -x command against this sandbox; returns stdout."""
        proc = await asyncio.create_subprocess_exec(
            "/usr/local/freeswitch/bin/fs_cli",
            "-H", "127.0.0.1", "-P", str(self.spec.esl_port),
            "-p", self.spec.esl_password,
            "-x", command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await proc.communicate()
        return out.decode(errors="replace")
