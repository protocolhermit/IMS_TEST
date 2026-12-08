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
        port: 13875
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
