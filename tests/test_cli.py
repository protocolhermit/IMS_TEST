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

from pathlib import Path
from unittest.mock import patch, AsyncMock
import pytest
from typer.testing import CliRunner
from ims_test.cli import app
from ims_test.dsl.models import VerificationCheck

runner = CliRunner()

VALID_YAML_CONTENT = """
test_case:
  id: "TC_CLI_001"
  title: "CLI Validation Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes: []
  scenario: []
"""

INVALID_YAML_CONTENT = """
test_case:
  id: "TC_CLI_INVALID"
  title: "Invalid CLI Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes: []
  scenario:
    - step: 1
      actor: "NON_EXISTENT_ACTOR"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
"""


def test_cli_version():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "ims-test version: 0.1.0" in result.stdout


def test_cli_version_short_flag():
    result = runner.invoke(app, ["-v"])
    assert result.exit_code == 0
    assert "ims-test version: 0.1.0" in result.stdout


def test_cli_validate_valid_yaml(tmp_path: Path):
    scenario = tmp_path / "valid.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(scenario)])
    assert result.exit_code == 0
    assert "Valid" in result.stdout
    assert "TC_CLI_001" in result.stdout


def test_cli_validate_invalid_yaml(tmp_path: Path):
    scenario = tmp_path / "invalid.yaml"
    scenario.write_text(INVALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["validate", str(scenario)])
    assert result.exit_code == 1
    assert "Validation Errors" in result.stdout
    assert "NON_EXISTENT_ACTOR" in result.stdout


def test_cli_validate_missing_file(tmp_path: Path):
    missing_path = tmp_path / "non_existent.yaml"
    result = runner.invoke(app, ["validate", str(missing_path)])
    assert result.exit_code == 1
    assert "Failed to load scenario" in result.stdout


def test_cli_generate_stdout():
    result = runner.invoke(app, ["generate", "Test VoLTE call"])
    assert result.exit_code == 0
    assert "test_case:" in result.stdout
    assert "TC_SYNTH_001" in result.stdout


def test_cli_generate_output_file(tmp_path: Path):
    output_file = tmp_path / "synthesized.yaml"
    result = runner.invoke(app, ["generate", "Test VoLTE call", "-o", str(output_file)])
    assert result.exit_code == 0
    assert output_file.is_file()
    assert "Saved synthesized test case" in result.stdout
    content = output_file.read_text(encoding="utf-8")
    assert "test_case:" in content
    assert "TC_SYNTH_001" in content


def test_cli_rca(tmp_path: Path):
    import json
    report_dir = tmp_path / "reports"
    report_dir.mkdir()
    (report_dir / "summary.json").write_text(json.dumps({
        "status": "FAILED", "sut_component": "MMTEL_AS",
        "failures": ["SIPp actor UE_A exited 1: 488 Not Acceptable Here"],
    }))
    result = runner.invoke(app, ["rca", str(report_dir)])
    assert result.exit_code == 0
    assert "Root-Cause Analysis" in result.stdout
    assert "MMTEL_AS" in result.stdout
    assert "488" in result.stdout and "SDP" in result.stdout  # diagnosis driven by the real failure


def test_cli_rca_without_summary_fails(tmp_path: Path):
    result = runner.invoke(app, ["rca", str(tmp_path)])
    assert result.exit_code == 1
    assert "No readable run summary" in result.stdout


def test_cli_probe_success():
    with patch("ims_test.cli.probe_socket", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = True
        result = runner.invoke(app, ["probe", "127.0.0.1", "5060"])
        assert result.exit_code == 0
        assert "REACHABLE" in result.stdout


def test_cli_probe_failure():
    with patch("ims_test.cli.probe_socket", new_callable=AsyncMock) as mock_probe:
        mock_probe.return_value = False
        result = runner.invoke(app, ["probe", "127.0.0.1", "5060"])
        assert result.exit_code == 1
        assert "UNREACHABLE" in result.stdout


def test_cli_run_dry_run(tmp_path: Path):
    scenario = tmp_path / "run_valid.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["run", str(scenario), "--dry-run"])
    assert result.exit_code == 0
    assert "Dry-run mode" in result.stdout


def test_cli_run_invalid_yaml(tmp_path: Path):
    scenario = tmp_path / "run_invalid.yaml"
    scenario.write_text(INVALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["run", str(scenario)])
    assert result.exit_code == 1
    assert "Validation Errors" in result.stdout


FULL_SCENARIO_YAML = """
test_case:
  id: "TC_CLI_RUN_001"
  title: "CLI Full Run Execution Test"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "UE_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
      - name: "HSS_STUB"
        type: "DIAMETER_SERVER"
        ip: "127.0.0.1"
        port: 0
  scenario:
    - step: 1
      actor: "UE_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
    - step: 2
      actor: "HSS_STUB"
      action: "receive request"
      protocol: "DIAMETER"
      type: "UDR"
    - step: 3
      actor: "HSS_STUB"
      action: "send response"
      protocol: "DIAMETER"
      type: "UDA"
      avps:
        Result-Code: 2001
"""


def test_cli_run_full_execution(tmp_path: Path):
    # sut.component "MMTEL" has no registered tests/fs_sandbox (real component
    # names are "MMTEL_AS", "ATCF", "DIAMETER_AS" -- see
    # ims_test.runtime.sut_adapters.module_sandbox.SANDBOXES), so this
    # exercises the compile/report pipeline honestly reporting FAILED rather
    # than pretending a real SUT ran, while still producing every artifact.
    scenario = tmp_path / "full_scenario.yaml"
    scenario.write_text(FULL_SCENARIO_YAML, encoding="utf-8")
    report_dir = tmp_path / "report_out"
    result = runner.invoke(app, ["run", str(scenario), "--report-dir", str(report_dir)])
    assert result.exit_code == 1
    assert "FAILED" in result.stdout
    assert "No tests/fs_sandbox exists yet for sut.component" in result.stdout
    assert "Allocating network ports" in result.stdout
    assert "Compiling protocol test artifacts" in result.stdout

    # Verify report artifacts were still produced despite the SUT not running
    assert (report_dir / "call_flow.md").is_file()
    assert (report_dir / "summary.json").is_file()
    assert (report_dir / "sipp" / "UE_A.xml").is_file()
    assert (report_dir / "seagull" / "seagull_TC_CLI_RUN_001.xml").is_file()



def test_cli_run_fails_when_sipp_missing(tmp_path: Path):
    scenario = tmp_path / "s.yaml"
    scenario.write_text(FULL_SCENARIO_YAML, encoding="utf-8")
    with patch("ims_test.cli.shutil.which", return_value=None):
        result = runner.invoke(app, ["run", str(scenario), "-r", str(tmp_path / "out")])
    assert result.exit_code == 1
    assert "sipp not found on PATH" in result.stdout


def test_evaluate_verifications():
    from ims_test.cli import _evaluate_verifications
    from ims_test.dsl.loader import load_yaml_scenario
    tc = load_yaml_scenario(FULL_SCENARIO_YAML)
    tc.verifications = [
        VerificationCheck(check="sip_flow_complete", expected_status="SUCCESS"),
        VerificationCheck(check="diameter_flow_complete", expected_status="SUCCESS"),
        VerificationCheck(check="mos_above", min_score=4.0),
    ]
    compiled = {"UE_A": Path("UE_A.xml")}
    ok = _evaluate_verifications(tc, compiled, {"UE_A": {"returncode": 0}}, diameter_ok=True)
    assert ok == ["Verification 'mos_above': unsupported check (known: ['diameter_flow_complete', 'log_contains', 'sip_flow_complete'])"]
    bad = _evaluate_verifications(tc, compiled, {"UE_A": {"returncode": 1}}, diameter_ok=False)
    assert len(bad) == 3
    never_ran = _evaluate_verifications(tc, compiled, {}, diameter_ok=True)
    assert "sip_flow_complete" in never_ran[0]


def test_evaluate_log_contains():
    from ims_test.cli import _evaluate_verifications
    from ims_test.dsl.loader import load_yaml_scenario
    tc = load_yaml_scenario(FULL_SCENARIO_YAML)
    tc.verifications = [
        VerificationCheck(check="log_contains", pattern=r"verdict=433 anon=1"),
        VerificationCheck(check="log_contains", pattern=r"MM_ROUTE_FAIL", expected_status="FAILURE"),
    ]
    log = "x MM_PIPE dir=term inbar=1 verdict=433 anon=1 cw=0\n"
    assert _evaluate_verifications(tc, {}, {}, True, log) == []
    bad = _evaluate_verifications(tc, {}, {}, True, log + "MM_ROUTE_FAIL cause=x\n")
    assert bad == ["Verification 'log_contains' 'MM_ROUTE_FAIL': expected FAILURE, got SUCCESS"]
    assert "no SUT log captured" in _evaluate_verifications(tc, {}, {}, True, None)[0]
    tc.verifications = [VerificationCheck(check="log_contains"), VerificationCheck(check="log_contains", pattern="(")]
    errs = _evaluate_verifications(tc, {}, {}, True, log)
    assert "missing pattern" in errs[0] and "bad pattern" in errs[1]


def test_cli_run_rejects_unknown_net_mode(tmp_path: Path):
    scenario = tmp_path / "s.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    result = runner.invoke(app, ["run", str(scenario), "--net-mode", "bogus"])
    assert result.exit_code == 2
    assert "Unsupported --net-mode" in result.stdout


def test_cli_run_net_mode_from_env(tmp_path: Path):
    scenario = tmp_path / "s.yaml"
    scenario.write_text(VALID_YAML_CONTENT, encoding="utf-8")
    with patch("ims_test.cli.execute_scenario_async", new=AsyncMock(return_value={"status": "PASSED", "failures": []})) as ex:
        result = runner.invoke(app, ["run", str(scenario), "-r", str(tmp_path / "r")], env={"IMS_NET_MODE": "alias"})
    assert result.exit_code == 0, result.stdout
    assert ex.call_args.kwargs["net_mode"] == "alias"


@pytest.mark.asyncio
async def test_execute_scenario_stops_sandbox_when_setup_api_raises(tmp_path: Path):
    from unittest.mock import MagicMock
    from ims_test.cli import execute_scenario_async
    from ims_test.dsl.loader import load_yaml_scenario

    tc = load_yaml_scenario("""
test_case:
  id: "TC_CLI_SETUP_ERR"
  title: "Sandbox stop called when setup_api raises"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "127.0.0.1"
    sip_port: 5080
    setup_api: ["mmtel boom"]
  topology:
    emulated_nodes:
      - name: "UE_A"
        type: "SIP_CLIENT"
        ip: "127.0.0.1"
        port: 5060
  scenario:
    - step: 1
      actor: "UE_A"
      action: "send request"
      protocol: "SIP"
      type: "INVITE"
      destination: "sut"
""")
    fake_adapter = MagicMock()
    fake_adapter.spec = MagicMock(esl_port=8021, sip_port=5080)
    fake_adapter.start = AsyncMock()
    fake_adapter.run_setup_api = AsyncMock(side_effect=RuntimeError("esl boom"))
    fake_adapter.stop = AsyncMock()
    fake_adapter.capture_run_log = MagicMock(return_value="sandbox log")

    with patch("ims_test.cli.ModuleSandboxAdapter", return_value=fake_adapter), \
         patch("ims_test.cli.ProcessSupervisor.spawn_daemon", new=AsyncMock()) as mock_spawn:
        summary = await execute_scenario_async(tc, tmp_path / "rep")

    assert summary["status"] == "FAILED"
    assert any("esl boom" in f for f in summary["failures"])
    fake_adapter.stop.assert_awaited_once()
    mock_spawn.assert_not_awaited()


@pytest.mark.asyncio
async def test_execute_scenario_pushes_diameter_request_for_mmtel_and_waits_for_pna(tmp_path: Path):
    import asyncio
    import socket
    from unittest.mock import MagicMock
    from ims_test.cli import execute_scenario_async
    from ims_test.compiler.py_diameter import DiameterMessage
    from ims_test.dsl.loader import load_yaml_scenario

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        diam_port = s.getsockname()[1]

    tc = load_yaml_scenario(f"""
test_case:
  id: "TC_CLI_PNR_WAIT"
  title: "Server-pushed PNR works for MMTEL_AS and waits for PNA"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "HSS_SH_STUB"
        type: "DIAMETER_SERVER"
        interface: "Sh"
        identity: "hss.mmtel.test"
        ip: "127.0.0.1"
        port: {diam_port}
  scenario:
    - step: 1
      actor: "HSS_SH_STUB"
      action: "send request"
      protocol: "DIAMETER"
      type: "PNR"
      destination: "sut"
      timeout_ms: 2000
      avps:
        Destination-Realm: "mmtel.test"
        Public-Identity: "sip:alice@ims.test"
    - step: 2
      actor: "HSS_SH_STUB"
      action: "receive response"
      protocol: "DIAMETER"
      type: "PNA"
      assertions:
        - avp: "Result-Code"
          expected: 2001
  verifications:
    - check: "diameter_flow_complete"
      expected_status: "SUCCESS"
""")

    peer_task: list = []

    async def fake_sut_peer():
        reader, writer = await asyncio.open_connection("127.0.0.1", diam_port)
        try:
            cer = DiameterMessage(flags=0x80, cmd_code=257, app_id=0)
            cer.add_avp("Origin-Host", "as.mmtel.test").add_avp("Origin-Realm", "mmtel.test")
            writer.write(cer.serialize())
            await writer.drain()
            # Read CEA
            hdr = await asyncio.wait_for(reader.readexactly(20), timeout=2.0)
            cea_len = int.from_bytes(hdr[1:4], "big")
            await asyncio.wait_for(reader.readexactly(cea_len - 20), timeout=2.0)
            # Read pushed PNR
            hdr = await asyncio.wait_for(reader.readexactly(20), timeout=2.0)
            pnr_len = int.from_bytes(hdr[1:4], "big")
            body = await asyncio.wait_for(reader.readexactly(pnr_len - 20), timeout=2.0)
            pnr = DiameterMessage.parse(hdr + body)
            # Delay reply slightly to verify execute_scenario_async waits for PNA
            await asyncio.sleep(0.15)
            pna = DiameterMessage(flags=0, cmd_code=309, app_id=pnr.app_id, hbh=pnr.hbh, ete=pnr.ete)
            pna.add_avp("Session-Id", pnr.get_avp_value("Session-Id"))
            pna.add_avp("Origin-Host", "as.mmtel.test")
            pna.add_avp("Origin-Realm", "mmtel.test")
            pna.add_avp("Result-Code", 2001)
            writer.write(pna.serialize())
            await writer.drain()
            await asyncio.sleep(0.5)
        except asyncio.CancelledError:
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

    fake_adapter = MagicMock()
    fake_adapter.spec = MagicMock(esl_port=8021, sip_port=5080)

    async def fake_start():
        peer_task.append(asyncio.create_task(fake_sut_peer()))

    async def fake_stop():
        for t in peer_task:
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass

    fake_adapter.start = AsyncMock(side_effect=fake_start)
    fake_adapter.run_setup_api = AsyncMock(return_value=[])
    fake_adapter.stop = AsyncMock(side_effect=fake_stop)
    fake_adapter.capture_run_log = MagicMock(return_value="")

    real_sleep = asyncio.sleep

    async def fast_sleep(delay):
        await real_sleep(0.01 if delay >= 1 else delay)

    with patch("ims_test.cli.ModuleSandboxAdapter", return_value=fake_adapter), \
         patch("ims_test.cli.asyncio.sleep", side_effect=fast_sleep):
        summary = await execute_scenario_async(tc, tmp_path / "rep_pnr")

    assert summary["failures"] == []
    assert summary["status"] == "PASSED"


@pytest.mark.asyncio
async def test_execute_scenario_diameter_ok_false_when_cer_times_out_and_push_fails(tmp_path: Path):
    import socket
    from unittest.mock import MagicMock
    from ims_test.cli import execute_scenario_async
    from ims_test.dsl.loader import load_yaml_scenario

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        diam_port = s.getsockname()[1]

    tc = load_yaml_scenario(f"""
test_case:
  id: "TC_CLI_DIAM_CER_FAIL"
  title: "diameter_ok must be False when CER times out and send_request fails"
  scope: "UNIT"
  sut:
    type: "SINGLE_COMPONENT"
    component: "MMTEL_AS"
    host: "127.0.0.1"
    sip_port: 5080
  topology:
    emulated_nodes:
      - name: "HSS_SH_STUB"
        type: "DIAMETER_SERVER"
        interface: "Sh"
        ip: "127.0.0.1"
        port: {diam_port}
  scenario:
    - step: 1
      actor: "HSS_SH_STUB"
      action: "send request"
      protocol: "DIAMETER"
      type: "PNR"
      destination: "sut"
  verifications:
    - check: "diameter_flow_complete"
      expected_status: "SUCCESS"
""")
    fake_adapter = MagicMock()
    fake_adapter.spec = MagicMock(esl_port=8021, sip_port=5080)
    fake_adapter.start = AsyncMock()
    fake_adapter.run_setup_api = AsyncMock(return_value=[])
    fake_adapter.stop = AsyncMock()
    fake_adapter.capture_run_log = MagicMock(return_value="")

    with patch("ims_test.cli.ModuleSandboxAdapter", return_value=fake_adapter), \
         patch("ims_test.cli.asyncio.sleep", new=AsyncMock()):
        summary = await execute_scenario_async(tc, tmp_path / "rep_cer")

    assert summary["status"] == "FAILED"
    assert any("never completed CER/CEA" in f for f in summary["failures"])
    assert any("Verification 'diameter_flow_complete': expected SUCCESS, got FAILURE" in f for f in summary["failures"])


@pytest.mark.asyncio
async def test_execute_scenario_spawns_uas_before_uac_and_rejects_netns_non_loopback_stub(tmp_path: Path):
    from unittest.mock import MagicMock
    from ims_test.cli import execute_scenario_async
    from ims_test.dsl.loader import load_yaml_scenario
    from ims_test.network.manager import NetworkError

    tc_sip = load_yaml_scenario("""
test_case:
  id: "TC_CLI_UAS_FIRST"
  title: "UAS spawned before UAC"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS", host: "127.0.0.1", sip_port: 5080}
  topology:
    emulated_nodes:
      - {name: "A_UAC", type: "SIP_CLIENT", ip: "127.0.0.1", port: 5060}
      - {name: "Z_UAS", type: "SIP_PROXY", ip: "127.0.0.1", port: 5070}
  scenario:
    - {step: 1, actor: "A_UAC", action: "send request", protocol: "SIP", type: "INVITE", destination: "sut"}
    - {step: 2, actor: "Z_UAS", action: "receive request", protocol: "SIP", type: "INVITE"}
  verifications:
    - {check: "sip_flow_complete", expected_status: "SUCCESS"}
""")
    fake_adapter = MagicMock()
    fake_adapter.spec = MagicMock(esl_port=8021, sip_port=5080)
    fake_adapter.start = AsyncMock()
    fake_adapter.run_setup_api = AsyncMock(return_value=[])
    fake_adapter.stop = AsyncMock()
    fake_adapter.capture_run_log = MagicMock(return_value="")

    spawn_order = []

    async def fake_spawn(self, name, cmd, log_path=None):
        spawn_order.append(name)
        proc = MagicMock()
        proc.returncode = 0
        proc.wait = AsyncMock(return_value=0)
        return proc

    with patch("ims_test.cli.ModuleSandboxAdapter", return_value=fake_adapter), \
         patch("ims_test.cli.shutil.which", return_value="/usr/bin/sipp"), \
         patch("ims_test.cli.ProcessSupervisor.spawn_daemon", new=fake_spawn), \
         patch("ims_test.cli.asyncio.sleep", new=AsyncMock()):
        summary = await execute_scenario_async(tc_sip, tmp_path / "rep_uas")

    assert spawn_order == ["Z_UAS", "A_UAC"]
    assert summary["status"] == "PASSED"

    # netns mode must reject non-loopback in-process Diameter stub
    tc_netns = load_yaml_scenario("""
test_case:
  id: "TC_CLI_NETNS_STUB"
  title: "Reject non-loopback Diameter stub in netns mode"
  scope: "UNIT"
  sut: {type: "SINGLE_COMPONENT", component: "MMTEL_AS"}
  topology:
    emulated_nodes:
      - {name: "HSS_STUB", type: "DIAMETER_SERVER", ip: "10.200.1.50", port: 3868}
  scenario: []
""")
    with pytest.raises(NetworkError, match="can't isolate in-process stubs"):
        await execute_scenario_async(tc_netns, tmp_path / "rep_netns", net_mode="netns")


@pytest.mark.asyncio
async def test_execute_scenario_call_flow_directions_and_accurate_port_allocation(tmp_path: Path):
    import socket
    from unittest.mock import MagicMock
    from ims_test.cli import execute_scenario_async
    from ims_test.dsl.loader import load_yaml_scenario

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        diam_port = s.getsockname()[1]

    tc = load_yaml_scenario(f"""
test_case:
  id: "TC_CLI_FLOW_AND_PORTS"
  title: "Call flow receive arrows and accurate port allocation"
  scope: "UNIT"
  sut: {{type: "SINGLE_COMPONENT", component: "MMTEL_AS", host: "127.0.0.1", sip_port: 5080}}
  topology:
    emulated_nodes:
      - {{name: "HSS_SH_STUB", type: "DIAMETER_SERVER", interface: "Sh", ip: "127.0.0.1", port: {diam_port}}}
      - {{name: "SCSCF_UAS", type: "SIP_PROXY", ip: "127.0.0.1", port: 5070}}
      - {{name: "S_CSCF_UAC", type: "SIP_PROXY", ip: "127.0.0.1", port: 5060}}
  scenario:
    - {{step: 1, actor: "S_CSCF_UAC", action: "send request", protocol: "SIP", type: "INVITE", destination: "sut"}}
    - {{step: 2, actor: "HSS_SH_STUB", action: "receive request", protocol: "DIAMETER", type: "UDR"}}
    - {{step: 3, actor: "HSS_SH_STUB", action: "send response", protocol: "DIAMETER", type: "UDA"}}
    - {{step: 4, actor: "SCSCF_UAS", action: "receive request", protocol: "SIP", type: "INVITE"}}
    - {{step: 5, actor: "SCSCF_UAS", action: "send response", protocol: "SIP", type: "200"}}
    - {{step: 6, actor: "S_CSCF_UAC", action: "receive response", protocol: "SIP", type: "200"}}
""")
    fake_adapter = MagicMock()
    fake_adapter.spec = MagicMock(esl_port=8021, sip_port=5080)
    fake_adapter.start = AsyncMock()
    fake_adapter.run_setup_api = AsyncMock(return_value=[])
    fake_adapter.stop = AsyncMock()
    fake_adapter.capture_run_log = MagicMock(return_value="")

    spawned_cmds = {}

    async def fake_spawn(self, name, cmd, log_path=None):
        spawned_cmds[name] = cmd
        proc = MagicMock()
        proc.returncode = 0
        proc.wait = AsyncMock(return_value=0)
        return proc

    rep = tmp_path / "rep_flow"
    with patch("ims_test.cli.ModuleSandboxAdapter", return_value=fake_adapter), \
         patch("ims_test.cli.shutil.which", return_value="/usr/bin/sipp"), \
         patch("ims_test.cli.ProcessSupervisor.spawn_daemon", new=fake_spawn), \
         patch("ims_test.cli.asyncio.sleep", new=AsyncMock()):
        await execute_scenario_async(tc, rep)

    flow = (rep / "call_flow.md").read_text(encoding="utf-8")
    # Receive steps point FROM sut TO the receiving actor; responses use dashed arrows
    assert "S_CSCF_UAC->>sut: SIP INVITE" in flow
    assert "MMTEL_AS->>HSS_SH_STUB: DIAMETER UDR" in flow
    assert "HSS_SH_STUB-->>MMTEL_AS: DIAMETER UDA" in flow
    assert "MMTEL_AS->>SCSCF_UAS: SIP INVITE" in flow
    assert "SCSCF_UAS-->>MMTEL_AS: SIP 200" in flow
    assert "MMTEL_AS-->>S_CSCF_UAC: SIP 200" in flow

    # Only the UAC actor should consume an ephemeral port (20000); UAS keeps declared 5070
    uac_p_idx = spawned_cmds["S_CSCF_UAC"].index("-p")
    assert spawned_cmds["S_CSCF_UAC"][uac_p_idx + 1] == "20000"
    uas_p_idx = spawned_cmds["SCSCF_UAS"].index("-p")
    assert spawned_cmds["SCSCF_UAS"][uas_p_idx + 1] == "5070"
